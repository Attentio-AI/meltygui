"""`Inputs`: what the code passes to one live `@gui` view, as a dict that is read from and written
to the code that determines each value. What `meltygui.inspection_gui` hands its popover.

    inputs = Inputs(cache, node)                # channel("Lead", level=boost(Mix.gain), accent=Mix.accent)
    inputs['input_value']                       # 'Lead': the literal in the call
    inputs['level']                             # 58.0, also under the key shown: 'level=boost(Mix.gain)'
    inputs['level'] = 70.0                      # Mix.gain = 44.0, in the class's source and in the live class
    inputs['level from']                        # {'Mix.gain': 44.0, 'boost 1.5': 1.5, 'boost 4.0': 4.0, 'rates': {...}}
    inputs['accent'] = (0.9, 0.2, 0.1)          # the tuple Mix.accent, which every view that reads it shows

Nothing is recorded for this while the app runs: it is made for a right click, from what the surface
already keeps (`RetainedGui.records`, `invocations`, the graph's parents) and the source text.

- `site`: the call that declares a view, found in the code of the view around it (and the plain
  functions that one calls). Of several calls to the same view the one whose literals agree with
  what the view was last passed, then the one in the same place among its siblings.
- `Scope.read`: an argument's expression, followed back without running any app code: literals,
  names assigned above, the parameters of the view around it (followed to its own caller), class
  and module attributes, the keys below them, arithmetic, and the body of a plain helper. What it
  cannot read (a loop variable, a call into C) is `UNKNOWN`: the row then shows what the view was
  last passed, and the places found in the expression stay editable.
- `Place`: where a value is held. `Literal` (a literal in a function: spliced into its file, and the
  running function is swapped for it), `Field` (an attribute of a class or a module and the keys
  below it: set live, and spliced where the code assigns it; a `@save` pickle's field is set live).
- A derived number (`boost(Mix.gain)`) is written by solving for one of its places on the layout
  tape of the imgui binding (`meltygui_imgui.layout.Recorder`: the same `_Scalar` arithmetic and
  finite replay as docs/GUI_LAYOUT_AD.md), so a product or a clamp is replayed, not extrapolated.
  `rates` under `'<name> from'` are the same replay, per unit of each place.
- A number the code cannot be read for (`top=at * step` in a loop) is written by what the app
  does (`Row.push`): one of its places is moved, the change of what the view holds is measured
  after the next run, and the step is corrected until the view holds the value. No tape, no
  second execution: the frames the app draws anyway are the function's evaluations.

Levers: `SKIP` (arguments that are no inputs), `PURE` (calls that may be made while reading),
`DEPTH` (helpers followed), `WIDE` (how much of an expression a key shows), `Row.solve` and
`Row.lever` (which place a derived value is written through), `NUDGE`.
Not there: a helper with a loop is not read; a closure's literal is written but not swapped in;
a call made through a variable (`view = default_for(value)`) has no site; a row that cannot be
written ignores the edit; adding or removing an argument; undo (a write is an edit from outside
for an editor's history).
"""
import ast
import builtins
import inspect
import math
import operator
import os
import types

from meltygui.core.rendering.keyed import keyed_as

# Lever: arguments of a call that say which view it is or steer the framework, not what it shows.
SKIP = frozenset(('key', 'name', 'popup', 'return_extras', 'cache', 'draw_state', 'event', 'melty_window', 'glfw_window'))
# Lever: resolved by the layout, so what the view holds is not what the call spells.
PLACED = frozenset(('left', 'top', 'width', 'height', 'initial'))
# Lever: calls made while reading an expression. Anything else is `UNKNOWN`: no app code runs.
PURE = frozenset((abs, float, int, round, len, str, bool, tuple, list, sum, sorted, repr, divmod, pow,
                  *(value for value in vars(math).values() if callable(value))))
# Lever: types whose methods are called while reading (`label.upper()`).
PLAIN = (str, bytes, tuple, frozenset, int, float, bool)
DEPTH = 8                       # helpers followed below a call, and names followed above a use
NUDGE = 0.01                    # the share of a place's value it is first moved by where its effect is unknown (`Row.push`)
WIDE = 48                       # characters of an expression a key shows
BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
          ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow}
UNARY = {ast.USub: operator.neg, ast.UAdd: operator.pos, ast.Not: operator.not_}
COMPARE = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt, ast.LtE: operator.le,
           ast.Gt: operator.gt, ast.GtE: operator.ge, ast.Is: operator.is_, ast.IsNot: operator.is_not,
           ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b}
DATA = (int, float, str, bool, type(None), tuple, list, dict)
TEXTS = {}                      # real path -> Text, of the file's head when it was read


class Unknown:
    """What an expression is when reading it would run app code."""
    __slots__ = ()

    def __repr__(self):
        return 'unknown'


UNKNOWN = Unknown()


def plain(thing):
    """The function a view, a wrapper or a method is of."""
    for _ in range(32):
        definition = getattr(thing, '__gui_definition__', None)
        inner = definition[0] if definition else getattr(thing, '__wrapped__', None) or getattr(thing, '__func__', None)
        if inner is None:
            break
        thing = inner
    return thing


def raw(value):
    """`value` without the tape: a recorded scalar is its number."""
    kind = type(value)
    if kind.__name__ == '_Scalar':
        return value.value
    if kind in (tuple, list):
        return kind(raw(item) for item in value)
    return value


class Text:
    """One reading of a file: its text at `head`, parsed."""

    def __init__(self, file):
        self.file, self.head = file, file.head
        self.text = file.text
        self.tree = ast.parse(self.text)
        self.lines = self.text.split('\n')
        self.starts = [0]
        for line in self.lines:
            self.starts.append(self.starts[-1] + len(line) + 1)

    def offset(self, line, column):
        """The character a line and a UTF-8 column of the parser stand for."""
        text = self.lines[line - 1]
        return self.starts[line - 1] + (column if text.isascii() else len(text.encode()[:column].decode()))

    def span(self, node):
        return self.offset(node.lineno, node.col_offset), self.offset(node.end_lineno, node.end_col_offset)

    def function(self, func):
        """The `def` of `func`: by its name and the line its code starts on (a decorator's, or its own)."""
        code, last = func.__code__, None
        for node in ast.walk(self.tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == func.__name__:
                if code.co_firstlineno in (node.lineno, *(found.lineno for found in node.decorator_list)):
                    return node
                last = node
        return last


def reading(path):
    """The `Text` of the file at `path` as it is now. A click waits for a file nobody has read yet."""
    from meltygui.model.source_file_model import opened
    if not os.path.isfile(path):
        raise OSError(f'No source file: {path}')        # typed at a prompt, built from a string
    file = opened(path)
    if not file.loaded:
        file.native.wait(False)
        file.arrive()
    found = TEXTS.get(file.path)
    if found is None or found.head != file.head:
        found = TEXTS[file.path] = Text(file)
    return found


class Span:
    """Characters of a file, brought forward over the splices made since they were read (as `Tree.where`)."""
    __slots__ = ('file', 'low', 'high', 'version')

    def __init__(self, text, node):
        self.file, self.version = text.file, text.head
        self.low, self.high = text.span(node)

    def where(self):
        """(low, high) in the text as it is now; None when an edit touched its ends."""
        file, low, high = self.file, self.low, self.high
        entries = file.since(self.version)
        if entries is None:
            return None
        for _, _, at, gone, came, _ in entries:
            end = at + gone
            if end < low or (end == low and gone):
                low, high = low + came - gone, high + came - gone
            elif (at == low and end == high and gone) or (low <= at and end <= high):
                high += came - gone
            elif not (at > high or (at == high and gone)):
                return None
        self.low, self.high, self.version = low, high, file.head
        return low, high

    def put(self, text):
        """Splice `text` over the span. False when the span is lost."""
        where = self.where()
        if where is None:
            return False
        if self.file.native.slice(*where) != text:
            self.file.splice(*where, text)
            self.low, self.high, self.version = where[0], where[0] + len(text), self.file.head
        return True


class Def:
    """A running function's `def` in its file, and how the running code follows an edit of it."""

    def __init__(self, text, func, node):
        self.func, self.span = func, Span(text, node)
        self.first, self.indent = node.lineno, node.col_offset

    def swap(self):
        """Make the running function the code its file now holds: the `def` alone is compiled, and
        its code replaces the function's in place (the surface runs its views again: `RetainedGui.flush`)."""
        where, func = self.span.where(), self.func
        if where is None:
            return False
        source = self.span.file.native.slice(*where)
        if self.indent:
            source = '\n' * (self.first - 2) + 'if 1:\n' + ' ' * self.indent + source
        else:
            source = '\n' * (self.first - 1) + source
        try:
            module = compile(source, func.__code__.co_filename, 'exec', dont_inherit=True)
        except SyntaxError:
            return False
        for code in module.co_consts:
            if isinstance(code, types.CodeType) and code.co_name == func.__name__:
                if code.co_freevars != func.__code__.co_freevars:
                    return False            # a closure: its cells cannot be given to other code
                func.__code__ = code
                return True
        return False


class Place:
    """Where the code holds a value. `label` is how the code spells it; `helper`: inside a helper's
    body, which other callers share."""
    label = ''
    helper = False

    def read(self):
        raise NotImplementedError

    def write(self, value):
        """Write `value` where it is held, in the code and in the running app. False when it cannot be."""
        raise NotImplementedError


class Literal(Place):
    """A literal in a function's body or in a call's arguments."""

    def __init__(self, text, node, owner, value, label, helper):
        self.span, self.owner, self.value = Span(text, node), owner, value
        self.label, self.helper = label, helper

    def read(self):
        return self.value

    def write(self, value):
        from meltygui.model.tree_model import spell
        where = self.span.where()
        if where is None:
            return False
        if not self.span.put(spell(value, self.span.file.native.slice(*where))):
            return False
        self.value = value
        self.owner.swap()
        return True


class Field(Place):
    """An attribute of a class or a module, or a key below it. `owner` is the class, or a module's
    namespace (`item`); `path` the keys from the attribute down."""

    def __init__(self, owner, member, path, label):
        self.owner, self.member, self.path, self.label = owner, member, path, label
        self.item = type(owner) is dict
        self.span = None            # where the code assigns it: looked for on the first write

    def top(self):
        return self.owner[self.member] if self.item else getattr(self.owner, self.member)

    def read(self):
        value = self.top()
        for key in self.path:
            value = value[key]
        return value

    def write(self, value):
        from meltygui.model.tree_model import spell
        if self.path:
            held = self.top()
            for key in self.path[:-1]:
                held = held[key]
            try:
                held[self.path[-1]] = value         # in place: the dict keeps its identity
            except TypeError:
                return False
        elif self.item:
            self.owner[self.member] = value
        else:
            setattr(self.owner, self.member, value)
        kept = None if self.item else saved(self.owner, self.member)
        if kept is not None and type(kept[0]).__name__ == 'Pickled':
            return True                             # a pickle's field: the live class is what is saved
        if self.span is None:
            self.span = self.locate() or False
        if self.span:
            where = self.span.where()
            if where is not None and self.span.put(spell(value, self.span.file.native.slice(*where))) and kept is not None:
                from meltygui.core.runtime.app_save import spelled
                try:
                    kept[0].held[kept[1]] = spelled(self.top())     # the file agrees with the class again
                except TypeError:
                    pass
        return True

    def locate(self):
        """The `Span` of the value in the code: the assignment in the class body or at the top of
        the module, then down its dict and list displays by `path`."""
        from meltygui.core.runtime.paths import module_file
        owner = self.owner
        path = owner.get('__file__') if self.item else module_file(owner)
        if not path or not os.path.exists(path):
            return None
        text = reading(os.path.abspath(path))
        body = text.tree.body
        for name in () if self.item else owner.__qualname__.split('.'):
            body = next((node.body for node in body if isinstance(node, ast.ClassDef) and node.name == name), None)
            if body is None:
                return None
        node = None
        for found in body:
            target = found.targets[0] if isinstance(found, ast.Assign) and len(found.targets) == 1 else getattr(found, 'target', None)
            if isinstance(target, ast.Name) and target.id == self.member and getattr(found, 'value', None) is not None:
                node = found.value
        for key in self.path:
            if isinstance(node, ast.Dict):
                node = next((value for name, value in zip(node.keys, node.values)
                             if isinstance(name, ast.Constant) and name.value == key), None)
            elif isinstance(node, (ast.List, ast.Tuple)) and type(key) is int and -len(node.elts) <= key < len(node.elts):
                node = node.elts[key]
            else:
                return None
        return Span(text, node) if node is not None else None


def saved(owner, member):
    """(kept, label) of the `@save` class that keeps the field `member` of `owner`, or None."""
    from meltygui.core.runtime.app_save import _kept
    for kept in _kept.values():
        for found, name, label in kept.fields:
            if found is owner and name == member:
                return kept, label
    return None


class Traced:
    """What an expression was read as: its value, the place it is (when it is exactly one), every
    place it reads, and for a tuple display its items."""
    __slots__ = ('value', 'place', 'deps', 'items')

    def __init__(self, value, place=None, deps=(), items=None):
        self.value, self.place, self.deps, self.items = value, place, deps, items


NOTHING = Traced(UNKNOWN)
FELL = Traced(None)             # a helper's statements ended without a return (`Scope.run`)


def merged(*found):
    """The places of several readings, each once, in the order met."""
    return tuple(dict.fromkeys(place for traced in found for place in traced.deps))


class Scope:
    """One function being read: its `def`, what its parameters are bound to, and for a helper the
    locals assigned so far. `node`: the live view whose body this is (its parameters are then
    followed to its own caller)."""

    def __init__(self, tracer, func, args, node=0, helper=False):
        self.tracer, self.func, self.args, self.node, self.helper = tracer, func, args, node, helper
        code = tracer.codes.get(func)
        if code is None:
            # Read once an inspection: its places stay the same objects over the edits it makes.
            text = reading(os.path.abspath(func.__code__.co_filename))
            defn = text.function(func)
            code = tracer.codes[func] = text, defn, Def(text, func, defn) if defn is not None else None
        self.text, self.defn, self.owner = code
        self.locals = {}
        self.assigns = None

    def assigned(self, name, line):
        """The expression last assigned to the local `name` above `line`; None when it is no local
        here, UNKNOWN when what gave it its value is no plain assignment (a loop, an unpacking)."""
        if self.assigns is None:
            self.assigns = found = {}
            pending = list(self.defn.body) if self.defn is not None else []
            while pending:
                node = pending.pop()
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
                    continue
                if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                    found.setdefault(node.targets[0].id, []).append((node.lineno, node.value))
                    pending.append(node.value)
                    continue
                if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                    found.setdefault(node.id, []).append((node.lineno, None))
                pending.extend(ast.iter_child_nodes(node))
        found = self.assigns.get(name)
        if not found:
            return None
        above = [entry for entry in found if entry[0] < line]
        if not above:
            return UNKNOWN
        at, value = max(above, key=lambda entry: entry[0])
        return UNKNOWN if value is None else (at, value)

    def name(self, name, line):
        tracer = self.tracer
        if name in self.locals:
            return self.locals[name]
        if name in self.args:
            bound = self.args[name]
            if not isinstance(bound, Traced):
                bound = self.args[name] = bound()
            return bound
        code = self.func.__code__
        if name in code.co_varnames:
            if self.helper:
                return NOTHING
            found = self.assigned(name, line)
            if found is UNKNOWN or tracer.depth >= DEPTH:
                return NOTHING
            if found is not None:
                tracer.depth += 1
                try:
                    return self.read(found[1], found[0])
                finally:
                    tracer.depth -= 1
            if self.node:
                return tracer.parameter(self.node, name)
            return NOTHING
        if name in code.co_freevars:
            cell = self.func.__closure__[code.co_freevars.index(name)]
            try:
                return Traced(cell.cell_contents)
            except ValueError:
                return NOTHING
        namespace = self.func.__globals__
        if name in namespace:
            value = namespace[name]
            if isinstance(value, DATA):
                return tracer.leaf(tracer.field(namespace, name, (), name))
            return Traced(value)
        if hasattr(builtins, name):
            return Traced(getattr(builtins, name))
        return NOTHING

    def literal(self, node, value):
        """The place of a literal of this function's code."""
        tracer = self.tracer
        key = ('literal', id(node))
        place = tracer.places.get(key)
        if place is None:
            label = ast.get_source_segment(self.text.text, node) or repr(value)
            if self.helper:
                label = f'{self.func.__name__} {label}'
            place = tracer.places[key] = Literal(self.text, node, self.owner, value, label, self.helper)
        return tracer.leaf(place)

    def read(self, node, line=None):
        """Follow the expression `node` back to what holds its value."""
        tracer = self.tracer
        line = line or node.lineno
        kind = type(node)
        if kind is ast.Constant:
            if type(node.value) in (int, float, str, bool):
                return self.literal(node, node.value)
            return Traced(node.value)
        if kind is ast.Name:
            return self.name(node.id, line)
        if kind in (ast.Tuple, ast.List):
            if node.elts and all(type(item) is ast.Constant or (type(item) is ast.UnaryOp and type(item.operand) is ast.Constant)
                                 for item in node.elts):
                return self.literal(node, ast.literal_eval(node))       # a colour: one place, written whole
            items = [self.read(item, line) for item in node.elts]
            values = [item.value for item in items]
            value = UNKNOWN if any(found is UNKNOWN for found in values) else (tuple if kind is ast.Tuple else list)(values)
            return Traced(value, None, merged(*items), items)
        if kind is ast.Attribute:
            base = self.read(node.value, line)
            owner = base.value
            if owner is UNKNOWN:
                return Traced(UNKNOWN, None, base.deps)
            static = inspect.getattr_static(owner, node.attr, UNKNOWN)
            if isinstance(owner, type) and isinstance(static, DATA):
                defined = next((found for found in owner.__mro__ if node.attr in vars(found)), owner)
                return tracer.leaf(tracer.field(defined, node.attr, (), f'{owner.__name__}.{node.attr}'))
            if isinstance(owner, types.ModuleType):
                value = getattr(owner, node.attr, UNKNOWN)
                if isinstance(value, DATA) and node.attr in vars(owner):
                    return tracer.leaf(tracer.field(vars(owner), node.attr, (), f'{owner.__name__.rsplit(".", 1)[-1]}.{node.attr}'))
                return Traced(value)
            if isinstance(static, (property, types.FunctionType)) and not isinstance(owner, type):
                if isinstance(owner, PLAIN) or isinstance(static, types.FunctionType):
                    return Traced(getattr(owner, node.attr), None, base.deps)
                return Traced(UNKNOWN, None, base.deps)             # a property runs code
            try:
                return Traced(getattr(owner, node.attr), None, base.deps)
            except AttributeError:
                return Traced(UNKNOWN, None, base.deps)
        if kind is ast.Subscript:
            base, key = self.read(node.value, line), self.read(node.slice, line)
            deps = merged(base, key)
            held, at = raw(base.value), raw(key.value)
            if held is UNKNOWN or at is UNKNOWN or type(held) not in (dict, list, tuple):
                return Traced(UNKNOWN, None, deps)
            try:
                value = held[at]
            except (LookupError, TypeError):
                return Traced(UNKNOWN, None, deps)
            place = base.place
            if type(place) is Field and isinstance(at, (str, int)):
                below = tracer.field(place.owner, place.member, place.path + (at,), f'{place.label}[{at!r}]')
                found = tracer.leaf(below)
                # (A key written as a literal is spelled in the place's label: it is no place of its own.)
                return Traced(found.value, below, merged(found, NOTHING if type(key.place) is Literal else key))
            return Traced(value, None, deps)
        if kind is ast.BinOp and type(node.op) in BINARY:
            left, right = self.read(node.left, line), self.read(node.right, line)
            return Traced(tracer.apply(BINARY[type(node.op)], left.value, right.value), None, merged(left, right))
        if kind is ast.UnaryOp and type(node.op) in UNARY:
            found = self.read(node.operand, line)
            return Traced(tracer.apply(UNARY[type(node.op)], found.value), None, found.deps)
        if kind is ast.Compare and len(node.ops) == 1 and type(node.ops[0]) in COMPARE:
            left, right = self.read(node.left, line), self.read(node.comparators[0], line)
            return Traced(tracer.apply(COMPARE[type(node.ops[0])], left.value, right.value), None, merged(left, right))
        if kind is ast.IfExp:
            test = self.read(node.test, line)
            if test.value is UNKNOWN:
                return Traced(UNKNOWN, None, test.deps)
            found = self.read(node.body if test.value else node.orelse, line)
            return Traced(found.value, found.place, merged(test, found), found.items)
        if kind is ast.BoolOp:
            found, met = NOTHING, []
            for item in node.values:
                found = self.read(item, line)
                met.append(found)
                if found.value is UNKNOWN or bool(found.value) is isinstance(node.op, ast.Or):
                    break
            return Traced(found.value, found.place if len(met) == 1 else None, merged(*met))
        if kind is ast.JoinedStr:
            parts, met = [], []
            for item in node.values:
                if type(item) is ast.Constant:
                    parts.append(item.value)
                    continue
                found = self.read(item.value, line)
                met.append(found)
                value = raw(found.value)
                if value is UNKNOWN or item.conversion != -1:
                    return Traced(UNKNOWN, None, merged(*met))
                spec = self.read(item.format_spec, line).value if item.format_spec is not None else ''
                parts.append(format(value, spec))
            return Traced(''.join(parts), None, merged(*met))
        if kind is ast.Call:
            return self.call(node, line)
        return NOTHING

    def call(self, node, line):
        """A call in an expression: a pure builtin is made, a plain helper's body is read, the rest is unknown."""
        tracer = self.tracer
        callee = self.read(node.func, line)
        if any(type(item) is ast.Starred for item in node.args) or any(item.arg is None for item in node.keywords):
            return Traced(UNKNOWN, None, callee.deps)
        args = [self.read(item, line) for item in node.args]
        named = {item.arg: self.read(item.value, line) for item in node.keywords}
        met = (callee, *args, *named.values())
        deps = merged(*met)
        target = callee.value
        if target is UNKNOWN:
            return Traced(UNKNOWN, None, deps)
        values = [item.value for item in args]
        if target in (max, min) and len(values) == 2 and not named and UNKNOWN not in values:
            return Traced(tracer.extreme(target, *values), None, deps)
        pure = target in PURE if getattr(target, '__hash__', None) else False
        method = isinstance(getattr(target, '__self__', None), PLAIN) and not isinstance(target.__self__, types.ModuleType)
        if pure or method:
            given = [raw(value) for value in values]
            words = {name: raw(item.value) for name, item in named.items()}
            if UNKNOWN in given or UNKNOWN in words.values():
                return Traced(UNKNOWN, None, deps)
            try:
                return Traced(target(*given, **words), None, deps)
            except Exception:
                return Traced(UNKNOWN, None, deps)
        func = plain(target)
        if type(func) is types.FunctionType and not getattr(target, '__gui__', False) and tracer.depth < DEPTH:
            try:
                bound = inspect.signature(func).bind(*args, **named)
            except (TypeError, ValueError):
                return Traced(UNKNOWN, None, deps)
            try:
                below = Scope(tracer, func, dict(bound.arguments), helper=True)
            except (OSError, SyntaxError):
                return Traced(UNKNOWN, None, deps)
            if below.defn is not None:
                for name, parameter in inspect.signature(func).parameters.items():
                    if name not in below.args and parameter.default is not parameter.empty:
                        below.args[name] = Traced(parameter.default)
                tracer.depth += 1
                try:
                    found = below.run(below.defn.body)
                finally:
                    tracer.depth -= 1
                if found is FELL:
                    return Traced(None, None, deps)
                if found is not None:
                    return Traced(found.value, found.place, merged(found, *met), found.items)
        return Traced(UNKNOWN, None, deps)

    def run(self, body):
        """Read a helper's statements in order: assignments, conditions that can be read, the return.
        FELL when they end without a return; None when it does anything else (a loop, a call for
        its effect): the helper is then unknown."""
        for node in body:
            kind = type(node)
            if kind is ast.Expr and type(node.value) is ast.Constant:
                continue                    # its docstring
            if kind is ast.Assign and len(node.targets) == 1 and type(node.targets[0]) is ast.Name:
                self.locals[node.targets[0].id] = self.read(node.value)
            elif kind is ast.Return:
                return self.read(node.value) if node.value is not None else Traced(None)
            elif kind is ast.If:
                test = self.read(node.test)
                if test.value is UNKNOWN:
                    return None
                found = self.run(node.body if test.value else node.orelse)
                if found is None:
                    return None
                if found is not FELL:
                    return Traced(found.value, found.place, merged(test, found), found.items)
            else:
                return None
        return FELL


class Tracer:
    """The reading of one inspection: its places, each once, and the tape when one records."""

    def __init__(self, cache):
        self.cache = cache
        self.places = {}            # what a place is of -> Place: a field read twice is one place
        self.sites = {}             # node -> (Scope, ast.Call) or None
        self.codes = {}             # function -> (Text, its def, Def)
        self.depth = 0
        self.recorder = None        # the layout tape, while an expression is read for its rates
        self.seeds = {}             # Place -> (seed name, scalar), of that tape

    def field(self, owner, member, path, label):
        key = ('field', id(owner), member, path)
        place = self.places.get(key)
        if place is None:
            place = self.places[key] = Field(owner, member, path, label)
        return place

    def leaf(self, place):
        """A place read: its value, and on a recording tape a number is a seed of its own."""
        value = place.read()
        if self.recorder is not None and type(value) in (int, float):
            seed = self.seeds.get(place)
            if seed is None:
                name = f's{len(self.seeds)}'
                seed = self.seeds[place] = (name, self.recorder.seed(name, value))
            value = seed[1]
        return Traced(value, place, (place,))

    def apply(self, function, *values):
        """An operator on what was read. The tape has no rule for some (`**`, `//`): the numbers
        are then used, and the rate through it is lost, not guessed."""
        if any(value is UNKNOWN for value in values):
            return UNKNOWN
        try:
            return function(*values)
        except TypeError:
            try:
                return function(*(raw(value) for value in values))
            except Exception:
                return UNKNOWN
        except Exception:
            return UNKNOWN

    def extreme(self, target, a, b):
        if self.recorder is not None:
            try:
                return (self.recorder.maximum if target is max else self.recorder.minimum)(a, b)
            except (TypeError, ValueError):
                pass
        return self.apply(target, raw(a), raw(b))

    def parameter(self, node, name):
        """What the live view `node` holds for its parameter `name`: followed to the call that
        declares it, else what the view was last passed or keeps."""
        found = site(self, node)
        if found is not None:
            scope, call = found
            for parameter, expression in arguments(self.cache.records[node][2], call):
                if parameter == name:
                    return scope.read(expression)
        value, passed = self.cache.invocations.get(node, (UNKNOWN, {}))
        func = self.cache.records[node][2]
        if names(func)[:1] == (name,) and value is not inspect.Parameter.empty:
            return Traced(value)
        if name in passed:
            return Traced(passed[name])
        try:
            return Traced(getattr(self.cache.states[node], name))
        except (AttributeError, KeyError):
            return NOTHING


def names(func):
    """The parameters of `func` a value can be passed to by position."""
    return tuple(name for name, parameter in inspect.signature(func).parameters.items()
                 if parameter.kind is not parameter.VAR_KEYWORD)


def arguments(func, call):
    """(parameter, expression) of what `call` passes to `func`, in the order written."""
    order = names(func)
    for at, item in enumerate(call.args):
        if type(item) is ast.Starred or at >= len(order):
            break
        yield order[at], item
    for item in call.keywords:
        if item.arg is not None:
            yield item.arg, item.value


def calls(scope, target, depth=0):
    """Every (scope, call) of the view `target` in the function of `scope`, and in the plain
    functions and immediate views it calls (a cached view is a node of its own: not looked into)."""
    from meltygui.core.rendering import gui_any
    found, pending = [], list(scope.defn.body) if scope.defn is not None else []
    inner = []
    while pending:
        node = pending.pop(0)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            continue
        if type(node) is ast.Call:
            callee = scope.read(node.func).value
            if callee is not UNKNOWN:
                body = plain(callee)
                if body is target or callee is gui_any.draw_any:
                    found.append((scope, node))
                elif type(body) is types.FunctionType and depth < 3 and body.__module__.partition('.')[0] != 'meltygui':
                    definition = getattr(callee, '__gui_definition__', None)
                    if definition is None or definition[1].get('use_cache', True) is False:
                        inner.append((body, node))
        pending[:0] = ast.iter_child_nodes(node)
    if not found:
        for body, node in inner:
            try:
                bound = inspect.signature(body).bind_partial(
                    *(scope.read(item) for item in node.args if type(item) is not ast.Starred),
                    **{item.arg: scope.read(item.value) for item in node.keywords if item.arg})
                found.extend(calls(Scope(scope.tracer, body, dict(bound.arguments)), target, depth + 1))
            except (TypeError, ValueError, OSError, SyntaxError):
                continue
    return found


def root(cache):
    """The function of the surface's root view when it is immediate (no node of the graph)."""
    import sys
    name = cache.imgui_input.root
    if not name:
        return None
    module, _, path = name.partition(':')
    thing = sys.modules.get(module)
    for part in path.split('.'):
        thing = getattr(thing, part, None)
    thing = plain(thing)
    return thing if type(thing) is types.FunctionType else None


def site(tracer, node):
    """(scope, call): the call that declares the live view `node`, in the code of the view around
    it. None for a root, or when no call to it is found there."""
    if node in tracer.sites:
        return tracer.sites[node]
    tracer.sites[node] = None
    cache = tracer.cache
    target = cache.records[node][2]
    parent = cache.graph.parent(node)
    caller = cache.records[parent][2] if parent in cache.records else root(cache)
    if caller is None or type(caller) is not types.FunctionType:
        return None
    try:
        scope = Scope(tracer, caller, {}, node=parent if parent in cache.records else 0)
    except (OSError, SyntaxError):
        return None
    found = calls(scope, target)
    if len(found) > 1:
        value, passed = cache.invocations.get(node, (UNKNOWN, {}))
        first = names(target)[:1]

        def agrees(entry):
            for name, expression in arguments(target, entry[1]):
                if type(expression) is ast.Constant and name not in PLACED:
                    held = value if (name,) == first else passed.get(name, expression.value)
                    if name == 'name' or name not in SKIP:
                        if held != expression.value:
                            return False
            return True
        agreeing = [entry for entry in found if agrees(entry)]
        if len(agreeing) > 1 and len(agreeing) == len(found):
            # Nothing tells them apart but their order: the same place among the views this one is declared beside.
            beside = [other for other, record in cache.records.items()
                      if record[2] is target and cache.graph.parent(other) == parent]
            at = beside.index(node) if node in beside else 0
            agreeing = agreeing[at:at + 1] or agreeing[:1]
        found = agreeing[:1] or found[:1]
    if found:
        tracer.sites[node] = found[0]
    return tracer.sites[node]


def same(a, b):
    if type(a) in (int, float) and type(b) in (int, float):
        return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)
    try:
        return bool(a == b)
    except Exception:
        return a is b


class Row:
    """One argument of the call: its expression, read and written through the places it reaches."""

    def __init__(self, inputs, name, expression, scope):
        self.inputs, self.name, self.expression, self.scope = inputs, name, expression, scope
        traced = scope.read(expression)
        self.deps = traced.deps
        held = self.held()
        # What the code reads as now is what the view holds: else the call was misread (a branch
        # not taken, another site), and only what the view holds is shown.
        self.sure = raw(traced.value) is not UNKNOWN and (name in PLACED or held is UNKNOWN or same(raw(traced.value), held))
        self.direct = traced.place is not None and type(traced.place) is Literal and not traced.place.helper
        # For a value the code cannot be read for (`push`): what a unit of a place was seen to change,
        # the last (place, its value, what the view held) seen together, the write on its way to
        # the view, and the value still asked for.
        self.seen_rates, self.seen, self.sent, self.goal, self.tries = {}, None, None, None, 0
        self.said = None            # the number last solved for (`read`)

    def held(self):
        """What the view was last passed for this argument."""
        cache, node = self.inputs.cache, self.inputs.node
        value, passed = cache.invocations.get(node, (UNKNOWN, {}))
        if names(cache.records[node][2])[:1] == (self.name,):
            return UNKNOWN if value is inspect.Parameter.empty else value
        return passed.get(self.name, UNKNOWN)

    def read(self):
        if self.sure:
            value = raw(self.scope.read(self.expression).value)
            if value is not UNKNOWN:
                # A number solved for reads back as it was written while the code says it to within
                # the rounding of the place that was moved: the field that returned it has no new input.
                said = self.said
                if said is not None and type(value) is float and math.isclose(value, said, rel_tol=1e-9, abs_tol=1e-9):
                    return said
                return value
        if self.sent is not None:
            self.observe()
        held = self.held()
        return None if held is UNKNOWN else held

    def write(self, value):
        if not self.sure:
            return type(value) in (int, float) and type(self.held()) in (int, float) and self.push(value)
        traced = self.scope.read(self.expression)
        if traced.place is not None:
            return traced.place.write(value)
        if traced.items is not None and type(value) in (tuple, list) and len(value) == len(traced.items):
            done = False
            for item, new in zip(traced.items, value):
                if item.place is not None and not same(raw(item.value), new):
                    done = item.place.write(new) or done
            return done
        if type(value) in (int, float) and type(raw(traced.value)) in (int, float):
            return self.solve(value)
        return False

    def lever(self):
        """The place a value that cannot be read is pushed through: the first number among its
        places that was not seen to leave it alone, one of the call or a field before a helper's."""
        for place in sorted(self.deps, key=lambda place: place.helper):
            if type(place.read()) in (int, float) and self.seen_rates.get(place) != 0.0:
                return place
        return None

    def push(self, target):
        """Write the number `target` to a value the code could not be read for (a loop's variable is
        in it, a call into C): move one of its places and let the app say what that did. The first
        step is a nudge; `observe` measures the real change once the view around this one has
        run, and steps again until the view holds `target` (a secant over real frames).
        A place that changes nothing is put back and the next one is tried."""
        if self.sent is not None:
            self.observe()
        place = self.lever()
        held = self.held()
        if place is None or held is UNKNOWN:
            self.goal = None
            return False
        if self.sent is None and (self.seen is None or self.seen[0] is not place):
            self.seen = place, place.read(), held
        _, start, was = self.seen
        rate = self.seen_rates.get(place)
        if rate:
            at = start + (target - was) / rate
        else:
            # Not tried yet: a nudge towards the target (Lever: `NUDGE` of its size), to see what it does.
            at = start + math.copysign(max(abs(start) * NUDGE, 1.0 if type(start) is int else NUDGE), target - was)
        if type(start) is int:
            at = round(at)
        cache = self.inputs.cache
        if not place.write(float(f'{at:.12g}') if type(at) is float else at):
            return False
        self.sent = place, cache.executor.runs, cache.imgui_input.serial
        self.goal = target
        return True

    def observe(self):
        """What the last `push` did, once the app has run with it: the rate of its place, and the
        next step while the view does not hold the value asked for."""
        place, mark, serial = self.sent
        cache, node = self.inputs.cache, self.inputs.node
        parent = cache.graph.parent(node) if node in cache.records else 0
        if not (cache.executor.ran_since(parent, mark) if parent in cache.records else cache.imgui_input.serial >= serial + 2):
            return
        self.sent = None
        _, start, was = self.seen
        at, held = place.read(), self.held()
        if held is UNKNOWN or at == start:
            return
        rate = self.seen_rates[place] = float(f'{(held - was) / (at - start):.9g}')
        goal, self.goal = self.goal, None
        if not rate:
            place.write(start)              # it does not move this value: as it was
            self.seen = None
            self.inputs.wrote()
        else:
            self.seen = place, at, held
        if goal is not None and not same(held, goal) and self.tries < 6:
            self.tries += 1
            if self.push(goal):
                self.inputs.wrote()
        else:
            self.tries = 0

    def taped(self):
        """(recorder, scalar or None): the expression read on a recording tape, a seed per numeric place."""
        from meltygui_imgui.layout import Recorder
        tracer = self.scope.tracer
        recorder = tracer.recorder = Recorder()
        tracer.seeds = {}
        try:
            # (The tape records inside an ImGui frame: outside one, as in a test, one is made for it.)
            with self.inputs.cache.capture_frame(), recorder:
                value = self.scope.read(self.expression).value
        except RuntimeError:
            return None, None       # no ImGui context: nothing records
        finally:
            tracer.recorder = None
        return recorder, value if type(value).__name__ == '_Scalar' else None

    def rates(self):
        """{place: change of this value per unit of each numeric place}, by finite replay; None
        where the tape lost the way (an operation without a rule)."""
        if not self.sure:
            # Not read from the code: what `push` has seen the app do so far.
            return {place: self.seen_rates.get(place) for place in self.deps if type(place.read()) in (int, float)}
        recorder, value = self.taped()
        found = {}
        if recorder is None:
            return found
        for place, (name, seed) in self.scope.tracer.seeds.items():
            rate = None
            if value is not None:
                step = max(abs(seed.value), 1.0) * 1e-3
                above = recorder.at(**{name: seed.value + step})._value(value)
                below = recorder.at(**{name: seed.value - step})._value(value)
                if above is not None and below is not None:
                    rate = float(f'{(above - below) / (2.0 * step):.9g}')
            found[place] = rate
        return found

    def solve(self, target):
        """Write the number `target` by moving one place: a place of the call or a field before a
        constant inside a helper (which other callers share), the first that moves the value.
        Each step replays the tape at the new value, so a product is exact; a place that cannot
        reach the target (a clamp) is skipped. Lever: the order of `order`."""
        recorder, value = self.taped()
        if value is None:
            return False
        seeds = self.scope.tracer.seeds
        order = sorted(seeds, key=lambda place: place.helper)
        for place in order:
            name, seed = seeds[place]
            start = at = seed.value
            step = max(abs(start), 1.0) * 1e-3
            for _ in range(12):
                here = recorder.at(**{name: at})._value(value)
                slope = (recorder.at(**{name: at + step})._value(value) - recorder.at(**{name: at - step})._value(value)) / (2.0 * step)
                if not slope or not math.isfinite(slope):
                    break
                at += (target - here) / slope
                if abs(recorder.at(**{name: at})._value(value) - target) <= 1e-9 * max(1.0, abs(target)):
                    if type(start) is int and float(at).is_integer():
                        at = int(at)
                    self.said = target
                    return place.write(float(f'{at:.12g}') if type(at) is float else at)
        return False


class Sources(dict):
    """The places an argument's value comes from, by how the code spells them, and under
    `rates` what a unit of each changes."""

    def __init__(self, row):
        self.row = row
        self.places = {}
        fit = row.inputs.fit
        for place in row.deps:
            label, at = fit(place.label, True), 1
            while label in self.places or label == 'rates':
                at += 1
                label = fit(f'{place.label} #{at}', True)
                if at > len(row.deps) + 1:
                    label = f'#{at}'
            self.places[label] = place
        dict.__init__(self, {label: place.read() for label, place in self.places.items()})
        if any(type(place.read()) in (int, float) for place in row.deps):
            dict.__setitem__(self, 'rates', {})

    def __getitem__(self, key):
        if key == 'rates':
            # (Under the labels the places have here.)
            labels = {place: label for label, place in self.places.items()}
            value = {labels[place]: rate for place, rate in self.row.rates().items() if place in labels}
        else:
            value = self.places[key].read()
        dict.__setitem__(self, key, value)
        return value

    def __setitem__(self, key, value):
        if key != 'rates' and self.places[key].write(value):
            dict.__setitem__(self, key, value)
            self.row.inputs.wrote()

    def get(self, key, default=None):
        return self[key] if key in self else default


class Inputs(dict):
    """The inputs of the live view `node` of `cache`: what its caller passes, by parameter. A key is
    the parameter's name for a literal, and the argument as the call spells it (`level=Mix.gain`)
    for anything else; the bare name reads and writes that too. An argument that is no single
    place has its places under `'<name> from'` (`Sources`). Empty for a view nothing calls (a root)."""

    def __init__(self, cache, node, fit=None):
        dict.__init__(self)
        self.cache, self.node = cache, node
        # fit(text, middle): a key as short as its place needs it (inspection.fitting); None: as written.
        self.fit = fit or (lambda text, middle=False: text)
        self.rows = {}              # key -> Row
        self.below = {}             # key -> Sources
        self.alias = {}             # parameter name -> its key
        self.view = cache.records[node][2]
        self.call = None            # (file, line) of the call, for whoever wants to say where
        tracer = Tracer(cache)
        found = site(tracer, node)
        if found is None:
            return
        scope, call = found
        self.call = scope.text.file.path, call.lineno
        for name, expression in arguments(self.view, call):
            if name in SKIP:
                continue
            row = Row(self, name, expression, scope)
            key = name
            if not row.direct:
                spelled = ' '.join((ast.get_source_segment(scope.text.text, expression) or '').split())
                key = self.fit(f'{name}={spelled[:WIDE]}')
                if key in self.rows or key in self.below:
                    key = name          # cut to what another key is: the name alone is its own
            self.rows[key] = row
            self.alias[name] = key
            dict.__setitem__(self, key, row.read())
            if row.deps and not row.direct and not (len(row.deps) == 1 and row.sure and type(expression) in (ast.Attribute, ast.Name)):
                sources = self.below[f'{name} from'] = Sources(row)
                dict.__setitem__(self, f'{name} from', sources)

    def __getitem__(self, key):
        key = self.alias.get(key, key)
        if key in self.below:
            return self.below[key]
        value = self.rows[key].read()
        dict.__setitem__(self, key, value)
        return value

    def __setitem__(self, key, value):
        key = self.alias.get(key, key)
        row = self.rows.get(key)
        if row is not None and row.write(value):
            self.wrote()

    def get(self, key, default=None):
        key = self.alias.get(key, key)
        return self[key] if dict.__contains__(self, key) else default

    def wrote(self):
        """A place was written: every view of every surface runs once more, in the next frame and
        where its caller declares it, since any of them may read the place. It is the path a
        written style rule takes (`relative_style.EDITS`, RetainedGui._renew): a view that already
        ran in this frame does not run twice in it, and a child follows its caller's new arguments."""
        from meltygui.core.styling import relative_style
        relative_style.EDITS[0] += 1
        if self.cache.request_frame:
            self.cache.request_frame()


# How `draw_collection` reads them: by their own item methods, never the dict's stored copy.
keyed_as(Inputs, keys=list, get=Inputs.__getitem__, put=Inputs.__setitem__, count=len)
keyed_as(Sources, keys=list, get=Sources.__getitem__, put=Sources.__setitem__, count=len)
