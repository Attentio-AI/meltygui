"""Where the values a view is called with come from, found in one real run of its caller.

    traced = build(channels)                # the same body, its reads and literals tagged
    with recording(trace):                  # core/input/inspection.py does this for a right click
        traced.function(**arguments)        # the run the frame makes anyway: nothing runs twice
    trace.calls[node].args['level'].grad    # {Field Mix.gain: 1.5, Literal boost #1: 36.0, ...}

This generalizes the layout derivatives (layout_trace.py, docs/GUI_LAYOUT_AD.md) from geometry
sinks to the arguments of `@gui` calls, and from numbers to every literal type. That tracer runs
`_Scalar` proxies on the binding's tape, which belongs to one ImGui window of one frame and
cannot be nested in a run that draws real views. Here a tagged value IS the value:

- `Float` / `Int` are a float and an int (subclasses) that carry `grad`, {origin: d value / d
  origin}: a forward derivative through `+ - * / ** abs min max`, in any helper, any module.
  Everything else (`//`, `round`, a C call, a format) sees a plain number and drops the tag.
- `Str` / `Tuple` carry {origin: None}: who they are, no rate. Two equal literals are two
  origins, a field read twice is one.

What is tagged, in a traced body (`_Rewrite`): literals and field reads (`Mix.gain`,
`Look.metrics['row']['space']`, a module's `GAP`) inside call arguments, assigned values and
returns. Calls go through `Traced.call`: a `@gui` view gets its arguments noted (`Trace.calls`)
and plain; a helper written in app code runs its own traced body, so its literals and reads are
origins too; anything else is handed plain values.

An origin is a place a write can go (`Origin.write`): a class or module field through
`Source.tree` (the live class follows: app_save._tree_edit), a literal by a splice of the file
and a swap of the function's code from the new text (`Traced.recode`: an `@os_window` app has no
hotswap of its own), a parameter nobody passed through the view's state.

Levers: `user_code` (which helpers are traced), `TAGGED` (the types that carry a tag),
`_Rewrite` (what a traced body tags), `Field.write` (where a field's edit goes).
Limits: lambdas, comprehensions and nested functions are left as written; bool, None and enum
values carry no tag; a body whose file no longer holds the code that runs is not traced.
"""
import ast
import os
import sys
import sysconfig
import types
import copy
import dis
import weakref

from meltygui.core.rendering.gui_prototype import FILLED, positional
from meltygui.core.runtime import dispatch

# The recording a traced body writes to (`Trace`), or None: its hooks then hand values on untouched.
ACTIVE = None
# function -> (the code it was built from, Traced or None)
BUILT = weakref.WeakKeyDictionary()
# Lever: top level packages whose plain functions are never traced as helpers (their own type
# checks are written for exact builtins), beside the standard library and site-packages.
FRAMEWORK = frozenset(('meltygui', 'meltygui_imgui', 'meltygui_pro', 'melty_code_editor'))
_LIBRARIES = tuple(os.path.realpath(path) + os.sep for path in
                   {sysconfig.get_path(name) for name in ('stdlib', 'platstdlib', 'purelib', 'platlib')} if path)
HOOKS = ('_mt_call', '_mt_lit', '_mt_get', '_mt_name', '_mt_params')


def _mixed(mine, scale, other=None, other_scale=0.0):
    grad = {origin: rate * scale for origin, rate in mine.items()} if mine else {}
    if other:
        for origin, rate in other.items():
            grad[origin] = grad.get(origin, 0.0) + rate * other_scale
    return grad


def _made(value, grad):
    """`value` carrying `grad` when it is a number that can: an exact float or int."""
    kind = value.__class__
    if kind is float:
        return Float(value, grad)
    if kind is int:
        return Int(value, grad)
    return value


class _Number:
    """Arithmetic of a tagged number: the plain result, and its derivative when it is a number."""

    def __add__(self, other):
        return _made(self.plain + plain(other), _mixed(self.grad, 1.0, getattr(other, 'grad', None), 1.0))

    __radd__ = __add__

    def __sub__(self, other):
        return _made(self.plain - plain(other), _mixed(self.grad, 1.0, getattr(other, 'grad', None), -1.0))

    def __rsub__(self, other):
        return _made(plain(other) - self.plain, _mixed(self.grad, -1.0))

    def __mul__(self, other):
        a, b = self.plain, plain(other)
        value = a * b
        if value.__class__ not in (float, int) or b.__class__ not in (float, int):
            return value
        return _made(value, _mixed(self.grad, b, getattr(other, 'grad', None), a))

    __rmul__ = __mul__

    def __truediv__(self, other):
        a, b = self.plain, plain(other)
        value = a / b
        if value.__class__ is not float:
            return value
        return Float(value, _mixed(self.grad, 1.0 / b, getattr(other, 'grad', None), -a / (b * b)))

    def __rtruediv__(self, other):
        a, b = plain(other), self.plain
        value = a / b
        if value.__class__ is not float:
            return value
        return Float(value, _mixed(self.grad, -a / (b * b)))

    def __pow__(self, other, mod=None):
        a, b = self.plain, plain(other)
        value = pow(a, b) if mod is None else pow(a, b, mod)
        if mod is not None or value.__class__ not in (float, int) or b.__class__ not in (float, int):
            return value
        try:
            return _made(value, _mixed(self.grad, b * a ** (b - 1)))
        except (ZeroDivisionError, OverflowError, ValueError):
            return value

    def __neg__(self):
        return _made(-self.plain, _mixed(self.grad, -1.0))

    def __pos__(self):
        return self

    def __abs__(self):
        return self if self.plain >= 0 else -self


class Float(_Number, float):
    __slots__ = ('grad',)

    def __new__(cls, value, grad):
        made = float.__new__(cls, value)
        made.grad = grad
        return made

    plain = property(float)

    def __reduce__(self):
        return float, (float(self),)        # kept anywhere (a state, a pickle), it is the float


class Int(_Number, int):
    def __new__(cls, value, grad):
        made = int.__new__(cls, value)
        made.grad = grad
        return made

    plain = property(int)

    def __reduce__(self):
        return int, (int(self),)


class Str(str):
    def __new__(cls, value, grad):
        made = str.__new__(cls, value)
        made.grad = grad
        return made

    def __reduce__(self):
        return str, (str(self),)


class Tuple(tuple):
    def __new__(cls, value, grad):
        made = tuple.__new__(cls, value)
        made.grad = grad
        return made

    def __reduce__(self):
        return tuple, (tuple(self),)


TAGGED = {float: Float, int: Int, str: Str, tuple: Tuple}
_TAGS = (Float, Int, Str, Tuple)


def tag(value, origin):
    kind = TAGGED.get(value.__class__)
    if kind is None:
        return value
    return kind(value, {origin: 1.0 if kind is Float or kind is Int else None})


def plain(value):
    """`value` without its tag: the exact builtin, through one level of tuple, list and dict."""
    kind = value.__class__
    if kind is Float:
        return float(value)
    if kind is Int:
        return int(value)
    if kind is Str:
        return str(value)
    if kind is Tuple or kind is tuple:
        if kind is tuple and not any(item.__class__ in _TAGS for item in value):
            return value
        return tuple(map(plain, value))
    if kind is list and any(item.__class__ in _TAGS for item in value):
        return list(map(plain, value))
    if kind is dict and any(item.__class__ in _TAGS for item in value.values()):
        return {key: plain(item) for key, item in value.items()}
    return value


def user_code(module, path):
    """Whether a function of `module`, written in `path`, is app code: its helpers are traced."""
    if not module or module.partition('.')[0] in FRAMEWORK or not path.endswith('.py'):
        return False
    return not os.path.realpath(path).startswith(_LIBRARIES)


def written(thing):
    """The Python file `thing` (a class, a module) is written in, or None."""
    module = thing if isinstance(thing, types.ModuleType) else sys.modules.get(getattr(thing, '__module__', None))
    path = getattr(module, '__file__', None)
    return path if path and path.endswith('.py') and os.path.isfile(path) else None


def loaded(path):
    """The `File` of `path` with its text here: a right click may wait for the io thread once."""
    from meltygui.model.source_file_model import opened
    file = opened(path)
    if not file.loaded:
        file.native.wait(False)
        file.arrive()
    return file


def reading(scope):
    """The tree of a `Source(thing)` as the text is now: a write lands on what is there."""
    file = scope.file
    if not file.loaded:
        file.native.wait(True)
        file.arrive()
    tree = scope.tree
    if file.grown.version != file.head:
        file.grown.read()
        tree = scope.tree
    return tree


class Origin:
    """One place a value is decided. Equal origins are one place: their rates add."""
    __slots__ = ('key', 'label', '__weakref__')
    code = True         # a write goes to source text (False: to a live object only)

    def __hash__(self):
        return hash(self.key)

    def __eq__(self, other):
        return other.__class__ is self.__class__ and other.key == self.key

    def __repr__(self):
        return f'<{self.__class__.__name__} {self.label}>'


class Field(Origin):
    """A value read off an object: `root` and the attributes and items that lead to it."""
    __slots__ = ('root', 'steps')

    def __init__(self, root, steps, label):
        self.root, self.steps, self.label = root, steps, label
        owner = root
        for item, key in steps[:-1]:
            owner = owner[key] if item else getattr(owner, key)
        self.key = ('field', id(owner), steps[-1])

    def read(self):
        value = self.root
        for item, key in self.steps:
            value = value[key] if item else getattr(value, key)
        return value

    @property
    def code(self):
        root = self.root
        if not isinstance(root, (type, types.ModuleType)) or written(root) is None:
            return False
        return not (isinstance(root, type) and pickled(root))

    def write(self, value):
        """Into the code that says it, where there is some: the assignment in the class or module
        (`Source.tree`: the file, every editor on it and the live class follow). Else, and when
        the code is an expression the tree will not take, into the live object."""
        root, steps = self.root, self.steps
        if self.code:
            try:
                from meltygui.model.source_model import Source
                branch = reading(Source(root))
                for _, key in steps[:-1]:
                    branch = branch[key]
                branch[steps[-1][1]] = value
            except Exception:
                pass                    # no single literal assignment there: the live value still changes
        try:
            if self.read() == value and not isinstance(root, types.ModuleType):
                return True
        except Exception:
            pass
        owner = root
        for item, key in steps[:-1]:
            owner = owner[key] if item else getattr(owner, key)
        item, key = steps[-1]
        try:
            if item:
                owner[key] = value
            else:
                setattr(owner, key, value)
        except Exception:
            return False
        return True


class Literal(Origin):
    """The `index`th tagged literal of a function's body: its text is where it is decided."""
    __slots__ = ('fn', 'index')

    def __init__(self, fn, index, label):
        self.fn, self.index, self.label = fn, index, label
        self.key = ('literal', id(fn), index)

    def read(self):
        traced = build(self.fn)
        return traced.literals[self.index][2] if traced is not None and self.index < len(traced.literals) else None

    def write(self, value):
        traced = build(self.fn)         # of the code as it is now: every earlier write was read again
        return traced is not None and traced.splice(self.index, value)


class Param(Origin):
    """A parameter of the view `node` that its caller did not decide: the view's state holds it."""
    __slots__ = ('trace', 'node', 'name')
    code = False

    def __init__(self, trace, node, name, label):
        self.trace, self.node, self.name, self.label = trace, node, name, label
        self.key = ('param', node, name)

    def read(self):
        state = self.trace.cache.states.get(self.node)
        return getattr(state, self.name, None)

    def write(self, value):
        state = self.trace.cache.states.get(self.node)
        if state is None:
            return False
        setattr(state, self.name, value)
        return True


def pickled(cls):
    """Whether `cls` is a `@save` class kept in a pickle: its field is the live value, not its default's text."""
    from meltygui.core.runtime.app_save import Pickled, _kept
    return any(isinstance(kept, Pickled) and kept.cls is cls for kept in _kept.values())


def field(root, steps, label):
    """The origin of the value at `steps` from `root`, or None where nothing could be written:
    a C module, an object that is no place. A class's field belongs to the class that defines it."""
    item, key = steps[0]
    if isinstance(root, type):
        if not item:
            for base in root.__mro__:
                if key in vars(base):
                    root = base
                    break
        if written(root) is None:
            return None
    elif isinstance(root, types.ModuleType):
        if written(root) is None:
            return None
    elif not item and len(steps) == 1 and key not in getattr(root, '__dict__', {key: 0}):
        # An instance that reads its class's default: the class decides it.
        for base in type(root).__mro__:
            if key in vars(base):
                if vars(base)[key].__class__ in TAGGED and written(base) is not None:
                    root = base
                break
    if isinstance(root, (type, types.ModuleType)) and len(steps) == 1:
        label = f'{root.__qualname__ if isinstance(root, type) else root.__name__.rpartition(".")[2]}.{key}'
    return Field(root, steps, label)


class Call:
    """One call a traced body made: the callee and the values it was handed, by parameter name
    where the callee is a view, still tagged."""
    __slots__ = ('callee', 'args', 'view')

    def __init__(self, callee, args, view):
        self.callee, self.args, self.view = callee, args, view


def body_of(view):
    """The function a `@gui` view runs: its body."""
    definition = view.__dict__.get('__gui_definition__')
    return definition[0] if definition is not None else getattr(view, '__wrapped__', None)


class Trace:
    """What one inspection records: the calls that declared the views of `chain` (the inspected
    view first, then the views around it), kept until each is made again."""

    def __init__(self, cache, chain):
        self.cache = cache
        self.chain = chain                  # nodes, the inspected one first
        self.inner = {outer: inner for inner, outer in zip(chain, chain[1:])}
        self.calling = []                   # the calls being made, innermost last
        self.calls = {}                     # node -> the Call that declared it last
        self.landed = None                  # called when the inspected view's call was made again
        self.missed = None                  # called with a view of the chain whose known call is an older one
        self.exact = set()                  # those views: every call that may be theirs is asked for its state
        self.views = {}                     # view -> its call from a traced body (`view`)
        self.resolved = {}                  # callee -> what a traced body calls in its place (`Traced.call`)
        self.origins = {}                   # (id of the root, steps) -> the Field read there

    def arrived(self, node):
        """`node` of the chain runs: the innermost call being made is the one that declares it."""
        record = self.calling[-1] if self.calling else None
        func = self.cache.records[node][2]
        if record is None:
            # It runs by itself (the frame put its run off, or something woke it). When it was given
            # other values than the call known for it, that call is an older one: its caller runs
            # again and finds the call by the view's state (`view`, `exact`).
            known = self.calls.get(node)
            if known is not None and known.view and self.missed is not None and not self.agrees(known, node, func):
                self.exact.add(node)
                self.missed(node)
            return
        if record.view:
            if body_of(record.callee) is func:
                self.calls[node] = record
            return
        # A plain function that hands its arguments on to the view (`draw_any`): the ones the
        # view was really given under that name.
        value, arguments = self.cache.invocations[node]
        names, first = positional(func)
        found = {}
        args, kwargs = record.args
        if args and first is not None and _same(args[0], value):
            found[first] = args[0]
        for name, item in kwargs.items():
            if name == first and _same(item, value) or name in arguments and _same(item, arguments[name]):
                found[name] = item
        if found:
            self.calls[node] = Call(record.callee, found, True)

    def agrees(self, record, node, func):
        """Whether `record` passes the view `node` the values it has now."""
        value, arguments = self.cache.invocations[node]
        first = positional(func)[1]
        for name, item in record.args.items():
            if name == first:
                if not _same(item, value):
                    return False
            elif name in arguments and not _same(item, arguments[name]):
                return False
        return True

    def view(self, callee):
        """The call of the view `callee` from a traced body, with its arguments noted. A call that
        may be the one declaring the next view of the chain without running it (the same body, the
        value it has now) is asked for that view's state (`return_extras`), which says whether it
        was. One that changes what the view is given runs it, and the view says so itself (`arrived`)."""
        made = self.views.get(callee)
        if made is not None:
            return made
        func = body_of(callee)
        try:
            names, first = positional(func)
        except (TypeError, ValueError):
            return callee
        cache = self.cache
        records, invocations, inner, calling, stack = cache.records, cache.invocations, self.inner, self.calling, cache.stack
        exact = self.exact

        def call(*args, **kwargs):
            bound = {}
            if args and first is not None:
                bound[first] = args[0]
                bound.update(zip(names[1:], args[1:]))
            bound.update(kwargs)
            record = Call(callee, bound, True)
            child = inner.get(stack[-1]) if stack else None
            if child is not None and (child not in records or records[child][2] is not func
                                      or child not in exact and args and not _same(args[0], invocations[child][0])):
                child = None
            passed = {name: plain(value) for name, value in kwargs.items()}
            if child is not None:
                passed['return_extras'] = True
            calling.append(record)
            try:
                result = callee(*map(plain, args), **passed)
            finally:
                calling.pop()
            if child is None:
                return result
            if len(result) == 3 and result[2] is not None and result[2] is cache.states.get(child):
                self.calls[child] = record
                exact.discard(child)
                if child == self.chain[0] and self.landed is not None:
                    self.landed()
            return result if kwargs.get('return_extras') else result[:2]
        self.views[callee] = call
        return call

    def other(self, callee):
        """The call of anything that is traced no further: it is handed plain values."""
        def call(*args, **kwargs):
            self.calling.append(Call(callee, (args, kwargs), False))
            try:
                return callee(*map(plain, args), **{name: plain(value) for name, value in kwargs.items()})
            finally:
                self.calling.pop()
        return call

    def expand(self, grad, seen=()):
        """`grad` with every parameter of a view of the chain replaced by what its caller passed."""
        found = {}
        for origin, rate in grad.items():
            inner = None
            if origin.__class__ is Param and origin.node not in seen:
                record = self.calls.get(origin.node)
                if record is not None:
                    inner = getattr(record.args.get(origin.name), 'grad', None)
            if inner:
                for deeper, chained in self.expand(inner, seen + (origin.node,)).items():
                    found[deeper] = _add(found.get(deeper, 0.0), _times(rate, chained))
            else:
                found[origin] = _add(found.get(origin, 0.0), rate)
        return found


def _same(a, b):
    if a is b:
        return True
    try:
        return bool(plain(a) == b)
    except Exception:
        return False


def _times(a, b):
    return None if a is None or b is None else a * b


def _add(a, b):
    return None if a is None or b is None else a + b


class Traced:
    """A function's body compiled again from the text of its file, with its reads, literals and
    calls handed to the hooks below. `function` shares the globals, defaults and closure of `fn`."""

    def __init__(self, fn, code, file):
        self.fn, self.code, self.file = fn, code, file
        self.literals = []                  # (line, column, value, text, end line, end column): file lines from 0, characters
        self.labels = []                    # label of each field read
        self.origins = {}                   # literal index -> its Literal
        self.function = None
        self.user = user_code(fn.__module__, code.co_filename)

    # The hooks a traced body calls. Each hands the value on untouched when nothing records.

    def lit(self, at, value):
        if ACTIVE is None:
            return value
        origin = self.origins.get(at)
        if origin is None:
            origin = self.origins[at] = Literal(self.fn, at, f'{self.fn.__name__} #{at + 1}')
        return tag(value, origin)

    def get(self, at, value, steps):
        root = value
        for item, key in steps:
            value = value[key] if item else getattr(value, key)
        trace = ACTIVE
        if trace is None or value.__class__ not in TAGGED:
            return value
        try:
            origin = trace.origins.get((id(root), steps), trace)
            if origin is trace:
                origin = trace.origins[id(root), steps] = field(root, steps, self.labels[at])
        except Exception:
            origin = None                   # (a key that cannot be hashed, an object that cannot be walked)
        return value if origin is None else tag(value, origin)

    def name(self, at, name, value):
        if ACTIVE is None or value.__class__ not in TAGGED:
            return value
        module = sys.modules.get(self.fn.__module__)
        if module is None or vars(module) is not self.fn.__globals__ or written(module) is None:
            return value
        return tag(value, Field(module, ((False, name),), name))

    def params(self, names, values):
        """At the top of the body: when this run is a view of the chain, its parameters are
        origins of their own until the caller's call says where they came from."""
        trace = ACTIVE
        if trace is None or not trace.cache.stack:
            return values
        cache = trace.cache
        node = cache.stack[-1]
        if node not in trace.inner or cache.records[node][2] is not self.fn:
            return values
        trace.arrived(node)
        label = self.fn.__name__
        return tuple(value if name in FILLED else tag(value, Param(trace, node, name, f'{label}.{name}'))
                     for name, value in zip(names, values))

    def call(self, callee):
        trace = ACTIVE
        if trace is None:
            return callee
        try:
            return trace.resolved[callee]
        except (KeyError, TypeError):
            pass
        if getattr(callee, '__gui__', False):
            made = trace.view(callee)
        else:
            kind = callee.__class__
            made = None
            if kind is types.BuiltinFunctionType:
                # (`min`, `max`, `abs`, `sum` hand back or add what they are given: the tag lives.)
                made = callee if callee.__module__ == 'builtins' else trace.other(callee)
            else:
                fn = callee.__func__ if kind is types.MethodType else callee
                if fn.__class__ is types.FunctionType:
                    traced = build(fn, helper=True)
                    if traced is not None:
                        made = traced.function if fn is callee else types.MethodType(traced.function, callee.__self__)
            if made is None:
                made = trace.other(callee)
        try:
            trace.resolved[callee] = made   # (until a function's code is swapped: `recode`, Inspection.refreshed)
        except TypeError:
            pass
        return made

    def place(self, at):
        """(low, high) of literal `at` in the file's text as it is now, in characters, and its text."""
        line, column, _, text, end, stop = self.literals[at]
        whole = self.file.text
        low = 0
        for _ in range(line):
            low = whole.index('\n', low) + 1
        high = low
        for _ in range(end - line):
            high = whole.index('\n', high) + 1
        return low + column, high + stop, text

    def splice(self, at, value):
        """Write `value` over literal `at` in the file and run the function from the new text."""
        from meltygui.model.tree_model import spell
        if dispatch.code(self.fn) is not self.code:
            return False
        try:
            low, high, old = self.place(at)
        except ValueError:
            return False
        if self.file.fixed or self.file.native.slice(low, high) != old:
            return False                    # the file is not the code that runs: nothing is written
        text = spell(plain(value), old)
        if text == old:
            return True
        if '\n' in text:
            return False
        self.file.splice(low, high, text)
        return self.recode()

    def recode(self):
        """Swap the function's code for the one its text in the file says now: what a hotswap
        does, for the one function (the framework runs its views again: RetainedGui.flush)."""
        made = _parse(self.fn, self.code, self.file)
        if made is None:
            return False
        node, shift, _ = made
        code = _assemble(node, self.code, shift, self.code.co_filename, ())
        if code is None or code.co_freevars != self.code.co_freevars:
            return False
        dispatch.recode(self.fn, code.replace(co_qualname=self.code.co_qualname))
        if ACTIVE is not None:
            ACTIVE.resolved.clear()         # its traced body is another one from here on
        return True


def _parse(fn, code, file):
    """(the `def` as a syntax tree, what to add to its line numbers for the file's, the file's
    lines) from the file's text as it is now, or None when the text has no such function there."""
    lines = file.text.split('\n')
    first = code.co_firstlineno - 1         # the first decorator's line, or the `def`
    stop = min(len(lines), first + 64)
    while first < stop and not lines[first].lstrip().startswith('def '):
        first += 1
    if first >= stop:
        return None
    last = max((end or 0) for _, end, _, _ in code.co_positions())
    indent = len(lines[first]) - len(lines[first].lstrip())
    text = '\n'.join(lines[first:last]) + '\n'
    try:
        tree = ast.parse('if 1:\n' + text if indent else text)
    except SyntaxError:
        return None
    node = tree.body[0].body[0] if indent else tree.body[0]
    if not isinstance(node, ast.FunctionDef) or node.name != fn.__name__:
        return None
    return node, first - (1 if indent else 0), lines


def _assemble(node, code, shift, path, hooks):
    """The code of the `def` in `node` with the free variables of `code` and the names `hooks`
    as cells: compiled inside a function that has them as parameters, never run."""
    node.decorator_list = []
    node.returns = None
    arguments = node.args
    arguments.defaults, arguments.kw_defaults = [], [None] * len(arguments.kwonlyargs)
    for arg in (*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs, arguments.vararg, arguments.kwarg):
        if arg is not None:
            arg.annotation = None
    factory = ast.FunctionDef(
        name='_mt_factory', decorator_list=[], returns=None, type_params=[],
        args=ast.arguments(posonlyargs=[], args=[ast.arg(arg=name) for name in (*code.co_freevars, *hooks)],
                           kwonlyargs=[], kw_defaults=[], defaults=[]),
        body=[node, ast.Return(value=ast.Name(id=node.name, ctx=ast.Load()))])
    module = ast.Module(body=[factory], type_ignores=[])
    ast.fix_missing_locations(module)
    ast.increment_lineno(module, shift)
    try:
        compiled = compile(module, path, 'exec', dont_inherit=True)
    except (SyntaxError, ValueError, TypeError):
        return None
    outer = next(const for const in compiled.co_consts if isinstance(const, types.CodeType))
    return next((const for const in outer.co_consts
                 if isinstance(const, types.CodeType) and const.co_name == node.name), None)


def _alike(a, b):
    """Whether two code objects are the same program: the file still holds the code that runs.
    Compared by instruction, since a body compiled alone differs in one way from the same body
    compiled in its module: a call on a name the module imports (`imgui.text()`) is no method call there."""
    if len(a.co_code) != len(b.co_code) or len(a.co_consts) != len(b.co_consts):
        return False
    for x, y in zip(dis.get_instructions(a), dis.get_instructions(b)):
        if x.opname != y.opname:
            return False
        left, right = x.argval, y.argval
        if isinstance(left, types.CodeType):
            if not isinstance(right, types.CodeType) or not _alike(left, right):
                return False
        elif left.__class__ is not right.__class__ or left != right:
            return False
    return True


def _literal(node):
    """Whether `node` is a number, a text or a tuple of numbers written out: a literal to tag."""
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        node = node.operand
        return isinstance(node, ast.Constant) and node.value.__class__ in (int, float)
    if isinstance(node, ast.Constant):
        return node.value.__class__ in (int, float, str)
    return False


class _Rewrite(ast.NodeTransformer):
    """Hand a body's calls, and the literals and reads in its call arguments, assigned values
    and returns, to the hooks of `traced`. Nested scopes are left as they are written."""

    def __init__(self, traced, lines, shift, names):
        self.traced, self.lines, self.shift = traced, lines, shift
        self.names = names              # the module's names that hold a taggable value
        self.value = False              # inside an argument, an assigned value or a return

    def hook(self, name, node, *arguments):
        made = ast.Call(func=ast.Name(id=name, ctx=ast.Load()), args=list(arguments), keywords=[])
        return ast.copy_location(made, node)

    def column(self, line, offset):
        text = self.lines[line]
        return offset if text.isascii() else len(text.encode()[:offset].decode())

    def literal(self, node):
        line, end = node.lineno - 1 + self.shift, node.end_lineno - 1 + self.shift
        column, stop = self.column(line, node.col_offset), self.column(end, node.end_col_offset)
        text = self.lines[line][column:stop] if line == end else None
        if text is None:
            return node
        literals = self.traced.literals
        literals.append((line, column, ast.literal_eval(node), text, end, stop))
        return self.hook('_mt_lit', node, ast.Constant(value=len(literals) - 1), node)

    def inside(self, node):
        before, self.value = self.value, True
        try:
            return self.visit(node)
        finally:
            self.value = before

    def scope(self, node):
        return node

    visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = visit_Lambda = scope
    visit_ListComp = visit_SetComp = visit_DictComp = visit_GeneratorExp = visit_JoinedStr = scope

    def visit_Call(self, node):
        if isinstance(node.func, ast.Call):
            node.func = self.visit(node.func)
        node.args = [self.inside(arg) for arg in node.args]
        for keyword in node.keywords:
            keyword.value = self.inside(keyword.value)
        node.func = self.hook('_mt_call', node.func, node.func)
        return node

    def visit_Assign(self, node):
        node.value = self.inside(node.value)
        return node

    visit_AnnAssign = visit_AugAssign = visit_Return = lambda self, node: self.assigned(node)

    def assigned(self, node):
        if node.value is not None:
            node.value = self.inside(node.value)
        return node

    def visit_Constant(self, node):
        return self.literal(node) if self.value and _literal(node) else node

    def visit_UnaryOp(self, node):
        if self.value and _literal(node):
            return self.literal(node)
        return self.generic_visit(node)

    def visit_Tuple(self, node):
        if (self.value and isinstance(node.ctx, ast.Load) and node.elts
                and all(_literal(item) and not isinstance(getattr(item, 'value', None), str) for item in node.elts)):
            return self.literal(node)
        return self.generic_visit(node)

    def chain(self, node):
        """`a.b['c'].d` read off a name: the name and the steps, or None."""
        steps = []
        while True:
            if isinstance(node, ast.Attribute):
                steps.append(ast.Tuple(elts=[ast.Constant(value=False), ast.Constant(value=node.attr)], ctx=ast.Load()))
                node = node.value
            elif isinstance(node, ast.Subscript) and not any(isinstance(part, ast.Slice) for part in ast.walk(node.slice)):
                steps.append(ast.Tuple(elts=[ast.Constant(value=True), node.slice], ctx=ast.Load()))
                node = node.value
            else:
                break
        if not steps or not isinstance(node, ast.Name):
            return None
        return node, ast.Tuple(elts=steps[::-1], ctx=ast.Load())

    def read(self, node):
        if not self.value or not isinstance(node.ctx, ast.Load):
            return self.generic_visit(node)
        found = self.chain(node)
        if found is None:
            return self.generic_visit(node)
        root, steps = found
        self.traced.labels.append(ast.unparse(node))
        return self.hook('_mt_get', node, ast.Constant(value=len(self.traced.labels) - 1), root, steps)

    visit_Attribute = visit_Subscript = read

    def visit_Name(self, node):
        if self.value and isinstance(node.ctx, ast.Load) and node.id in self.names:
            return self.hook('_mt_name', node, ast.Constant(value=0), ast.Constant(value=node.id), node)
        return node


def build(fn, helper=False):
    """The traced body of `fn`, made once for the code it has; None when it cannot be traced: no
    Python file, a generator, a file that no longer holds this code. `helper`: only app code."""
    code = dispatch.code(fn)
    kept = BUILT.get(fn)
    if kept is not None and kept[0] is code:
        traced = kept[1]
        return None if traced is None or helper and not traced.user else traced
    traced = _build(fn, code)
    BUILT[fn] = code, traced
    return None if traced is None or helper and not traced.user else traced


def _build(fn, code):
    path = code.co_filename
    if code.co_flags & 0x2A0 or not path.endswith('.py') or not os.path.isfile(path):   # generator, coroutine, async generator
        return None
    try:
        file = loaded(path)
        made = _parse(fn, code, file)
    except Exception:
        return None
    if made is None:
        return None
    node, shift, lines = made
    plain_code = _assemble(copy.deepcopy(node), code, shift, path, ())
    if plain_code is None or not _alike(plain_code, code):
        return None                     # the file has moved on from the code that runs
    traced = Traced(fn, code, file)
    local = set(code.co_varnames) | set(code.co_cellvars) | set(code.co_freevars)
    names = {name for name in code.co_names
             if name not in local and fn.__globals__.get(name).__class__ in TAGGED}
    rewrite = _Rewrite(traced, lines, shift, names)
    node.body = [rewrite.visit(statement) for statement in node.body]
    arguments = node.args
    simple = [arg.arg for arg in (*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs)]
    if simple:
        # name, ... = _mt_params(('name', ...), (name, ...)): the first thing the body does.
        targets = ast.Tuple(elts=[ast.Name(id=name, ctx=ast.Store()) for name in simple], ctx=ast.Store())
        values = ast.Tuple(elts=[ast.Name(id=name, ctx=ast.Load()) for name in simple], ctx=ast.Load())
        entry = ast.Assign(targets=[targets], value=ast.Call(
            func=ast.Name(id='_mt_params', ctx=ast.Load()), keywords=[],
            args=[ast.Constant(value=tuple(simple)), values]), lineno=node.lineno, col_offset=0)
        docstring = node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant)
        node.body.insert(1 if docstring else 0, ast.copy_location(entry, node))
    made = _assemble(node, code, shift, path, HOOKS)
    if made is None:
        return None
    hooks = dict(zip(HOOKS, (traced.call, traced.lit, traced.get, traced.name, traced.params)))
    cells = dict(zip(code.co_freevars, fn.__closure__ or ()))
    cells.update((name, types.CellType(hook)) for name, hook in hooks.items())
    function = types.FunctionType(made.replace(co_qualname=code.co_qualname), fn.__globals__, fn.__name__,
                                  fn.__defaults__, tuple(cells[name] for name in made.co_freevars))
    function.__kwdefaults__ = fn.__kwdefaults__
    function.__qualname__, function.__module__ = fn.__qualname__, fn.__module__
    function.__annotations__ = fn.__annotations__
    traced.function = function
    return traced
