"""Where the arguments of a call come from, and a write back into the code that determines them.

    scene = capture(frame)              # the Python stack as a view's body began: one `Scene` a frame
    for call in calls(scene): ...       # the calls that led there as written, innermost first
    call.origins                        # {parameter: Origin}
    origin.read()                       # the value as it is now
    origin.write(value)                 # into the code: a literal, a class field, a module name
    origin.inputs()                     # of a computed argument: {label: Origin}, found on the layout tape

The layout tracer (layout_trace.py) follows geometry arguments of ImGui calls back to the numbers that
feed them. This is the same walk for any argument of any call, started from a live frame instead of a
compiled drawing body:

- `trace` reads the argument's expression. A literal is itself, a name is followed to what assigns it
  (a parameter to the caller's argument, in the caller's frame), `Look.gap` and `table['key']` are a
  field of the object that holds them. Nothing is evaluated that the app did not evaluate itself, and
  a property is never run.
- Anything computed (`boost(Mix.gain)`, `gap * scale`) is a `Derived`: its expression is run once more
  on a layout tape (`Replay`), with every number it reads a seed and every helper beside the app the
  tracer's instrumented copy. The seeds are its inputs, a finite replay of the tape answers what a
  change of one does, and a write of the result solves for one input (`Derived.write`).
- A replay must give the value the view was called with, else the argument is `Opaque`: shown, not written.

Positions are those of the running code. `Unit` keeps the text a code object was compiled from and
brings a place forward over the splices made since (`forward`); a write into a function recompiles
that function from the text as it is and swaps the code in place (`recode`).

Levers: `DEPTH`, `HIDDEN`, `eligible` (which literals are inputs), `Derived.lead` (which input a
written result goes to), `LIBRARY` (the calls that are no app's).
"""
import ast
import builtins
import copy
import gc
import inspect
import os
import sys
import weakref
from contextlib import contextmanager
from numbers import Real
from pathlib import Path
from types import CodeType, FunctionType, MemberDescriptorType, MethodType, ModuleType

MISSING = object()
DEPTH = 12                  # how many steps one argument is followed for
STEP = 1e-3                 # the relative change of an input a rate is read at
# Arguments that say which view it is or how the call is answered: not shown.
HIDDEN = frozenset(('key', 'name', 'popup', 'return_extras', 'draw_state', 'cache', 'event'))
CORE = str(Path(__file__).resolve().parents[1]) + os.sep
PACKAGE = str(Path(__file__).resolve().parents[2]) + os.sep
# Frames between a view's body and the code that called the view, and where a chain of calls ends.
BETWEEN = (CORE + 'rendering' + os.sep, CORE + 'input' + os.sep)
TOPS = frozenset(('flush', 'draw', 'process_host_input'))
# Calls written here are the library's own: the call an app wrote is the one inspected first.
LIBRARY = (CORE, PACKAGE + 'view' + os.sep + 'common' + os.sep)
ROLES = {ast.Add: '+', ast.Sub: '-', ast.Mult: '*', ast.Div: '/'}     # the operators a number is an input of
SCOPES = (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)

class Codes:
    """code object -> value, by identity and held weakly. Two functions with the same text in two
    files are equal as code (a code object compares by what it does, not where it is written)."""
    __slots__ = ('found',)

    def __init__(self):
        self.found = {}

    def get(self, code, default=None):
        entry = self.found.get(id(code))
        return entry[1] if entry is not None and entry[0]() is code else default

    def __contains__(self, code):
        entry = self.found.get(id(code))
        return entry is not None and entry[0]() is code

    def __setitem__(self, code, value):
        key, found = id(code), self.found

        def gone(reference):
            if found.get(key, (None,))[0] is reference:
                del found[key]

        found[key] = (weakref.ref(code, gone), value)


UNITS = Codes()                         # code -> Unit
EPOCHS = Codes()                        # code recompiled here -> (version, text) its positions are of
NEWER = Codes()                         # code -> the code `recode` put in its place
RUNNERS = Codes()                       # code -> [weak reference to each function that runs it]: found once (`recode`)
# Where writes are noted while someone keeps a journal (`journal`): [(origin, the value it had)], or None.
NOTES = [None]


@contextmanager
def journal(notes):
    """Every value written in here is noted in the list `notes` with what it was before: what a
    revert writes back (core/input/inspection.py)."""
    kept, NOTES[0] = NOTES[0], notes
    try:
        yield
    finally:
        NOTES[0] = kept


def note(origin, before):
    """Keep what `origin` held before its first write: a drag writes one place many times."""
    notes = NOTES[0]
    if notes is not None:
        where = origin.place()
        if not any(kept.place() == where for kept, _ in notes):
            notes.append((origin, before))


def latest(code):
    """The code that runs now where `code` ran. (What lay between is forgotten: each holds a text.)"""
    first = code
    while True:
        newer = NEWER.get(code)
        if newer is None:
            break
        code = newer
    if code is not first and NEWER.get(first) is not code:
        NEWER[first] = code
    return code
BASES = {}                              # File -> (version, text) when first looked at: what running code is taken to be compiled from
LINES = {}                              # File -> {version: (lines, starts)}, the last few


def numeric(value):
    return isinstance(value, Real) and not isinstance(value, bool)


def same(a, b):
    if a is b:
        return True
    try:
        if numeric(a) and numeric(b):
            return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))
        return bool(a == b)
    except Exception:
        return False


@contextmanager
def aside():
    """Code read and written in here is no view's reading: the view that runs is not made a reader of
    the file (core/rendering/gui_readers.py, which would run it for every landed reading), and a
    text that is not here yet is waited for."""
    from meltygui.core.rendering.gui_prototype import _window
    token = _window.set(None)
    try:
        yield
    finally:
        _window.reset(token)


# --- the stack ---------------------------------------------------------------
class Scene:
    """One frame of the app as it stood: its code, where it was, what its names held, and the
    frame that called it (`back`). `locals` is None for code that is read without having run."""
    __slots__ = ('code', 'lasti', 'locals', 'globals', 'back', 'held', 'found', 'bound')

    def __init__(self, code, lasti, locals, globals, back=None):
        self.code, self.lasti, self.locals, self.globals, self.back = code, lasti, locals, globals, back
        self.held = self.found = self.bound = MISSING

    @property
    def unit(self):
        if self.held is MISSING:
            self.held = unit(self.code)
        return self.held

    def call(self):
        """The call this frame was making, as its syntax: None where the text is not the running code."""
        if self.found is MISSING:
            unit = self.unit
            self.found = None if unit is None or self.lasti < 0 else unit.call(self.lasti)
        return self.found

    def passed(self):
        """{parameter: expression} of what the caller wrote for this frame's parameters, in the
        caller's frame (`back`); None when the caller's call is not a call of this code."""
        if self.bound is MISSING:
            self.bound = None
            back = self.back
            node = back.call() if back is not None else None
            if node is not None:
                target, shift = body_of(value_of(node.func, back))
                code = getattr(target, '__code__', None)
                if code is self.code or (code is not None and code.co_filename.startswith(BETWEEN)):
                    self.bound = bind(node, self.code, shift)
        return self.bound


def capture(frame, limit=32):
    """The scenes from `frame` out to the frame that ran the tree, innermost first: the frames of
    the framework between a view and its caller are left out."""
    first = last = None
    while frame is not None and limit:
        code = frame.f_code
        name = code.co_filename
        if name.startswith(CORE):
            if not name.startswith(BETWEEN) or code.co_name in TOPS:
                break
        else:
            scene = Scene(code, frame.f_lasti, dict(frame.f_locals), frame.f_globals)
            if last is None:
                first = scene
            else:
                last.back = scene
            last = scene
            limit -= 1
        frame = frame.f_back
    return first


def body_of(target):
    """(the function whose code a call of `target` runs, how many parameters are filled before the call's own)."""
    shift = 0
    if isinstance(target, MethodType):
        target, shift = target.__func__, 1
    for _ in range(8):
        definition = getattr(target, '__gui_definition__', None)
        inner = definition[0] if definition else getattr(target, '__wrapped__', None)
        if inner is None:
            break
        target = inner
    return target, shift


def bind(node, code, shift=0):
    """{parameter of `code`: the expression the call `node` passes for it}, in the order written.
    A keyword is kept under its name whether the code names it or not; '**' is a mapping passed whole."""
    names = code.co_varnames[shift:code.co_argcount]
    found = {}
    for at, argument in enumerate(node.args):
        if isinstance(argument, ast.Starred) or at >= len(names):
            break
        found[names[at]] = argument
    for keyword in node.keywords:
        found[keyword.arg or '**'] = keyword.value
    return found


# --- the text of running code ----------------------------------------------
def loaded(file):
    if not file.loaded:
        file.native.wait(False)
        file.arrive()
    return file


def lines_of(file, version, text):
    kept = LINES.setdefault(file, {})
    found = kept.get(version)
    if found is None:
        lines = text.splitlines(keepends=True)
        starts, at = [], 0
        for line in lines:
            starts.append(at)
            at += len(line)
        starts.append(at)
        while len(kept) > 3:
            del kept[next(iter(kept))]
        found = kept[version] = (lines, starts)
    return found


def forward(file, version, low, high):
    """Where the characters `low .. high` of the text at `version` stand now, or None when an edit
    made since touched their ends (model/tree_model.py, `Tree.where`)."""
    entries = file.since(version)
    if entries is None:
        return None
    for _, _, at, gone, came, _ in entries:
        end = at + gone
        if end < low or (end == low and gone):
            low, high = low + came - gone, high + came - gone
        elif (at == low and end == high and gone) or (low < at and end < high):
            high += came - gone
        elif not (at > high or (at == high and gone)):
            return None
    return low, high


class Span:
    """A place in a file's text, as of one version of it."""
    __slots__ = ('file', 'version', 'low', 'high')

    def __init__(self, file, version, low, high):
        self.file, self.version, self.low, self.high = file, version, low, high

    def now(self):
        return forward(self.file, self.version, self.low, self.high)


def shape(code, base):
    """What two compilations of the same text agree in, whatever line the text starts on: the names,
    the constants and where every instruction stands (`base`: the lines before the text). Not the
    instructions themselves: a call on a name its module imports compiles differently inside that module."""
    return (len(code.co_code), code.co_names, code.co_varnames,
            tuple((line and line - base, end and end - base, low, high) for line, end, low, high in code.co_positions()),
            tuple(shape(item, base) if isinstance(item, CodeType) else item for item in code.co_consts))


class Unit:
    """The text one code object was compiled from: its file, the version of the text its positions
    are of, and its syntax. `fresh` is whether that text compiles to the code that runs."""
    __slots__ = ('held', 'name', 'path', 'free', 'file', 'version', 'lines', 'starts', 'first', 'last', 'tree', 'shift',
                 'calls', 'fresh', 'names', 'places', '__weakref__')

    def __init__(self, code):
        from meltygui.model.source_file_model import opened
        # (Weakly: the unit is kept by its code, and goes with it.)
        self.held, self.name, self.path, self.free = weakref.ref(code), code.co_name, code.co_filename, code.co_freevars
        self.places = list(code.co_positions())
        file = self.file = loaded(opened(code.co_filename))
        epoch = EPOCHS.get(code)
        if epoch is None:
            epoch = BASES.get(file)
            if epoch is None:
                epoch = BASES[file] = (file.head, file.text)
        self.version, text = epoch
        self.lines, self.starts = lines_of(file, self.version, text)
        self.first = code.co_firstlineno
        self.last = max((end or 0 for _, end, _, _ in code.co_positions()), default=self.first)
        source = ''.join(self.lines[self.first - 1:self.last])
        pad = source[:1] in ' \t'
        self.tree = ast.parse('if 1:\n' * pad + source)
        self.shift = self.first - 1 - pad
        self.calls = self.names = None
        self.fresh = code in EPOCHS or code.co_name == '<module>' or self.agrees(code)

    def agrees(self, code):
        try:
            compiled = compile(self.tree, self.path, 'exec', dont_inherit=True)
        except (SyntaxError, ValueError):
            return False
        found = inner(compiled, self.name)
        return found is not None and shape(found, 0) == shape(code, self.shift)

    def call(self, lasti):
        """The call the instruction at `lasti` makes."""
        if self.calls is None:
            self.calls = {(node.lineno + self.shift, node.end_lineno + self.shift, node.col_offset, node.end_col_offset): node
                          for node in ast.walk(self.tree) if isinstance(node, ast.Call)}
        at = lasti // 2
        return self.calls.get(self.places[at]) if at < len(self.places) else None

    def offset(self, line, column):
        """The character of the unit's text at file line `line` (from 1) and UTF-8 column `column`."""
        text = self.lines[line - 1]
        if not text.isascii():
            column = len(text.encode()[:column].decode(errors='ignore'))
        return self.starts[line - 1] + column

    def span(self, node):
        return Span(self.file, self.version, self.offset(node.lineno + self.shift, node.col_offset),
                    self.offset(node.end_lineno + self.shift, node.end_col_offset))

    def text(self, node):
        """The source of `node` as it was compiled."""
        low, high = self.offset(node.lineno + self.shift, node.col_offset), self.offset(node.end_lineno + self.shift, node.end_col_offset)
        base = self.starts[self.first - 1]
        return ''.join(self.lines[self.first - 1:self.last])[low - base:high - base]

    def stores(self, name):
        """The places the function gives `name` a value: (assignments `name = value`, whether anything else binds it)."""
        if self.names is None:
            self.names = {}
            for node in ast.walk(self.tree):
                if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                    self.names.setdefault(node.targets[0].id, [[], False])[0].append(node)
                elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
                    self.names.setdefault(node.target.id, [[], False])[0].append(node)
                elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
                    self.names.setdefault(node.id, [[], False])
            for found in self.names.values():
                found[1] = False
            plain = {id(node.targets[0] if isinstance(node, ast.Assign) else node.target)
                     for found in self.names.values() for node in found[0]}
            for node in ast.walk(self.tree):
                if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)) and id(node) not in plain:
                    self.names[node.id][1] = True
        return self.names.get(name, ((), False))

    def definition(self):
        """The `def` of the unit's own function, or None for a module, a lambda and a class body."""
        body = self.tree.body
        node = body[0].body[0] if self.shift != self.first - 1 else body[0] if body else None
        return node if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) else None


def unit(code):
    """The `Unit` of `code`, or None when its text is not to be had (no file, a text that no longer parses)."""
    found = UNITS.get(code, MISSING)
    if found is MISSING:
        try:
            found = Unit(code)
        except (OSError, SyntaxError, ValueError, IndexError, TypeError):
            found = None
        UNITS[code] = found
    return found


def inner(code, name):
    """The first code object named `name` among the constants of `code`, at any depth."""
    for item in code.co_consts:
        if isinstance(item, CodeType):
            if item.co_name == name:
                return item
            found = inner(item, name)
            if found is not None:
                return found
    return None


def recode(unit):
    """Compile the function of `unit` from the text as it is now and put the code in every function
    that runs it. Returns the new code, or None where that is not possible (a closure, a module's own
    statements): the text is written all the same, and runs from the next launch."""
    file, code = unit.file, unit.held()
    if unit.definition() is None or code is None:
        return None
    code = latest(code)
    where = forward(file, unit.version, unit.starts[unit.first - 1], unit.starts[unit.last])
    if where is None:
        return None
    text = file.text
    source = text[where[0]:where[1]]
    pad = source[:1] in ' \t'
    try:
        tree = ast.parse('if 1:\n' * pad + source)
        node = tree.body[0].body[0] if pad else tree.body[0]
        node.decorator_list = []
        ast.increment_lineno(tree, text.count('\n', 0, where[0]) - pad)
        new = inner(compile(tree, unit.path, 'exec', dont_inherit=True), unit.name)
    except (SyntaxError, ValueError, IndexError, AttributeError):
        return None
    if new is None or new.co_freevars != unit.free:
        return None
    EPOCHS[new] = (file.head, text)
    NEWER[code] = new
    runners = RUNNERS.get(code)
    if runners is None:
        # (A walk of the heap, once a function: a drag recompiles every frame.)
        runners = [weakref.ref(function) for function in gc.get_referrers(code)
                   if isinstance(function, FunctionType) and function.__code__ is code]
    RUNNERS[new] = runners
    for held in runners:
        function = held()
        if function is not None and function.__code__ is code:
            function.__code__ = new
    return new


# --- values read without running anything ---------------------------------------
def static(holder, name):
    """`holder.name` where that is a plain read. A property and any other descriptor is not run."""
    value = inspect.getattr_static(holder, name, MISSING)
    if value is MISSING:
        return MISSING
    if isinstance(value, staticmethod):
        return value.__func__
    if isinstance(value, classmethod):
        return value.__get__(None, holder if isinstance(holder, type) else type(holder))
    if isinstance(value, MemberDescriptorType):
        return getattr(holder, name, MISSING)
    if inspect.isfunction(value):
        return value if isinstance(holder, (type, ModuleType)) else value.__get__(holder)
    if hasattr(type(value), '__get__') and not isinstance(value, type):
        return MISSING
    return value


def value_of(node, scene):
    """What a plain reference holds: a name, `a.b`, `a[key]` of a dict, list or tuple. MISSING for the rest."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if scene.locals is not None and node.id in scene.locals:
            return scene.locals[node.id]
        if node.id in scene.globals:
            return scene.globals[node.id]
        return getattr(builtins, node.id, MISSING)
    if isinstance(node, ast.Attribute):
        holder = value_of(node.value, scene)
        return MISSING if holder is MISSING else static(holder, node.attr)
    if isinstance(node, ast.Subscript):
        holder, key = value_of(node.value, scene), value_of(node.slice, scene)
        if holder is not MISSING and key is not MISSING and isinstance(holder, (dict, list, tuple)):
            try:
                return holder[key]
            except (LookupError, TypeError):
                pass
    return MISSING


def literal(node):
    """Whether `node` is written as a value: a number, a text, True, None, a tuple or list of those."""
    if isinstance(node, ast.Constant):
        return node.value is not Ellipsis
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        return isinstance(node.operand, ast.Constant) and numeric(node.operand.value)
    if isinstance(node, (ast.Tuple, ast.List)):
        return all(literal(item) for item in node.elts)
    return False


# --- origins -----------------------------------------------------------------
class Origin:
    """Where a value comes from. `code`: whether a write lands in source text."""
    __slots__ = ()
    code = False
    label = ''

    def read(self):
        raise NotImplementedError

    def write(self, value):
        return False

    def writable(self):
        return False

    def inputs(self):
        return {}

    def site(self):
        """(path, line) of the code a write changes, or None."""
        return None

    def place(self):
        """What tells this origin from another: two origins of one place are equal in it."""
        return id(self)


class Opaque(Origin):
    """A value whose source was not found: shown, never written. `why` says where the walk stopped."""
    __slots__ = ('value', 'label', 'why')

    def __init__(self, value, label='', why=''):
        self.value, self.label, self.why = value, label, why

    def read(self):
        return self.value


class Literal(Origin):
    """A value written in the code: a write replaces its text and recompiles the function it is in."""
    __slots__ = ('unit', 'span', 'value', 'label', 'ran')
    code = True

    def __init__(self, unit, span, value, label):
        self.unit, self.span, self.value, self.label = unit, span, value, label
        self.ran = unit.held()      # the code it was read from, kept: a later write finds what replaced it (`latest`)

    def read(self):
        return self.value

    def writable(self):
        return self.unit.fresh and self.span.now() is not None

    def place(self):
        where = self.span.now()
        return 'literal', id(self.span.file), where and where[0]

    def site(self):
        where = self.span.now()
        file = self.span.file
        return None if where is None else (file.path, file.text.count('\n', 0, where[0]) + 1)

    def write(self, value):
        from meltygui.model.tree_model import spell
        where = self.span.now() if self.unit.fresh else None
        if where is None:
            return False
        file = self.span.file
        old = file.native.slice(*where)
        if isinstance(self.value, tuple) and isinstance(value, list):
            value = tuple(value)
        text = spell(value, old)
        if text != old:
            note(self, self.value)
            file.splice(where[0], where[1], text)
            self.span = Span(file, file.head, where[0], where[0] + len(text))
            recode(self.unit)
        self.value = value
        return True


def kept_apart(holder):
    """Whether `holder` is a class whose values are kept beside its code (`@save` without `to_code`):
    what it holds now is its saved state's to say, not the text's."""
    saved = sys.modules.get('meltygui.core.runtime.app_save')
    if saved is None or not isinstance(holder, type):
        return False
    return isinstance(saved._kept.get(f'{holder.__module__}.{holder.__qualname__}'), saved.Pickled)


class Field(Origin):
    """A value an object holds under a name or a key: a class's attribute, a module's name, an item
    of a dict or list. A write goes into the text that assigns it where there is one (`binding`), and
    to the live object."""
    __slots__ = ('holder', 'key', 'item', 'parent', 'label', 'bound')

    def __init__(self, holder, key, item=False, parent=None, label=None):
        self.holder, self.key, self.item, self.parent = holder, key, item, parent
        if label is None:
            if item:
                label = f'{parent.label if parent is not None else ""}[{key!r}]'
            elif isinstance(holder, type):
                label = f'{holder.__name__}.{key}'
            else:
                label = str(key)
        self.label = label
        self.bound = MISSING

    def read(self):
        try:
            return self.holder[self.key] if self.item else getattr(self.holder, self.key)
        except (LookupError, AttributeError, TypeError):
            return MISSING

    def place(self):
        return 'field', id(self.holder), self.key, self.item

    @property
    def code(self):
        return self.binding() is not None

    def writable(self):
        if self.binding() is not None:
            return True
        if self.item:
            return isinstance(self.holder, (dict, list)) or (self.parent is not None and self.parent.writable())
        return not isinstance(self.holder, (ModuleType, type)) or not isinstance(vars(self.holder).get(self.key), (FunctionType, type))

    def root(self):
        origin = self
        while origin.item and origin.parent is not None:
            origin = origin.parent
        return origin

    def binding(self):
        """(branch, key) of the text that assigns the value (model/tree_model.py), or None."""
        if self.bound is MISSING:
            self.bound = None
            try:
                self.bound = self.find()
            except Exception:
                pass
        return self.bound

    def find(self):
        from meltygui.model.tree_model import Branch, Code
        if self.item:
            above = self.parent.binding() if isinstance(self.parent, Field) else None
            if above is None:
                return None
            branch = above[0].get(above[1])
        elif isinstance(self.holder, type):
            if kept_apart(self.holder):
                return None
            from meltygui.model.source_model import Source
            scope = Source(self.holder)
            branch = current(scope.file) and scope.tree
        elif isinstance(self.holder, ModuleType) and getattr(self.holder, '__file__', None):
            from meltygui.model.source_file_model import opened
            branch = current(opened(self.holder.__file__)).top
        else:
            return None
        if not isinstance(branch, Branch) or self.key not in branch:
            return None
        return None if isinstance(branch[self.key], Code) else (branch, self.key)

    def site(self):
        bound = self.binding()
        if bound is None:
            return None
        branch = bound[0]
        tree = branch.tree
        try:
            _, low, _ = tree.spot(branch, bound[1])
        except KeyError:
            return None
        return tree.source.path, tree.source.text.count('\n', 0, low) + 1

    def write(self, value):
        bound = self.binding()
        note(self, self.read())
        if bound is not None:
            bound[0][bound[1]] = value
            if isinstance(self.root().holder, type):
                return True             # the tree puts it on the live class (app_save._tree_edit)
        try:
            if not self.item:
                setattr(self.holder, self.key, value)
            elif isinstance(self.holder, tuple):
                if self.parent is None:
                    return bound is not None
                changed = list(self.holder)
                changed[self.key] = value
                return self.parent.write(tuple(changed))
            else:
                self.holder[self.key] = value
        except (AttributeError, TypeError, LookupError):
            return bound is not None
        return True


def current(file):
    """The tree of `file`, read from the text as it is now: a frame does not wait for the reading thread here."""
    loaded(file)
    file.tree
    grown = file.grown
    if grown.version != file.head:
        grown.read()
    return grown


def module_of(names):
    module = sys.modules.get(names.get('__name__'))
    return module if module is not None and vars(module) is names else None


def field(holder, name):
    """The origin of the plain attribute `holder.name`, or None for a descriptor and a missing name."""
    if isinstance(holder, type):
        for base in holder.__mro__:
            if name in vars(base):
                holder = base
                break
        else:
            return None
    elif isinstance(holder, ModuleType):
        if name not in vars(holder):
            return None
    elif name not in getattr(holder, '__dict__', ()):
        for base in type(holder).__mro__:
            if name in vars(base):
                holder = base           # a class default belongs to the class that defines it
                break
        else:
            return None
    return None if static(holder, name) is MISSING else Field(holder, name)


def trace(node, scene, depth=0):
    """The origin of the expression `node` in `scene`."""
    unit = scene.unit
    if depth > DEPTH or unit is None:
        return Opaque(value_of(node, scene), why='too deep')
    if literal(node):
        return Literal(unit, unit.span(node), ast.literal_eval(node), unit.text(node))
    if isinstance(node, ast.Name):
        return name(node, scene, depth)
    if isinstance(node, ast.Attribute):
        holder = value_of(node.value, scene)
        found = None if holder is MISSING else field(holder, node.attr)
        if found is not None:
            found.label = unit.text(node)
            return found
        return Opaque(value_of(node, scene), unit.text(node), 'not a plain attribute')
    if isinstance(node, ast.Subscript):
        holder, key = value_of(node.value, scene), value_of(node.slice, scene)
        if holder is not MISSING and key is not MISSING and type(holder) in (dict, list, tuple):
            try:
                holder[key]
            except (LookupError, TypeError):
                return Opaque(MISSING, unit.text(node), 'no such item')
            above = trace(node.value, scene, depth + 1)
            return Field(holder, key, True, above if isinstance(above, Field) else None, unit.text(node))
        return Opaque(value_of(node, scene), unit.text(node), 'not an item of a dict or list')
    if isinstance(node, ast.Call) and not node.args and not node.keywords:
        # A helper that only hands a value on (`def shared(): return Look.gap`) is that value.
        target, _ = body_of(value_of(node.func, scene))
        returned = returns(target)
        if returned is not None:
            found = trace(returned[0], returned[1], depth + 1)
            if not isinstance(found, (Opaque, Derived)):
                return found
    return Derived(node, scene)


def returns(target):
    """(expression, scene) of what the plain function `target` returns when it is one `return` of a
    reference; None otherwise."""
    code = getattr(target, '__code__', None) if isinstance(target, FunctionType) else None
    found = unit(code) if code is not None and not code.co_filename.startswith(PACKAGE) else None
    node = found.definition() if found is not None else None
    if node is None:
        return None
    body = [item for item in node.body if not (isinstance(item, ast.Expr) and isinstance(item.value, ast.Constant))]
    if len(body) != 1 or not isinstance(body[0], ast.Return) or not isinstance(body[0].value, (ast.Attribute, ast.Subscript, ast.Name)):
        return None
    return body[0].value, Scene(code, -1, None, target.__globals__)


def name(node, scene, depth):
    """The origin of a name: a parameter is what the caller passed, a local what assigns it, a
    module's name the module's."""
    ident, code = node.id, scene.code
    if ident in code.co_varnames and scene.locals is not None:
        assigned, rebound = scene.unit.stores(ident)
        value = scene.locals.get(ident, MISSING)
        if not assigned and not rebound and ident in code.co_varnames[:code.co_argcount + code.co_kwonlyargcount]:
            passed = scene.passed()
            if passed is not None:
                written = passed.get(ident)
                if written is not None:
                    return trace(written, scene.back, depth + 1)
                if '**' in passed:
                    mapping = value_of(passed['**'], scene.back)
                    if isinstance(mapping, dict) and ident in mapping:
                        return Field(mapping, ident, True, None, f'{scene.back.unit.text(passed["**"])}[{ident!r}]')
                return default(ident, scene, value)
            return Opaque(value, ident, 'passed by a caller that is not on the stack')
        if not rebound:
            # The assignment that stands at the call: the last one written before it.
            at = scene.call()
            line = at.lineno if at is not None else 1 << 30
            before = [item for item in assigned if item.lineno < line] or assigned
            for item in reversed(before):
                found = trace(item.value, scene, depth + 1)
                if value is MISSING or same(found.read(), value):
                    return found
        return Opaque(value, ident, 'bound by a loop, an unpacking or more than one assignment')
    if ident in scene.globals:
        module = module_of(scene.globals)
        if module is not None:
            return Field(module, ident)
        return Field(scene.globals, ident, True, None, ident)
    return Opaque(getattr(builtins, ident, MISSING), ident, 'a builtin')


def default(ident, scene, value):
    """The origin of a parameter the caller did not pass: its default as written in the `def`."""
    node = scene.unit.definition()
    if node is not None:
        arguments = node.args
        named = arguments.posonlyargs + arguments.args
        pairs = list(zip(named[len(named) - len(arguments.defaults):], arguments.defaults))
        pairs += [(key, item) for key, item in zip(arguments.kwonlyargs, arguments.kw_defaults) if item is not None]
        for key, item in pairs:
            if key.arg == ident and literal(item) and same(ast.literal_eval(item), value):
                return Opaque(value, ident, 'the default of the parameter')
    return Opaque(value, ident, 'not passed')


# --- computed arguments: the layout tape ----------------------------------------
def eligible(tree):
    """The numbers written in `tree` that are inputs: operands of + - * /, arguments of a call and
    what an assignment, a return or a conditional hands on. Never an index or an exponent.
    Each as (node, role): what the number is to the expression it stands in (`*`, `+`, `value`),
    which names it whatever its value becomes."""
    found = []

    def visit(node, role):
        if isinstance(node, SCOPES + (ast.JoinedStr,)):
            return
        if isinstance(node, ast.Constant):
            if role and numeric(node.value):
                found.append((node, role))
            return
        if isinstance(node, ast.BinOp):
            role = ROLES.get(type(node.op))
            visit(node.left, role)
            visit(node.right, role)
        elif isinstance(node, ast.UnaryOp):
            visit(node.operand, role if isinstance(node.op, (ast.USub, ast.UAdd)) else None)
        elif isinstance(node, ast.IfExp):
            visit(node.test, None)
            visit(node.body, role)
            visit(node.orelse, role)
        elif isinstance(node, (ast.Return, ast.Assign, ast.AnnAssign)):
            if node.value is not None:
                plain = not isinstance(node, ast.Assign) or all(isinstance(target, ast.Name) for target in node.targets)
                visit(node.value, 'value' if plain else None)
        elif isinstance(node, ast.Call):
            visit(node.func, None)
            for at, item in enumerate(node.args):
                visit(item, None if isinstance(item, ast.Starred) else f'argument {at + 1}')
            for keyword in node.keywords:
                visit(keyword.value, keyword.arg)
        else:
            for child in ast.iter_child_nodes(node):
                visit(child, None)

    visit(tree, 'value')
    return found


class Replay:
    """One more evaluation of an argument's expression, on a layout tape: every number it reads is a
    seed (`inputs`), and the tape answers what the result is for other values of them (`at`).
    `level`: 2 seeds the literals of helpers too, 1 traces helpers, 0 runs them as they are."""

    def __init__(self, node, scene, level):
        from meltygui.core.styling.layout_trace import _Compiler, _Submission
        self.level = level
        self.run = _Submission({})
        self.run.constant = self.constant
        self.origins = {}           # seed key -> Origin
        self.parts = []             # what the rewritten expression asks for by index
        self.texts = {}             # helper -> the text its instrumented copy was compiled from
        self.roles = {}             # (helper, start) -> what the number written there is to its expression
        self.copies = {}
        self.compiler = _Compiler(None, {}, None, False, False, folder=Path(scene.code.co_filename).parent,
                                  lines=self.segment, constants=self.constants if level > 1 else None)
        self.run.external = self.compiler.external
        code = self.compile(node, scene)
        tape = self.run.tape._tape
        tape.start()
        try:
            self.result = eval(code, self.names(scene), scene.locals if scene.locals is not None else {})
        finally:
            tape.stop()
        from meltygui_imgui.layout import _Scalar
        self.scalar = self.result if isinstance(self.result, _Scalar) else None
        self.value = self.result.value if self.scalar is not None else self.result
        for key in self.run.seeds:
            if key not in self.origins:
                self.origins[key] = self.found(key)

    # (the rewritten expression calls these)
    def names(self, scene):
        return {**scene.globals, '__inspect': self}

    def compile(self, node, scene, depth=0):
        """`node` of `scene` with each read a question to this replay, compiled for that frame's names."""
        written = copy.deepcopy(node)
        inputs = {id(item): role for item, role in eligible(written)} if self.level > 1 else {}
        tree = ast.Expression(Rewrite(self, scene, depth, inputs).visit(written))
        return compile(ast.fix_missing_locations(tree), '<inspection>', 'eval', dont_inherit=True)

    def ask(self, at):
        kind, *rest = self.parts[at]
        return getattr(self, kind)(*rest)

    def seed(self, key, origin, value):
        if not numeric(value):
            return value
        self.origins.setdefault(key, origin)
        return self.run.seed(key, origin.label or 'value', value)

    def literal(self, key, origin):
        return self.seed(key, origin, origin.value)

    def member(self, origin):
        value = origin.read()
        token = id(origin.holder)
        self.run.owners[token] = origin.holder
        return self.seed(('field', token, origin.key, origin.item), origin, value)

    def local(self, scene, ident):
        value = scene.locals[ident]
        return self.seed(('local', id(scene.code), ident), Opaque(value, ident, 'a local that is not followed'), value)

    def part(self, code, scene):
        return eval(code, self.names(scene), scene.locals if scene.locals is not None else {})

    def checked(self, code, scene, value, ident, home):
        """A followed name: its expression where that gives what the name holds, else the name as a seed."""
        found = self.part(code, scene)
        if value is MISSING or same(getattr(found, 'value', found) if hasattr(found, 'node') else found, value):
            return found
        return self.local(home, ident)

    def helper(self, target):
        """The tracer's instrumented copy of the helper `target`, or `target` itself where it has none."""
        key = id(target)
        if key not in self.copies:
            traced = target
            function = target.__func__ if isinstance(target, MethodType) else target
            if self.level and self.compiler.local(function):
                try:
                    traced = self.run.bind(self.compiler.compile(target), {})
                except Exception:
                    if self.level > 1:
                        raise           # (once more without the literals: `Derived.replayed`)
                    traced = target     # not a body the tracer reads: its own reads stay unseen
            self.copies[key] = traced
        return self.copies[key]

    def maximum(self, a, b):
        return self.run.tape.maximum(a, b)

    def minimum(self, a, b):
        return self.run.tape.minimum(a, b)

    # (the tracer calls these for a helper)
    def segment(self, function):
        found = unit(function.__code__)
        if found is None or not found.fresh:
            raise OSError(f'No source for {function.__qualname__}')
        lines = found.lines[found.first - 1:found.last]
        self.texts[function] = ''.join(lines).encode()
        return lines

    def constants(self, function, text, taken):
        """[(start, end)] of the numbers written in the helper `function` that are inputs, as bytes of `text`."""
        source = text.decode()
        pad = source[:1] in ' \t'
        try:
            tree = ast.parse('if 1:\n' * pad + source)
        except SyntaxError:
            return []
        starts, at = [], 0
        for line in text.splitlines(keepends=True):
            starts.append(at)
            at += len(line)
        node = tree.body[0].body[0] if pad else tree.body[0]
        found = []
        for item in getattr(node, 'body', ()):
            for number, role in eligible(item):
                span = (starts[number.lineno - 1 - pad] + number.col_offset, starts[number.end_lineno - 1 - pad] + number.end_col_offset)
                if span not in taken:
                    found.append(span)
                    self.roles[function, span[0]] = role
        return found

    def constant(self, function, value, start, end):
        key = ('constant', id(function.__code__), start)
        if key not in self.origins and numeric(value):
            found, text = unit(function.__code__), self.texts[function]
            line = found.first + text.count(b'\n', 0, start)
            column = start - (text.rfind(b'\n', 0, start) + 1)
            low = found.offset(line, column)
            self.origins[key] = Literal(found, Span(found.file, found.version, low, low + len(text[start:end].decode())), value,
                                        f'{function.__name__} {self.roles.get((function, start), "value")}')
        return self.seed(key, self.origins.get(key), value) if numeric(value) else value

    def found(self, key):
        """The origin of a seed the tracer made inside a helper."""
        label, seed = self.run.seeds[key]
        if key[0] == 'field':
            holder = self.run.owners.get(key[1])
            if isinstance(holder, dict):
                module = module_of(holder)
                return Field(module, key[2]) if module is not None else Field(holder, key[2], True, None, label)
            if holder is not None:
                return Field(holder, key[2], key[3], None, label)
        if key[0] == 'local' and isinstance(key[1], FunctionType):
            function = key[1]
            code = function.__code__
            scene = Scene(code, -1, None, function.__globals__)
            assigned, rebound = scene.unit.stores(key[2]) if scene.unit is not None else ((), True)
            if len(assigned) == 1 and not rebound and literal(assigned[0].value):
                found = trace(assigned[0].value, scene)
                found.label = f'{function.__name__} {key[2]}'
                return found
        return Opaque(seed.value, label, 'read inside a helper')

    # (what the tape answers)
    def at(self, **values):
        """The result with the inputs named in `values` at those values, or None where the tape lost it."""
        return self.run.tape.at(**values)._value(self.scalar, strict=True)


class Rewrite(ast.NodeTransformer):
    """The expression with each read replaced by a question to the `Replay`: `__inspect.ask(n)`.
    `inputs`: {id: role} of the numbers written in it that are seeds."""

    def __init__(self, replay, scene, depth, inputs):
        self.replay, self.scene, self.depth, self.inputs = replay, scene, depth, inputs

    def ask(self, node, *part):
        self.replay.parts.append(part)
        asked = ast.Call(ast.Attribute(ast.Name('__inspect', ast.Load()), 'ask', ast.Load()),
                         [ast.Constant(len(self.replay.parts) - 1)], [])
        return ast.copy_location(asked, node)

    def generic_visit(self, node):
        if isinstance(node, SCOPES):
            return node                 # the names inside are its own
        return super().generic_visit(node)

    def visit_Constant(self, node):
        unit = self.scene.unit
        if id(node) in self.inputs and unit is not None:
            origin = Literal(unit, unit.span(node), node.value, self.inputs[id(node)])
            return self.ask(node, 'literal', ('constant', id(self.scene.code), node.lineno, node.col_offset), origin)
        return node

    def visit_Name(self, node):
        scene, ident = self.scene, node.id
        if not isinstance(node.ctx, ast.Load):
            return node
        if scene.locals is not None and ident in scene.code.co_varnames:
            found = self.follow(node)
            if found is not None:
                return found
            return self.ask(node, 'local', scene, ident) if numeric(scene.locals.get(ident)) else node
        if ident in scene.globals and numeric(scene.globals[ident]):
            origin = name(node, scene, self.depth)
            if isinstance(origin, Field):
                return self.ask(node, 'member', origin)
        return node

    def follow(self, node):
        """A local or a parameter replaced by the expression that gives it its value, where `trace` finds one."""
        scene, ident, code = self.scene, node.id, self.scene.code
        if self.depth > DEPTH or scene.unit is None:
            return None
        assigned, rebound = scene.unit.stores(ident)
        value = scene.locals.get(ident, MISSING)
        if rebound:
            return None
        if not assigned and ident in code.co_varnames[:code.co_argcount + code.co_kwonlyargcount]:
            passed = scene.passed()
            written = passed.get(ident) if passed is not None else None
            if written is None:
                return None
            return self.elsewhere(node, written, scene.back, value)
        at = scene.call()
        line = at.lineno if at is not None else 1 << 30
        before = [item for item in assigned if item.lineno < line] or assigned
        return self.elsewhere(node, before[-1].value, scene, value) if before else None

    def elsewhere(self, node, written, scene, value):
        """`written` in `scene` as a part of its own: it is evaluated there, with that frame's names.
        Only where it gives the value the name holds."""
        replay = self.replay
        mark = len(replay.parts)
        try:
            code = replay.compile(written, scene, self.depth + 1)
        except (SyntaxError, ValueError, TypeError):
            del replay.parts[mark:]
            return None
        return self.ask(node, 'checked', code, scene, value, node.id, self.scene)

    def member(self, node):
        origin = trace(node, self.scene, self.depth)
        if isinstance(origin, Field):
            return self.ask(node, 'member', origin)
        if isinstance(origin, Literal):
            return node
        return None

    def visit_Attribute(self, node):
        found = self.member(node) if isinstance(node.ctx, ast.Load) else node
        return found if found is not None else self.generic_visit(node)

    def visit_Subscript(self, node):
        found = self.member(node) if isinstance(node.ctx, ast.Load) else node
        return found if found is not None else self.generic_visit(node)

    def visit_Call(self, node):
        target = value_of(node.func, self.scene)
        plain = len(node.args) == 2 and not node.keywords and not any(isinstance(item, ast.Starred) for item in node.args)
        function = target.__func__ if isinstance(target, MethodType) else target
        node.args = [self.visit(item) for item in node.args]
        for keyword in node.keywords:
            keyword.value = self.visit(keyword.value)
        if target in (max, min) and plain:
            node.func = ast.copy_location(ast.Attribute(ast.Name('__inspect', ast.Load()), 'maximum' if target is max else 'minimum', ast.Load()), node.func)
        elif isinstance(function, FunctionType) and not hasattr(function, '__gui__') and not function.__code__.co_filename.startswith(PACKAGE):
            node.func = self.ask(node.func, 'helper', target)
        return node


class Derived(Origin):
    """A computed argument. `inputs()` are the values it is computed from; a write of the result
    solves for one of them (`lead`) on the tape and writes that."""
    __slots__ = ('node', 'scene', 'label', 'actual', 'replay', 'leaves', 'seeds')

    def __init__(self, node, scene):
        self.node, self.scene = node, scene
        self.label = scene.unit.text(node) if scene.unit is not None else ''
        self.actual = MISSING       # what the view was called with, when known: a replay must give it
        self.replay = self.leaves = MISSING
        self.seeds = {}             # the label of an input -> its name on the tape

    def replayed(self):
        """The replay that gives the value the argument has, at the deepest level that does; None when none does."""
        if self.replay is MISSING:
            self.replay = None
            for level in (2, 1, 0):
                try:
                    found = Replay(self.node, self.scene, level)
                except Exception:
                    continue
                if self.actual is MISSING or same(found.value, self.actual):
                    self.replay = found
                    break
        return self.replay

    def read(self):
        if self.actual is not MISSING:
            return self.actual
        replay = self.replayed()
        return replay.value if replay is not None else MISSING

    def inputs(self):
        if self.leaves is MISSING:
            replay = self.replayed()
            found = {}
            # Nothing numeric to put on a tape: the references written in the expression.
            numbers = replay is not None and replay.scalar is not None
            pairs = ([(replay.origins[key], seed) for key, (seed, _) in replay.run.seeds.items()] if numbers
                     else [(origin, None) for origin in references(self.node, self.scene)])
            for origin, seed in pairs:
                label, twin = origin.label or seed, 2
                while label in found:
                    label, twin = f'{origin.label or seed}#{twin}', twin + 1
                found[label] = origin
                if seed is not None:
                    self.seeds[label] = seed
            self.leaves = found
        return self.leaves

    def rate(self, label):
        """The change of the result for one unit of the input `label`, read at a small step; None when the tape lost it."""
        replay = self.replayed()
        self.inputs()
        label = self.seeds.get(label)
        if replay is None or replay.scalar is None or label is None:
            return None
        base = replay.run.inputs[label]
        step = STEP * max(1.0, abs(base))
        moved = replay.at(**{label: base + step})
        return None if moved is None else (moved - replay.value) / step

    def lead(self):
        """The input a written result goes to: the first field that moves it, else the first literal that does."""
        found = self.inputs()
        for kinds in (Field, Literal):
            for label, origin in found.items():
                if isinstance(origin, kinds) and origin.writable() and self.rate(label):
                    return label
        return None

    def writable(self):
        return self.lead() is not None

    def solve(self, label, target):
        """The value of the input `label` at which the result is `target`: steps along the tape's
        own replay, so a product or a clamp is followed as it bends. None when it does not get there."""
        replay = self.replayed()
        label = self.seeds[label]
        base = at = replay.run.inputs[label]
        value = replay.value
        close = 1e-9 * max(1.0, abs(target))

        def result(x):
            return replay.value if x == base else replay.at(**{label: x})

        for _ in range(8):
            if abs(value - target) <= close:
                break
            step = STEP * max(1.0, abs(at))
            ahead = result(at + step)
            if ahead is None or ahead == value:
                return None
            at += (target - value) * step / (ahead - value)
            value = result(at)
            if value is None:
                return None
        if abs(value - target) > 1e-6 * max(1.0, abs(target)):
            return None
        # The shortest number that gives the result: what is written is read by a person.
        for digits in range(1, 16):
            short = float(f'{at:.{digits}g}')
            found = result(short)
            if found is not None and abs(found - target) <= close:
                return short
        return at

    def write(self, value):
        if not numeric(value):
            return False
        label = self.lead()
        if label is None:
            return False
        solved = self.solve(label, float(value))
        if solved is None:
            return False
        origin = self.inputs()[label]
        if isinstance(origin.read(), int) and float(solved).is_integer():
            solved = int(solved)
        if origin.write(solved):
            self.actual = value
            return True
        return False


def references(node, scene):
    """The origins of the plain references and literals written in `node`: names, `a.b`, `a[key]`."""
    found = []

    def visit(item):
        if isinstance(item, SCOPES):
            return
        if isinstance(item, (ast.Name, ast.Attribute, ast.Subscript)) or (literal(item) and not isinstance(item, ast.Constant)):
            origin = trace(item, scene, 1)
            if isinstance(origin, (Field, Literal)) and not callable(origin.read()) and not isinstance(origin.read(), ModuleType):
                found.append(origin)
                return
            if not isinstance(item, ast.Name):
                for child in ast.iter_child_nodes(item):
                    visit(child)
            return
        if isinstance(item, ast.JoinedStr):
            for child in item.values:
                if isinstance(child, ast.FormattedValue):
                    visit(child.value)
            return
        if isinstance(item, ast.Constant):
            if item.value is not None and scene.unit is not None:
                found.append(trace(item, scene, 1))
            return
        for child in ast.iter_child_nodes(item):
            visit(child)

    visit(node)
    return found


# --- calls -------------------------------------------------------------------
class Call:
    """One call as written: `title` is what it calls, `origins` {parameter: Origin} in the order
    written, `library` whether it is written in the library's own code."""
    __slots__ = ('scene', 'body', 'node', 'title', 'passed', 'traced', 'library')

    def __init__(self, scene, body, passed):
        self.scene, self.body, self.passed = scene, body, passed
        self.node = scene.call()
        self.title = scene.unit.text(self.node.func)
        self.library = scene.code.co_filename.startswith(LIBRARY)
        self.traced = None

    @property
    def names(self):
        """The parameters the call passes, as written: known without following any of them."""
        return [parameter for parameter in self.passed if parameter not in HIDDEN and parameter != '**']

    @property
    def origins(self):
        if self.traced is None:
            self.traced = {}
            got = self.body.locals or {}
            for parameter in self.names:
                origin = trace(self.passed[parameter], self.scene)
                if isinstance(origin, Derived) and parameter in got:
                    origin.actual = got[parameter]
                self.traced[parameter] = origin
        return self.traced

    def site(self):
        return self.scene.code.co_filename, self.node.lineno + self.scene.unit.shift


def calls(scene):
    """The calls that led to `scene`, innermost first: the call of the view, the call of the helper
    that call is written in, the call of the view around it, out to the root."""
    found = []
    while scene is not None and scene.back is not None:
        passed = scene.passed()
        if passed is not None:
            found.append(Call(scene.back, scene, passed))
        scene = scene.back
    return found
