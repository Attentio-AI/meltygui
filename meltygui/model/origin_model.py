"""Record the instructions a selected drawing runs. Each value keeps where it came from.

Recording starts with the code objects passed to `arm` and can follow helpers
as they run. `stop` releases the recording. Put origin rules in `_OPS`.
For ordinary stack effects see tools/inspection/instructions.py. An
unrecognized operation discards the uncertain stack.
"""
import math
import operator
import sys
from _collections import _tuplegetter
from collections import deque
from copy import copy
from dis import Bytecode, opmap, stack_effect
from functools import lru_cache
from inspect import CO_GENERATOR, getattr_static
from itertools import starmap
from operator import itemgetter
from threading import get_ident
from types import (
    BuiltinFunctionType,
    CodeType,
    FunctionType,
    MemberDescriptorType,
    MethodType,
    ModuleType,
)
from typing import NamedTuple

from meltygui.core.rendering._gui_native import Identities, NativeState
from meltygui.core.runtime import dispatch
from meltygui.core.styling.effect import Effect
from meltygui.core.styling.relative_style import style
from meltygui.model import inspect_literal_model as literals
from meltygui.model.live_dict_model import LiveDict
from meltygui.model.source_binding_model import (
    _SCALARS,
    _VALUES,
    Identity,
    _Attribute,
    _Located,
)

from meltygui.model.instruction_model import (
    EFFECTS, LOADS, PACK, SHUFFLE, STORES, UNPACK, WRITES, local_access, shuffle, unpack,
)
MISSING = object()
_NUMBER = (int, float)
_BINARY = {'+': operator.add, '-': operator.sub, '*': operator.mul, '/': operator.truediv, '**': operator.pow}
# Pure C functions the calculation can follow: name -> slope at a value.
MATH = {
    math.cos: lambda v: -math.sin(v), math.sin: math.cos, math.sqrt: lambda v: .5 / math.sqrt(v),
    math.exp: math.exp, math.log: lambda v: 1 / v, abs: lambda v: 1. if v >= 0 else -1.,
}


class Origin:
    """`value` is what this run computed. `name` is the first local that held it."""
    __slots__ = ('links', 'name', 'row', 'value')

    def __init__(self, value):
        self.value, self.name, self.row = value, None, ()
        self.links = ()  # Non-arithmetic dependencies, including guards and lookup keys.


class Site(Origin):
    """A scalar literal at an instruction. `indices` select one element of a folded tuple."""
    __slots__ = ('code', 'end', 'indices', 'offset', 'start', 'trace')

    def __init__(self, code, positions, value, indices=(), trace=None, offset=None):
        Origin.__init__(self, value)
        self.trace, self.offset = trace, offset
        self.code, self.indices = code, indices
        self.start = positions.lineno, positions.col_offset
        self.end = positions.end_lineno, positions.end_col_offset


class Calc(Origin):
    """Arithmetic over origins. `labels` are the locals its operands were read from."""
    __slots__ = ('labels', 'operands', 'symbol')

    def __init__(self, symbol, operands, labels, value):
        Origin.__init__(self, value)
        self.symbol, self.operands, self.labels = symbol, operands, labels


class _Opaque(Origin):
    """Inputs to an operation we cannot follow. Only a consumer of its result needs them."""
    __slots__ = ('possible',)

    def __init__(self, *possible):
        super().__init__(MISSING)
        self.possible = possible


class _Lost(_Opaque):
    """A later read cannot recover a position from the value it returned."""
    __slots__ = ()


class _State:
    """Aliases, including shallow copies made by guards, share this evidence."""
    __slots__ = ('lost',)

    def __init__(self):
        self.lost = False


class _StyleCall(_Opaque):
    """Keep the exact keyword origins until the style asks to inspect its block."""
    __slots__ = ('code', 'keywords', 'offset', 'positions')

    def __init__(self, code, inst, callee, args, kw):
        super().__init__(callee, *args, *kw.values())
        self.code, self.offset, self.positions, self.keywords = literals.original(code), inst.offset, inst.positions, kw


class _Partial(Origin):
    """Keep the known inputs of an operation that also depends on a native measurement."""
    __slots__ = ('operands',)

    def __init__(self, operands):
        super().__init__(MISSING)
        parts, links = [], []
        for arg in operands:
            if arg is not None:
                target = parts if type(arg.value) in _SCALARS or type(arg) is _Partial else links
                target.append(arg)
        self.operands, self.links = tuple(parts), tuple(links)


class Pack(Origin):
    """A tuple of origins. Only one built at run time is a fresh object to follow by identity."""
    __slots__ = ('fresh', 'parts')

    def __init__(self, parts, fresh):
        known = all(part is not None and part.value is not MISSING for part in parts)
        Origin.__init__(self, tuple(part.value for part in parts) if known else MISSING)
        self.parts, self.fresh = parts, fresh


class Vector(Pack):
    """A componentwise argument. Its owner decides which components participate."""
    def __init__(self, value, parts):
        super().__init__(parts, False)
        self.prototype = value

    def combine(self, symbol, a, b, labels, recording):
        other = b if self is a else a
        if other is None:
            return _Partial((a, b))
        count = self.prototype._channels_with(other.prototype if isinstance(other, Vector) else other.value)

        def components(term):
            if isinstance(term, Pack):
                return term.parts
            if isinstance(term, Live) and type(term.value) is tuple:
                return tuple(recording.entry(term, i) for i in range(count))
            return (term,) * count

        left, right = components(a), components(b)
        parts = [_binary(symbol, x, y, labels) for x, y in zip(left[:count], right[:count])]
        return Vector(self.prototype, (*parts, *self.parts[count:]))


class Segment(NamedTuple):
    """A completed call. The next consumer supplies the origins of its arguments."""
    inputs: tuple
    result: Origin
    calls: tuple = ()


class Map(Origin):
    """A dictionary display with constant keys. Subscript stores keep it current."""
    __slots__ = ('parts', 'state')

    def __init__(self, parts):
        Origin.__init__(self, MISSING)
        self.parts, self.state = parts, _State()


def _namedtuple(cls):
    return type(cls) is type and cls.__bases__ == (tuple,) and type(vars(cls).get('_fields')) is tuple


class _Tail(Pack):
    """Known trailing items of (*unknown, item). Resolve indices on the real tuple."""
    __slots__ = ()


class _Record(Map):
    """The arguments of a namedtuple constructor, before a reader projects a field."""
    __slots__ = ('cls',)

    def __init__(self, cls, args, kwargs):
        super().__init__(dict(zip(cls._fields, args)) | kwargs)
        self.cls = cls

    def field(self, name):
        part = self.parts.get(name)
        getter = vars(self.cls).get(name)
        if part is None or type(getter) is not _tuplegetter or type(self.value) is not self.cls:
            return None
        value = getter.__get__(self.value)
        if type(part) is _Tail and type(value) is tuple and len(value) >= len(part.parts):
            part = Pack((None,) * (len(value) - len(part.parts)) + part.parts, False)
        if type(part) is Pack and type(value) is tuple and len(value) == len(part.parts):
            result = Pack([p if p is not None and p.value is v else None for p, v in zip(part.parts, value)], False)
            result.value = value
            return result
        return part if part.value is value or type(part) is Calc and _same(part.value, value) else None


class Live(Origin):
    """A value this recording did not compute: a constant, dictionary entry or class field."""
    __slots__ = ('access', 'bound', 'indices', 'keys', 'namespace', 'original', 'owner', 'root', 'route')

    def __init__(self, value):
        Origin.__init__(self, value)
        self.root, self.keys, self.owner, self.indices, self.bound = None, (), None, (), None
        self.access = None
        self.original = None  # The whole class field, even after indexing a tuple.
        self.namespace = None
        self.route = ()

    def reached(self, base, key):
        # A tuple or callable can itself own the next lookup.
        self.route = (*base.route, (base.value, key, self.value))

    @property
    def parents(self):
        # The writable slot owns the whole tuple, including any component being edited.
        return self.route[:-(1 + len(self.indices))]


class Arg(Live):
    """A parameter as it arrived. Its scope finds the caller's argument or the written default."""
    __slots__ = ('key', 'omitted', 'trace')

    def __init__(self, trace, key, value):
        Live.__init__(self, value)
        self.trace, self.key, self.name = trace, key, key
        self.omitted = False


class _Guard(NamedTuple):
    start: int
    end: int
    depth: int
    condition: Origin | None


class Trace:
    """One running frame: its shadow operand stack and the origin of each local."""
    __slots__ = ('call', 'caller', 'code', 'conditions', 'direct', 'done', 'entry', 'frame', 'fresh', 'function', 'globals',
                 'guards', 'handlers', 'kw', 'labels', 'lines', 'loop', 'names', 'pending', 'reads', 'recording', 'result',
                 'stack', 'table', 'values', 'version', 'producer', 'sort')

    def __init__(self, recording, frame, code):
        self.recording, self.frame, self.code = recording, frame, code
        self.values, self.fresh = None, {}
        self.function = None
        self.version = literals.layout(code)
        self.table, self.handlers = _table(self.version.base if self.version else code)
        self.globals = frame.f_globals
        self.loop = self.producer = self.sort = None
        self.lines = {}
        self.stack, self.names, self.labels = [], {}, {}
        self.conditions, self.guards = {}, []
        self.reads = {} if code is recording.view and recording.site is None else None
        self.entry = {}
        self.call, self.kw, self.pending = None, (), []
        self.result, self.done, self.caller, self.direct = None, False, None, False

    def observed(self, offset):
        if (self.call and self.call[0] <= offset < self.table[self.call[0]][2]
                and self.pending and self.pending[-1][0] == 'unseen'):
            self.pending.pop()

    def release(self):
        # A completed segment retains the calculation and source sites only.
        self.frame = self.caller = self.call = self.loop = self.reads = self.values = None
        self.producer = self.sort = None
        self.names.clear()
        self.stack.clear()
        self.pending.clear()
        self.fresh.clear()

    def note_read(self, item, key):
        """Keep each accessed slot even when a loop reuses its local name."""
        if isinstance(item, Live):
            if item.owner is not None:
                key = id(item.owner), item.keys[-1]
            elif item.access is not None:
                key = item.access
        if key is not None and item is not None and type(item) is not Map:
            self.reads[key] = item

    def controls(self):
        for guard in self.guards:
            yield guard.condition
        for item in self.stack:
            if type(item) is _Iteration:
                yield item.source
        if self.loop:
            yield self.loop.iterator.source

    def guarded(self, origin):
        if self.guards and origin is not None:
            # A guarded use of a name must not change the origin seen by its other readers.
            origin = copy(origin)
            origin.links += tuple(guard.condition for guard in self.guards)
        return origin

    def origin(self, name):
        """Where the local `name` holds its value from, now."""
        return self.recording.load(self, name, reading=False)

    def local(self, name):
        # frame.f_locals copies every local on each read. One copy lasts until the next store.
        values = self.values
        if values is None:
            values = self.values = self.frame.f_locals
        return values.get(name, MISSING)

    def pop(self):
        # The stack has no bottom: what was never recorded is unknown.
        return self.stack.pop() if self.stack else None

    def take(self, count):
        stack = self.stack
        if count > len(stack):
            stack[:0] = [None] * (count - len(stack))
        found = stack[len(stack) - count:]
        del stack[len(stack) - count:]
        return found


def _disagrees(predicted, actual):
    """Only compare plain results. Equality on an arbitrary object can execute user code."""
    if predicted is actual or predicted is MISSING:
        return False
    if type(predicted) is tuple and type(actual) is tuple:
        return len(predicted) != len(actual) or any(_disagrees(a, b) for a, b in zip(predicted, actual))
    if type(predicted) in _SCALARS:
        return type(predicted) is not type(actual) or predicted != actual
    return False

def _same(a, b):
    if type(a) is not type(b):
        return type(a) in _NUMBER and type(b) in _NUMBER and a == b
    if type(a) is tuple:
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def _folded(t, inst, value, indices=()):
    parts = []
    for i, item in enumerate(value):
        if type(item) is tuple:
            parts.append(_folded(t, inst, item, (*indices, i)))
        elif type(item) in _SCALARS:
            parts.append(Site(t.code, inst.positions, item, (*indices, i), t, inst.offset))
        else:
            parts.append(Live(item))
    return Pack(parts, False)


def _load_const(self, t, inst):
    # Equal code in two files may share the instruction plan, never the actual constants.
    p = inst.positions
    slot = t.version.slots.get(inst.offset, inst.arg) if t.version else inst.arg
    value = t.code.co_consts[slot]
    if (type(value) in _SCALARS and p.lineno is not None and p.col_offset is not None
            and (p.lineno == p.end_lineno or type(value) is str)):
        t.stack.append(Site(t.code, p, value, (), t, inst.offset))
    elif type(value) is tuple and p.lineno is not None and p.col_offset is not None:
        t.stack.append(_folded(t, inst, value))
    else:
        if type(value) is CodeType and t.function is not None:
            self.factories[id(value)] = t.function
        t.stack.append(Live(value))


def _load_fast(self, t, inst):
    t.stack.append(self.load(t, inst.argval))


def _pair(self, t, inst):
    writes, reads = local_access(inst)
    for name in writes:
        self.store(t, name, t.pop(), inst)
    for name in reads:
        if writes:
            # The stored local and any unpacked dictionary row settle at the next event.
            t.pending.append(('load', name))
        else:
            t.stack.append(self.load(t, name))


def _load_clear(self, t, inst):
    t.stack.append(t.names.get(inst.argval))
    t.names[inst.argval] = None
    t.values = None


def _store_fast(self, t, inst):
    self.store(t, inst.argval, t.pop(), inst)


def _delete_fast(self, t, inst):
    t.names.pop(inst.argval, None)
    t.values = None


def _load_global(self, t, inst):
    if inst.arg & 1:
        t.stack.append(None)
    scope = t.globals
    value = scope.get(inst.argval, MISSING)
    if value is MISSING:
        builtins = t.frame.f_builtins
        value = builtins.get(inst.argval, MISSING)
    origin = None if value is MISSING else Live(value)
    if type(value) in _VALUES and inst.argval in t.frame.f_globals:
        owner = t.frame.f_globals
        origin.root, origin.keys, origin.owner = Live(owner), (inst.argval,), owner
        origin.name, origin.namespace = inst.argval, owner
    t.stack.append(origin)


def _attribute(obj, name):
    """Read plain namespaces only. Even inspecting a custom metaclass can run its __getattribute__."""
    kind = type(obj)
    if type(kind) is not type or (kind is not type and issubclass(kind, type)):
        return MISSING
    value = getattr_static(obj, name, MISSING)
    if type(value) is _tuplegetter and _namedtuple(kind):
        # A precomputed namedtuple can hold a value with its own source location.
        item = value.__get__(obj)
        return item if type(item) is _Located else MISSING
    if type(value) is MemberDescriptorType and getattr_static(kind, '__getattribute__') is object.__getattribute__:
        # A plain slot can hold a recorded table in a different drawing helper.
        try:
            held = value.__get__(obj)
        except (AttributeError, TypeError):
            return MISSING
        return held if type(held) in (*_VALUES, list, dict, LiveDict) or _namedtuple(type(held)) else MISSING
    if type(value) is type:
        return value if kind in (type, ModuleType) else MISSING
    if value is MISSING or type(value) in (*_VALUES, FunctionType, BuiltinFunctionType):
        return value
    if type(type(value)) is not type or getattr_static(type(value), '__get__', MISSING) is not MISSING:
        return MISSING
    return value


def _load_attr(self, t, inst):
    base = t.pop()
    if isinstance(base, Vector) and inst.argval in ('r', 'g', 'b', 'a'):
        t.stack.append(base.parts['rgba'.index(inst.argval)])
        return
    if (type(base) is _List or isinstance(base, Live) and type(base.value) is list) and inst.argval in (
            'append', 'extend', 'reverse', 'copy', 'pop', 'clear', 'sort', 'insert', 'remove'):
        if inst.arg & 1:
            t.stack.append(None)
        method = Live(getattr(list, inst.argval))
        method.bound = base
        t.stack.append(method)
        return
    if inst.argval in ('get', 'items', 'keys', 'values', 'copy') and (
            type(base) is Map or isinstance(base, Live) and type(base.value) in (dict, LiveDict)):
        method = Live(getattr(dict, inst.argval))
        method.root = base
        method.links = (base,)
        if inst.arg & 1:
            t.stack.append(None)
        t.stack.append(method)
        return
    if isinstance(base, Live) and type(base.value) is NativeState:
        value = base.value._peek(inst.argval, MISSING)
        origin = None
        if value is not MISSING:
            origin = Live(value)
            origin.root, origin.keys, origin.owner = base, (inst.argval,), base.value
            origin.name = f'draw_state.{inst.argval}'
            origin.links = (base,)
        if inst.arg & 1:
            t.stack.append(None)
        t.stack.append(origin if origin is not None else _Opaque(base))
        return
    found = _attribute(base.value, inst.argval) if isinstance(base, Live) and base.value is not MISSING else MISSING
    if found is MISSING and isinstance(base, Live) and type(type(base.value)) is type:
        descriptor = getattr_static(type(base.value), inst.argval, None)
        if (type(descriptor) is property and type(descriptor.fget) is FunctionType
                and type(base.value).__getattribute__ is object.__getattribute__):
            # Receive the real getter's return. Never call it during discovery.
            if inst.arg & 1:
                t.stack.append(None)
            _invoke(self, t, inst, Live(descriptor.fget), [base], {})
            return
    origin = None if found is MISSING else Live(found)
    if type(base) is _Record:
        origin = base.field(inst.argval)
    elif _namedtuple(type(found)):
        key = id(base.value), inst.argval
        kept = self.objects.get(key)
        if kept and kept[0] is base.value and kept[1].value is found:
            origin = kept[1]
        else:
            origin = self.live(found)
            if type(origin) is Live:
                origin.root, origin.keys = base, key
    elif type(found) is FunctionType:
        if not isinstance(base.value, (ModuleType, type)):
            origin.bound = base
    elif type(found) in (type, *_VALUES) and type(base.value) is type:
        origin.root, origin.keys, origin.owner = base, (inst.argval,), base.value
        origin.original, origin.namespace = found, t.frame.f_globals
        origin.reached(base, inst.argval)
    elif type(found) in _VALUES and type(base.value) is ModuleType:
        namespace = vars(base.value)
        origin.root, origin.keys, origin.owner = Live(namespace), (inst.argval,), namespace
        origin.name, origin.namespace = inst.argval, namespace
    elif type(found) in _VALUES:
        field = _Attribute(inst.argval)
        owner = field.owner(base.value)
        if owner is not None:
            origin.root, origin.keys, origin.owner = base if owner is base.value else Live(owner), (inst.argval,), owner
            origin.name, origin.original = inst.argval, found
            origin.route = (*base.route, (base.value, field, owner), (owner, inst.argval, found))
            if type(owner) is type:
                origin.namespace = t.frame.f_globals
    if origin is None:
        # Attribute access requires the receiver even when the descriptor is opaque.
        origin = _Opaque()
        origin.links = (base,)
    elif type(origin) is Live and isinstance(base, Live) and not isinstance(base.value, (ModuleType, type)):
        origin.links = (base,)
        origin.access = id(base.value), inst.argval
        if not origin.route:
            origin.reached(base, inst.argval)
    if inst.arg & 1:
        t.stack.append(None)
    t.stack.append(origin)


def _binary_op(self, t, inst):
    b, a = t.pop(), t.pop()
    symbol = inst.argrepr.rstrip('=')
    if isinstance(a, Vector) or isinstance(b, Vector):
        vector = a if isinstance(a, Vector) else b
        t.stack.append(vector.combine(symbol, a, b, t.labels, self))
    else:
        result = _binary(symbol, a, b, t.labels)
        if type(result) is _Partial:
            self.escape(a, b)
        t.stack.append(result)


def _binary(symbol, a, b, labels):
    if (a is None or b is None or symbol not in _BINARY
            or type(a.value) not in _NUMBER or type(b.value) not in _NUMBER):
        return _Partial((a, b))
    try:
        value = _BINARY[symbol](a.value, b.value)
    except (ArithmeticError, ValueError):
        return None
    if type(value) not in _NUMBER:
        return None
    return Calc(symbol, (a, b), (labels.get(id(a)), labels.get(id(b))), value)


def _negative(self, t, inst):
    a = t.pop()
    if a is None or type(a.value) not in _NUMBER:
        t.stack.append(_Opaque(a))
    else:
        t.stack.append(Calc('neg', (a,), (t.labels.get(id(a)),), -a.value))


def _pack(self, t, inst):
    parts = t.take(inst.arg)
    t.stack.append(_List(parts) if PACK[inst.opname] is list else Pack(parts, True))


def _slice(self, t, inst):
    bounds = t.take(2 if inst.opname == 'BINARY_SLICE' else inst.arg)
    valid = all(b is not None and (b.value is None or type(b.value) is int) for b in bounds)
    key = slice(*(b.value for b in bounds)) if valid else MISSING
    if inst.opname == 'BUILD_SLICE':
        t.stack.append(Live(key))
    else:
        t.stack.append(self.entry(t.pop(), key))


def _extend(self, t, inst):
    arg = t.pop()
    target = t.stack[-inst.arg] if len(t.stack) >= inst.arg else None
    if type(target) is _List and not _lost(target):
        if inst.opname == 'LIST_APPEND':
            target.parts.append(arg)
        else:
            rows = _rows(self, arg)
            if rows is None:
                self.escape(target, arg)
                t.stack[-inst.arg] = _Lost(target, arg)
            else:
                t.pending.append(('extend', target, rows, arg))


def _to_tuple(self, t, inst):
    items = t.pop()
    t.stack.append(Pack(tuple(items.parts), True) if type(items) is _List and not _lost(items) else _Opaque(items))


def _plain_key(key):
    """Recorder lookups must never invoke application hashing or equality."""
    kind = type(key)
    return (key is None or kind is int or kind is str or kind is bool or kind is bytes
            or kind is float or kind is complex or kind is tuple and all(map(_plain_key, key)))


def _constant_key(origin):
    if origin is not None and Identities.is_key(origin.value):
        return origin.value
    return MISSING


def _build_map(self, t, inst):
    parts = t.take(2 * inst.arg)
    keys = [_constant_key(key) for key in parts[::2]]
    whole = MISSING not in keys and len(set(keys)) == len(keys)
    t.stack.append(Map(dict(zip(keys, parts[1::2]))) if whole else None)


def _build_const_key_map(self, t, inst):
    keys = t.pop()
    values = t.take(inst.arg)
    names = keys.value if keys is not None and type(keys.value) is tuple else ()
    whole = len(names) == len(values) and all(map(Identities.is_key, names))
    t.stack.append(Map(dict(zip(names, values))) if whole else None)


def _map_add(self, t, inst):
    value, key = t.pop(), _constant_key(t.pop())
    if len(t.stack) >= inst.arg and type(target := t.stack[-inst.arg]) is Map:
        if key is MISSING:
            self.escape(target)
        else:
            target.parts[key] = value


def _starred(self, t, inst):
    last = t.pop()
    prefix = t.pop()
    if type(prefix) is _List and not _lost(prefix):
        t.stack.append(Pack((*prefix.parts, last), True))
    else:
        t.stack.append(_Tail((last,), False))


def _merge(self, t, inst):
    source = t.pop()
    dest = t.stack[-inst.arg]
    if type(dest) is Map and type(source) is Map and not _lost(source):
        dest.parts.update(source.parts)
    elif type(dest) is Map and isinstance(source, Live) and type(source.value) is dict:
        dest.parts.update((key, self.entry(source, key)) for key in source.value)
    else:
        self.escape(dest, source)
        t.stack[-inst.arg] = _Lost(dest, source)


def _call_ex(self, t, inst):
    kw = t.pop() if inst.arg & 1 else Map({})
    args, b, a = t.pop(), t.pop(), t.pop()
    callee = b if b is not None else a
    if not isinstance(args, Pack) and (cursor := _rows(self, args)) is not None:
        args = Pack(tuple(cursor), False)
    if (isinstance(args, Pack) and type(args) is not _Tail and type(kw) is Map
            and not _lost(args) and not _lost(kw)):
        _invoke(self, t, inst, callee, args.parts, kw.parts)
    else:
        self.escape(callee, args, kw)
        t.stack.append(_Opaque(callee, args, kw))


def _subscript(self, t, inst):
    index, base = t.pop(), t.pop()
    found = _indexed(self, base, index)
    t.stack.append(found if found is not None else _Opaque(base, index))


def _indexed(self, base, index, default=MISSING):
    if _lost(base):
        return _Lost(base)
    if index is not None and type(index.value) is slice:
        return self.entry(base, index.value)
    key = _constant_key(index)
    if key is MISSING:
        return None
    if default is not MISSING:
        # Repeating a lookup must never call a user key's comparison.
        owner = base.value
        if type(owner) is dict and (not _plain_key(key) or self.slots(owner) is None):
            return None
        if owner is MISSING:
            owner = base.parts
        if key not in owner:
            if default is None:
                return None
            found = copy(default)
            found.links = (default, index, base) if isinstance(base, Live) else (default, index)
            return found
    found = self.entry(base, key)
    if found is not None:
        if type(found) is not Live or found.owner is None:
            original, found = found, copy(found)
            found.links = (original,)
        found.links += (index, base) if isinstance(base, Live) else (index,)
    return found


def _subscript_slot(owner, key):
    _, keys = local_access(key)
    if len(keys) == 2:
        return keys
    if keys and key.opname not in STORES:
        _, owners = local_access(owner)
        if owners:
            return owners[-1], keys[0]


@lru_cache(maxsize=256)
def stores(code):
    """Observe a simple owner[key] store at the next instruction, after it succeeded."""
    if opmap['STORE_SUBSCR'] not in code.co_code[::2]:
        return {}
    steps = [i for _, i, _ in _table(code)[0].values()]
    return {after.offset: slot for owner, key, store, after in zip(steps, steps[1:], steps[2:], steps[3:])
            if store.opname == 'STORE_SUBSCR' and not after.is_jump_target and (slot := _subscript_slot(owner, key))}


def _store_subscript(self, t, inst):
    index, base, value = t.pop(), t.pop(), t.pop()
    key = _constant_key(index)
    if _lost(base):
        self.escape(value)
        return
    if type(base) is _List:
        if index is not None and type(index.value) is slice:
            key = index.value
        t.pending.append(('write', base, key, value))
        return
    if type(value) in (Calc, Pack) or self.site is not None:
        slot = stores(t.code).get(t.table[inst.offset][2])
        if slot and (type(base) is Map or isinstance(base, Live) and type(base.value) is dict):
            t.pending.append(('store', slot, value if type(value) in (Calc, Pack) else None))
        elif type(value) in (Calc, Pack) and key is not MISSING and isinstance(base, Live) and type(base.value) in (dict, list):
            t.pending.append(('item', base.value, key, value))
    if type(base) is Map:
        t.pending.append(('write', base, key, value))
    elif isinstance(base, Live) and type(base.value) in (list, dict):
        if key is MISSING or not _plain_key(key):
            self.forget(base.value)
        else:
            t.pending.append(('slot', base.value, key, value))


def _store_slice(self, t, inst):
    stop, start, base, value = t.pop(), t.pop(), t.pop(), t.pop()
    if type(base) is _List:
        if all(x is not None and (type(x.value) is int or x.value is None) for x in (start, stop)):
            t.pending.append(('write', base, slice(start.value, stop.value), value))
        else:
            t.pending.append(('write', base, MISSING, None))


def _delete_item(self, t, inst):
    index, base = t.pop(), t.pop()
    if type(base) in (Map, _List):
        key = index.value if index is not None and type(index.value) is slice else _constant_key(index)
        t.pending.append(('delete', base, key))


def _unpack(self, t, inst):
    base = t.pop()
    if isinstance(base, (_View, _Stream)) or isinstance(base, Live) and type(base.value) is dict:
        t.pending.append(('unpack', _rows(self, base), inst, base))
    else:
        for i in unpack(inst):
            part = self.entry(base, i)
            if type(i) is slice and type(part) is Pack:
                part = _List(part.parts)
            t.stack.append(part if part is not None else _Opaque(base))


def _shuffle(self, t, inst):
    shuffle(t.stack, inst)


def _kw_names(self, t, inst):
    t.kw = inst.argval


def _arguments(t, inst):
    if inst.opname == 'CALL_KW':
        names = t.pop()
        kw = names.value if names is not None and type(names.value) is tuple else ()
    else:
        kw, t.kw = t.kw, ()
    args = t.take(inst.arg)
    b, a = t.pop(), t.pop()
    if type(a) is _Nested and b is not None:
        return a, [b], {}
    callee = b if b is not None else a
    split = len(args) - len(kw)
    return callee, args[:split], dict(zip(kw, args[split:]))


def _call(self, t, inst):
    _invoke(self, t, inst, *_arguments(t, inst))


def _invoke(self, t, inst, callee, args, kw):
    t.call = inst.offset, callee, args, kw
    if (isinstance(callee, Live) and callee.value is list.append and isinstance(callee.bound, Live)
            and len(args) == 1 and type(args[0]) in (Calc, Pack)):
        t.pending.append(('item', callee.bound.value, -1, args[0]))
    function = callee.value if isinstance(callee, Live) else None
    if function is not None and function is _observer:
        t.stack.append(None)
        return
    if (type(callee) is _Nested and callee.code.co_flags & CO_GENERATOR
            or type(function) is FunctionType and function.__code__.co_flags & CO_GENERATOR):
        code = callee.code if type(callee) is _Nested else dispatch.code(function)
        self.helper(code)
        t.stack.append(_Producer(code, function, args, kw))
        return
    if isinstance(callee, Live) and (_lost(callee.bound) or _lost(callee.root)):
        self.escape(*args, *kw.values())
        t.stack.append(_Lost(callee))
        return
    if function is list.copy and callee.bound is not None:
        t.stack.append(_List(_rows(self, callee.bound)))
        return
    if isinstance(callee, Live) and type(callee.bound) is _List:
        if function is list.sort:
            source = _iterable(self, t, sorted, callee, [callee.bound], kw)
            t.pending.append(('sorted', callee.bound))
            t.stack.append(source)
        else:
            t.pending.append(('mutate', function, callee.bound, args))
            t.stack.append(_Opaque(*args))
        return
    source = _iterable(self, t, function, callee, args, kw)
    if source is not None:
        t.stack.append(source)
        return
    if function is dict.get and callee.root is not None and not kw and len(args) in (1, 2):
        found = _indexed(self, callee.root, args[0], args[1] if len(args) == 2 else Live(None))
        if found is not None:
            t.stack.append(found)
            if t.reads is not None:
                t.note_read(found, (t.code, inst.offset))
            return
    if function is style or type(function) is Effect:
        t.stack.append(_StyleCall(t.code, inst, callee, args, kw))
        return
    if _namedtuple(function):
        t.stack.append(_Record(function, args, kw))
        return
    if type(function) is MethodType:
        function = function.__func__
    if type(function) is FunctionType and function.__module__ not in (__name__, 'meltygui.model.derivatives_model'):
        # Calls through a renderer may enter their recorded body after the call event.
        if not hasattr(function, '__gui_definition__'):
            self.helper(dispatch.code(function))
        t.pending.append(('unseen', callee, *args, *kw.values()))
    else:
        result = None if kw else self.pure(t, callee, args)
        if result is not None:
            if type(result) is _Partial:
                self.escape(*args)
            t.stack.append(result)
            return
        if type(callee) is _Opaque:
            # An observer behind an unresolved receiver can still identify itself on entry.
            t.pending.append(('unseen', callee, *args, *kw.values()))
        else:
            self.escape(callee, *args, *kw.values())
    t.stack.append(_Opaque(callee, *args, *kw.values()))


def _compare(self, t, inst):
    # The interpreter decides the comparison. Keep text and switches without repeating it.
    right, left = t.pop(), t.pop()
    if inst.opname == 'CONTAINS_OP' and left is not None and right is not None and _plain_key(left.value):
        # Exact containers compare plain data without advancing a separate iterator.
        data = right.value
        if (type(data) is dict and self.slots(data) is not None or
                type(data) in (list, tuple) and all(map(_plain_key, data))):
            t.stack.append(_Partial((left, right)))
            return
    if inst.opname != 'IS_OP':
        self.escape(left, right)
    t.stack.append(_Partial((left, right)))


def _convert(self, t, inst):
    # Python did the conversion. Keep the condition or format input without calling it again.
    value = t.pop()
    if type(value) is _Partial or (inst.opname == 'TO_BOOL' and value is not None and type(value.value) is bool):
        t.stack.append(value)
    else:
        t.stack.append(_Partial((value,)))

def _formatted(self, t, inst):
    if inst.opname == 'FORMAT_WITH_SPEC' or (inst.opname == 'FORMAT_VALUE' and inst.arg & 4):
        t.pop()
    t.stack.append(_Partial((t.pop(),)))


def _build_string(self, t, inst):
    # The literal pieces are fragments of the f-string, not standalone quoted tokens.
    t.stack.append(_Partial(arg for arg in t.take(inst.arg) if type(arg) is _Partial))


@lru_cache(maxsize=256)
def _joins(code):
    """Where each branch rejoins. A return or back edge ends this forward path."""
    table, _ = _table(code)
    end = len(code.co_code)
    after = {}
    for offset, (_, inst, following) in reversed(table.items()):
        name = inst.opname
        next_ = following if following >= 0 else end
        if name.startswith(('RETURN_', 'RAISE_', 'RERAISE', 'JUMP_BACKWARD')):
            next_ = end
        elif name == 'JUMP_FORWARD':
            next_ = inst.argval
        elif name.startswith('POP_JUMP') or name == 'FOR_ITER':
            other = inst.argval if inst.argval > offset else end
            while other != next_:
                if other < next_:
                    other = after.get(other, end)
                else:
                    next_ = after.get(next_, end)
        after[offset] = next_
    return after


def _condition(self, t, inst):
    condition = t.pop()
    depth = len(t.stack)
    # In "left or right", right replaces the copy of left still on the stack.
    following = t.table[inst.offset][2]
    parts = condition.operands if type(condition) is _Partial else (condition,)
    if depth and t.table[following][1].opname == 'POP_TOP' and (
            t.stack[-1] is condition or len(parts) == 1 and t.stack[-1] is parts[0]):
        depth -= 1
    t.guards.append(_Guard(inst.offset, _joins(t.version.base if t.version else t.code)[inst.offset], depth, condition))
    choices = tuple(p for p in parts if p is not None and type(p.value) in (bool, str))
    if choices:
        t.conditions[inst.offset] = choices


class _List(Pack):
    """Slots in a temporary list point to the reads that filled them."""
    __slots__ = ('state',)

    def __init__(self, parts=()):
        Origin.__init__(self, MISSING)
        self.parts, self.fresh, self.state = list(parts), False, _State()


class _Deferred(Origin):
    """An already recorded row. Expand its arithmetic only on a component read."""
    __slots__ = ()

class _View(Origin):
    """Reusable view of a dictionary. Snapshot individual reads only when pulled."""
    __slots__ = ('mapping', 'method')

    def __init__(self, mapping, method):
        super().__init__(MISSING)
        self.mapping, self.method, self.links = mapping, method, (mapping,)

    def entry(self, recorder, key):
        label = Live(key)
        label.row = (key,)
        if self.method is dict.keys:
            return label
        stored = self.mapping.value
        if self.method is dict.values and type(stored) is dict:
            row = stored[key]
            saved = recorder.objects.get(id(row))
            if saved and type(saved[1]) is tuple and saved[2]:
                value = _Deferred(row)
                value.row = label.row
                return value
        value = recorder.entry(self.mapping, key)
        if self.method is dict.items:
            return Pack((label, value), False)
        if value is not None:
            value = copy(value)
            value.row = label.row
        return value


class _Stream(Origin):
    """An iterator over labels. All aliases advance the same cursor."""
    __slots__ = ('cursor', 'sources', 'state')

    def __init__(self, cursor, links):
        super().__init__(MISSING)
        self.cursor, self.links = cursor, links
        self.sources, self.state = links, _State()


def _lost(item):
    if type(item) is _Lost:
        return True
    if type(item) in (_List, Map):
        return item.state.lost
    if type(item) is _View:
        return _lost(item.mapping)
    if isinstance(item, _Stream):
        return item.state.lost or any(_lost(source) for source in item.sources)
    return False


class _Nested(Origin):
    def __init__(self, code):
        super().__init__(MISSING)
        self.code = code


def _function(self, t, inst):
    code = t.pop()
    if inst.opname == 'SET_FUNCTION_ATTRIBUTE':
        t.pop()
        t.stack.append(code)
        return
    t.take(_effect(inst)[0] - 1)
    if code is not None and type(code.value) is CodeType:
        t.stack.append(_Nested(code.value))
    else:
        t.stack.append(_Opaque(code))


class _Producer(_Stream):
    """A yield appends one label. Only the real program resumes the generator."""
    def __init__(self, code, function, args, kw):
        self.queue = deque()
        super().__init__(self, args)
        self.code, self.function, self.kw = code, function, kw
        if kw:
            self.sources = (*args, *kw.values())

    def __iter__(self):
        return self

    def __next__(self):
        if not self.queue:
            raise StopIteration
        return self.queue.popleft()


class _Demand(Exception):
    """Pause a label-only builtin at the next Python generator input."""


class _Column:
    """Keep a partially read row across generator resumes, even through nested zip."""
    __slots__ = ('cursor', 'value')

    def __init__(self, cursor):
        self.cursor = cursor
        self.value = MISSING

    def __iter__(self):
        return self

    def __next__(self):
        if self.value is MISSING:
            if type(self.cursor) is _Producer:
                self.value = self.cursor
                raise _Demand(self.cursor)
            self.value = self.cursor.read() if type(self.cursor) is _Pulls else next(self.cursor)
        elif self.value is self.cursor:
            self.value = next(self.cursor)
        return self.value


class _Pulls:
    """Drive the same builtin over inert columns, stopping where the real generator starts."""
    __slots__ = ('columns', 'rows', 'ready')

    def __init__(self, rows, streams):
        self.columns = list(map(_Column, streams))
        self.rows = rows(*self.columns)
        self.ready = deque()

    def read(self):
        if self.ready:
            return self.ready.popleft()
        return self.row()

    def row(self):
        # An input that pauses leaves the other columns cached for the retry.
        complete = True
        try:
            return next(self.rows)
        except _Demand:
            complete = False
            raise
        finally:
            if complete:
                for column in self.columns:
                    column.value = MISSING

    def request(self):
        try:
            while True:
                self.ready.append(self.row())
        except _Demand as demand:
            return demand.args[0]
        except StopIteration:
            return None

    def __iter__(self):
        return self

    def __next__(self):
        while True:
            try:
                return self.read()
            except _Demand:
                # No further user-code resumes. The next label determines exhaustion.
                pass


def _compose(rows, *streams):
    if any(isinstance(cursor, (_Pulls, _Producer)) for cursor in streams):
        return _Pulls(rows, streams)
    return rows(*streams)


def _request(parent):
    for kind, *rest in parent.pending:
        if kind in ('collect', 'extend'):
            cursor = rest[1]
        elif kind == 'unpack':
            cursor = rest[0]
        elif kind == 'iter' and parent.stack and type(parent.stack[-1]) is _Iteration:
            cursor = parent.stack[-1].cursor
        elif kind == 'mutate' and rest[0] is list.extend and isinstance(rest[2][0], _Stream):
            cursor = rest[2][0].cursor
        else:
            continue
        if type(cursor) is _Pulls:
            return cursor.request()
        if type(cursor) is _Producer:
            return cursor


def _yield(self, t, inst):
    if t.producer is not None:
        t.producer.queue.append(t.pop())
        # Native consumers may resume the same frame repeatedly without a caller event.
        self.frames.pop()
    t.stack.append(None)


def _rows(recorder, source, reverse=False):
    """Only advance private cursors and read exact builtin containers."""
    if _lost(source):
        return None
    if isinstance(source, _Stream):
        return None if reverse else source.cursor
    if isinstance(source, Pack):
        return reversed(source.parts) if reverse else iter(source.parts)
    if type(source) is Map or isinstance(source, Live) and type(source.value) is dict:
        source = _View(source, dict.keys)
    if type(source) is _View:
        owner = source.mapping
        mapping = owner.parts if type(owner) is Map else owner.value
        if not all(map(Identities.is_key, mapping)):
            return None
        keys = reversed(mapping) if reverse else iter(mapping)
        return (source.entry(recorder, key) for key in keys)
    if not isinstance(source, (Live, Site)):
        return None
    data = source.value
    if type(data) in (str, range, bytes):
        return map(Live, reversed(data) if reverse else data)
    if type(data) in (list, tuple):
        return _sequence(recorder, source, len(data) - 1 if reverse else 0, -1 if reverse else 1)


def _sequence(recorder, source, index, step):
    while 0 <= index < len(source.value):
        yield recorder.entry(source, index)
        index += step


def _orderable(value):
    return type(value) in (int, float, str, bytes, bool) or type(value) is tuple and all(map(_orderable, value))


def _collect(function, cursor, option, keys, source):
    if _lost(source):
        return _Lost(source)
    if function is next:
        return next(cursor, option)
    parts = list(cursor)
    if function is sorted:
        keys = [p.value if p is not None else MISSING for p in parts] if keys is None else keys
        if len(keys) != len(parts) or not all(map(_orderable, keys)):
            return _Opaque(Live(sorted))
        parts = [parts[i] for i in sorted(range(len(parts)), key=keys.__getitem__, reverse=option)]
    return Pack(parts, True) if function is tuple else _List(parts)


def _sort_key(code, offset, value):
    # Only the real key function runs. Save its answer in input order.
    parent = sys._getframe(1).f_back
    for recording in _active.get(id(code), ()):
        if recording.thread != get_ident():
            continue
        for t in reversed(recording.frames):
            if t.frame is parent and t.sort is not None and t.sort[0] is code:
                t.sort[1].append(value)
                break


def _numbered(index, item):
    result = Pack((Live(index), item), False)
    if item is not None and not item.row and Identities.is_key(item.value) and type(item.value) is not float:
        result.row = (item.value,)
    return result


def _iterable(recorder, trace, function, callee, args, kw):
    if function is dict.items or function is dict.keys or function is dict.values:
        if not (args or kw) and callee.root is not None:
            return _View(callee.root, function)
    if not args and not kw and (function is list or function is tuple):
        return _List() if function is list else Pack((), True)
    if function is dict.copy or function is dict:
        base = callee.root if function is dict.copy else args[0] if len(args) == 1 else None
        if type(base) is Map:
            return Map(base.parts | kw)
        if isinstance(base, Live) and type(base.value) is dict and all(map(Identities.is_key, base.value)):
            return Map({key: recorder.entry(base, key) for key in base.value} | kw)
        if not args and function is dict:
            return Map(kw.copy())
    if function is len and len(args) == 1 and args[0] is not None:
        source = args[0]
        if type(source) in (Pack, _List, Map):
            return Live(len(source.parts))
        if type(source.value) in (dict, list, tuple, str, bytes, range):
            return Live(len(source.value))
    if function is range and 0 < len(args) <= 3 and all(a is not None and type(a.value) is int for a in args):
        if len(args) < 3 or args[2].value:
            return Live(range(*(a.value for a in args)))
    if function is zip:
        strict = kw.get('strict')
        if strict is not None and type(strict.value) is not bool:
            return
        streams = [_rows(recorder, arg) for arg in args]
        if all(stream is not None for stream in streams):
            def rows(*columns):
                return map(lambda parts: Pack(parts, False), zip(*columns, strict=strict.value if strict else False))

            return _Stream(_compose(rows, *streams), args)
    if not args or len(args) > 2:
        return
    if function is enumerate:
        start = args[1] if len(args) == 2 else kw.get('start')
        cursor = _rows(recorder, args[0])
        if cursor is not None and (start is None or type(start.value) is int):
            initial = start.value if start else 0
            return _Stream(_compose(lambda s: starmap(_numbered, enumerate(s, initial)), cursor), args)
    if function is iter or function is reversed:
        if len(args) == 1:
            cursor = _rows(recorder, args[0], function is reversed)
            if cursor is not None:
                return _Stream(cursor, args)
    if function is next or function is list or function is tuple or function is sorted:
        cursor = _rows(recorder, args[0])
        if cursor is not None:
            option = args[1] if len(args) == 2 else None
            keys = None
            if function is sorted:
                key, reverse = kw.get('key'), kw.get('reverse')
                if reverse is not None and type(reverse.value) not in (bool, int):
                    return
                option = bool(reverse.value) if reverse is not None else False
                if key is not None and key.value is not None:
                    if type(key) is _Nested:
                        code = key.code
                    elif type(key.value) is FunctionType:
                        code = key.value.__code__
                    elif type(key.value) is MethodType:
                        code = key.value.__func__.__code__
                    else:
                        return
                    if not isinstance(cursor, (_Pulls, _Producer)):
                        # sorted materializes before calling its key. A key may mutate the input.
                        cursor = list(cursor)
                    recorder.arm((code,), returns=True)
                    keys = []
                    trace.sort = code, keys
            # A generator can still yield, or the real call can raise.
            trace.pending.append(('collect', function, cursor, option, keys, args[0]))
            return _Opaque(*args)


class _Iteration(_Stream):
    __slots__ = ('source', 'offset', 'index', 'current')

    def __init__(self, recorder, source, offset):
        super().__init__(_rows(recorder, source), (source,))
        self.source, self.offset = source, offset
        self.index, self.current = 0, None

    def advance(self):
        self.index += 1
        if _lost(self):
            self.current = _Lost(self.source)
        else:
            self.current = next(self.cursor, None) if self.cursor is not None else None
        return self.current


def _keys(item):
    if item is not None:
        yield from item.row
        if type(item) is Pack and not item.row:
            for part in item.parts:
                yield from _keys(part)


def _get_iter(self, t, inst):
    t.stack.append(_Iteration(self, t.pop(), inst.offset))


def _for_iter(self, t, inst):
    t.pending.append(('iter', t.table[inst.offset][2]))


def _return_value(self, t, inst):
    t.result, t.done = t.guarded(t.pop()), True


def _return_const(self, t, inst):
    _load_const(self, t, inst)
    t.result, t.done = t.guarded(t.pop()), True


_OPS = {
    'LOAD_CONST': _load_const, 'LOAD_FAST_AND_CLEAR': _load_clear, 'LOAD_CLOSURE': _load_fast,
    'MAKE_FUNCTION': _function, 'SET_FUNCTION_ATTRIBUTE': _function, 'YIELD_VALUE': _yield,
    **dict.fromkeys(LOADS, _load_fast), **dict.fromkeys(WRITES, _store_fast), **dict.fromkeys(STORES, _pair),
    'DELETE_FAST': _delete_fast, 'TO_BOOL': _convert, 'CONVERT_VALUE': _convert,
    'LOAD_GLOBAL': _load_global, 'LOAD_ATTR': _load_attr, 'BINARY_OP': _binary_op, 'UNARY_NEGATIVE': _negative,
    **dict.fromkeys(PACK, _pack), **dict.fromkeys(SHUFFLE, _shuffle), **dict.fromkeys(UNPACK, _unpack),
    'BUILD_MAP': _build_map, 'BUILD_CONST_KEY_MAP': _build_const_key_map,
    'BUILD_SLICE': _slice, 'BINARY_SLICE': _slice, 'STORE_SLICE': _store_slice,
    'LIST_APPEND': _extend, 'LIST_EXTEND': _extend,
    'BINARY_SUBSCR': _subscript, 'STORE_SUBSCR': _store_subscript, 'DELETE_SUBSCR': _delete_item,
    'KW_NAMES': _kw_names, 'CALL': _call, 'CALL_KW': _call,
    'GET_ITER': _get_iter, 'FOR_ITER': _for_iter, 'RETURN_VALUE': _return_value, 'RETURN_CONST': _return_const,
    'MAP_ADD': _map_add, 'CALL_FUNCTION_EX': _call_ex, 'DICT_MERGE': _merge, 'DICT_UPDATE': _merge,
    'COMPARE_OP': _compare, 'IS_OP': _compare, 'CONTAINS_OP': _compare,
    'POP_JUMP_IF_TRUE': _condition, 'POP_JUMP_IF_FALSE': _condition,
    'POP_JUMP_IF_NONE': _condition, 'POP_JUMP_IF_NOT_NONE': _condition,
    'UNARY_NOT': _formatted, 'FORMAT_VALUE': _formatted, 'FORMAT_SIMPLE': _formatted,
    'FORMAT_WITH_SPEC': _formatted, 'BUILD_STRING': _build_string,
}


def _effect(inst):
    pair = EFFECTS.get(inst.opname)
    if pair is None or None not in pair:
        return pair
    pops, pushes = pair
    delta = stack_effect(inst.opcode, inst.arg)
    return (pushes - delta, pushes) if pops is None else (pops, pops + delta)


def _cache(self, t, inst):
    cached, fresh = t.pop(), t.pop()
    if type(fresh) is _Record and isinstance(cached, Live) and type(cached.value) is fresh.cls:
        t.pending.append(('cache', inst.argval, cached, fresh))


def _cache_guard(rows):
    # if fresh != obj.attr: obj.attr = fresh
    if len(rows) != 8:
        return False
    a, b, read, compare, jump, source, owner, write = rows
    return (compare.argval == '!=' and jump.opname == 'POP_JUMP_IF_FALSE'
            and read.opname == 'LOAD_ATTR' and write.opname == 'STORE_ATTR' and read.argval == write.argval
            and a.opname == source.opname == 'LOAD_FAST' and a.argval == source.argval
            and b.opname == owner.opname and b.opname in ('LOAD_FAST', 'LOAD_DEREF', 'LOAD_GLOBAL')
            and b.argval == owner.argval and jump.argval > write.offset)


@lru_cache(maxsize=256)
def _table(code):
    """offset -> (handler or exact effect, instruction, offset of the instruction after it)."""
    code_ = Bytecode(code)
    rows = list(code_)
    table = {}
    for inst, following in zip(rows, [*rows[1:], None]):
        handler = _OPS.get(inst.opname) or _effect(inst)
        table[inst.offset] = handler, inst, following.offset if following else -1
    for i, inst in enumerate(rows):
        if inst.opname == 'COMPARE_OP' and _cache_guard(rows[i-3:i+5]):
            jump = rows[i+1]
            table[inst.offset] = (0, 0), inst, jump.offset
            table[jump.offset] = _cache, jump, rows[i+2].offset
        elif inst.argrepr == 'INTRINSIC_LIST_TO_TUPLE':
            if rows[i-1].opname != 'LIST_APPEND':
                table[inst.offset] = _to_tuple, inst, rows[i+1].offset
                continue
            append = rows[i-1]
            table[append.offset] = _starred, append, inst.offset
            table[inst.offset] = (0, 0), inst, rows[i+1].offset
    handlers = frozenset(entry.target for entry in code_.exception_entries)
    if sys.version_info[:2] == (3, 12) and not handlers:
        _install_loops(table)
    return table, handlers


def _independent(steps, assigned):
    """Reads can depend on earlier writes in this row, never on the previous row."""
    reads = set()
    for handler, inst, _ in steps:
        if handler is _load_fast:
            reads.add(inst.argval)
        elif handler is _store_fast:
            if inst.argval in reads or inst.argval in assigned:
                return False
            assigned.add(inst.argval)
        elif handler not in (_load_global, _load_const, _binary_op, _negative, _call, _pack):
            return False
    return True


def _targets(steps):
    """Paths within one iterator result, including nested unpacking and fused local stores."""
    pending = [()]
    for index, step in enumerate(steps):
        op, inst, _ = step
        if op is _unpack:
            size = len(unpack(inst))
            parent = pending.pop()
            pending.extend((*parent, i) for i in reversed(range(size)))
        elif names := local_access(inst)[0]:
            for name in names:
                yield pending.pop(), name, index + 1
                if not pending:
                    return
        elif inst.opname != 'EXTENDED_ARG':
            return


@lru_cache(maxsize=256)
def _iterations(code):
    rows = list(_table(code)[0].values())
    loops = []
    for i, (op, inst, _) in enumerate(rows):
        if op is _for_iter:
            names = tuple(name for _, name, _ in _targets(rows[i+1:]))
            loops.append((inst.offset, inst.argval, names))
    return loops


def _row(body):
    targets = list(_targets(body))
    if not targets:
        return
    variables = [name for _, name, _ in targets]
    cut = targets[-1][2]
    head, body = body[:cut], body[cut:]
    if len(body) < 4 or any(op not in (_store_fast, _unpack) for op, _, _ in head):
        return

    item = copy = draw = None
    if body[-1][0] is _store_subscript:
        item = _subscript_slot(body[-3][1], body[-2][1])
        if not item or body[-4][0] is not _pack:
            return
        body = body[:-3]
    else:
        if body[-1][0] is _store_fast and body[-2][0] is _load_fast:
            copy = body[-1][1].argval, body[-2][1].argval
            body = body[:-2]
        cut = max((i+1 for i, (op, _, _) in enumerate(body) if op is _store_fast), default=0)
        body, tail = body[:cut], body[cut:]
        if not _drawing(tail):
            return
        draw = tail[:-1]
    assigned = set(variables)
    if not _independent(body, assigned) or item and item[0] in assigned:
        return
    if copy and (copy[1] not in assigned or copy[0] in assigned or any(i.argval == copy[0] for _, i, _ in body)):
        return
    return variables, head, body, item, copy, draw


def _drawing(tail):
    if len(tail) < 4 or tail[-1][1].opname != 'POP_TOP':
        return False
    if tail[0][0] is _load_fast and tail[1][1].opname.startswith('POP_JUMP'):
        if tail[1][1].argval != tail[-1][2]:
            return False
        tail = tail[2:]
    return all(inst.opname in ('PUSH_NULL', 'LOAD_FAST', 'LOAD_ATTR', 'LOAD_CONST', 'BINARY_OP',
                               'BUILD_TUPLE', 'BUILD_LIST', 'LIST_EXTEND', 'LIST_APPEND', 'CALL_INTRINSIC_1')
               for _, inst, _ in tail[:-2]) and tail[-2][1].opname in ('CALL', 'CALL_FUNCTION_EX')


def _install_loops(table):
    """Replace GET_ITER with a checkpoint handler for independent inner loops only."""
    rows = list(table.values())
    positions = {inst.offset: i for i, (_, inst, _) in enumerate(rows)}
    for i, (_, inst, _) in enumerate(rows):
        if inst.opname != 'FOR_ITER' or not i or rows[i-1][1].opname != 'GET_ITER':
            continue
        end = positions[inst.argval] - 1
        back = rows[end][1]
        if back.opname == 'JUMP_BACKWARD' and back.argval == inst.offset:
            spec = _row(rows[i+1:end])
            if spec:
                _, start, after = rows[i-1]
                table[start.offset] = _begin(back.offset, spec), start, after


def _begin(end, spec):
    def begin(recorder, t, inst):
        loop = _Loop(t, end, spec, _Iteration(recorder, t.pop(), inst.offset))
        if (recorder.site or recorder.picking) and loop.valid():
            t.loop = loop
            if type(loop.iterator.source) is _List:
                loop.iterator.current = next(loop.iterator.cursor, None)
        else:
            # Restore disabled offsets when an operand or the selected call changed.
            t.stack.append(loop.iterator)
            events = sys.monitoring.get_local_events(_slot, t.code)
            sys.monitoring.set_local_events(_slot, t.code, 0)
            sys.monitoring.set_local_events(_slot, t.code, events)
    return begin


class _Loop:
    """Keep the last iteration's inputs until a draw or loop exit needs its values.
    A stored tuple carries the same inputs through later indexing and sorting.
    """

    def __init__(self, t, end, spec, iterator):
        self.t, self.end, self.iterator = t, end, iterator
        self.variables, self.head, self.steps, self.item, self.copy, self.draw = spec
        self.inputs = itemgetter(*self.variables)
        self.shown = False
        self.last = MISSING
        self.names = t.names.copy()
        self.globals = {i.argval: t.frame.f_globals.get(i.argval, t.frame.f_builtins.get(i.argval))
                        for op, i, _ in self.steps if op is _load_global}

    def valid(self):
        # Only restartable, indexable sources can be expanded from a checkpoint.
        if isinstance(self.iterator.source, _Stream):
            return False
        if type(self.iterator.source) is _List and self.item:
            return False
        if type(self.iterator.source) is _View and (self.draw or self.iterator.source.method is dict.values):
            return False
        if self.item:
            target = self.item[0]
            if type(self.t.local(target)) is not dict or type(self.names.get(target)) is Map:
                return False
        elif not self.t.recording.picking and (self.t.code, self.draw[-1][1].offset) != self.t.recording.site:
            return False
        return all(type(v) in _SCALARS or type(v) is BuiltinFunctionType and v in MATH
                   for v in self.globals.values())

    def checkpoint(self):
        self.iterator.index += 1
        if type(self.iterator.source) is _List:
            self.iterator.current = next(self.iterator.cursor, None)
        if self.shown:
            return
        values = self.t.frame.f_locals
        self.last = self.inputs(values)
        if self.item:
            self.t.recording.stored(self.t.code, values, self.item, loop=(self, self.last))

    def expand(self, inputs, index=None):
        source = self.t
        recorder = source.recording
        row = Trace(recorder, source.frame, source.code)
        row.names = self.names.copy()
        row.globals = self.globals
        # The checkpoint already holds the real key. Use the ordinary unpack handlers.
        source_labels = self.iterator.source
        entry = None
        if type(source_labels) is _View:
            if source_labels.method is dict.items:
                entry = source_labels.entry(recorder, inputs[0])
            elif source_labels.method is dict.keys:
                entry = source_labels.entry(recorder, inputs)
        elif index is not None and (isinstance(source_labels, Pack) or
                                    isinstance(source_labels, Live) and type(source_labels.value) in (tuple, list)):
            entry = recorder.entry(source_labels, index)
        if entry is not None:
            row.stack.append(entry)
            for handler, inst, _ in self.head:
                handler(recorder, row, inst)
        for key, value in zip(self.variables, (inputs,) if len(self.variables) == 1 else inputs):
            item = row.names.get(key) if entry is not None else None
            if item is not None and item.value is not value and not _same(item.value, value):
                item = None
            if item is None:
                item = recorder.live(value)
                if type(item) is Live:
                    item.links = (_Opaque(self.iterator.source),)
            row.names[key] = item
        for handler, inst, _ in self.steps:
            handler(recorder, row, inst)
        return row

    def expose(self, leaving):
        t = self.t
        if not leaving or self.shown or self.last is not MISSING:
            index = self.iterator.index
            row = self.expand(self.inputs(t.frame.f_locals), index - int(leaving))
            if self.copy and self.last is not MISSING:
                dest, src = self.copy
                row.names[dest] = row.names[src] if leaving else self.expand(self.last, index - 1).names[src]
            if not leaving and self.draw:
                # Only the picked row needs the inputs passed directly to the drawing.
                for _, inst, _ in self.draw:
                    t.recording.instruction(row, inst.offset)
                t.call = row.call
                t.conditions.update(row.conditions)
                t.guards.extend(row.guards)
            t.names.update(row.names)
            t.lines.update(row.lines)
            t.values = None
            self.shown = True
        if leaving:
            t.loop = None


def _above(ancestor, frame):
    for _ in range(96):
        if frame is None:
            return False
        if frame is ancestor:
            return True
        frame = frame.f_back
    return False


_UNKNOWN = None, None, -1
_active = {}  # id(code) -> its recordings. Equal code can belong to different source files.
_slot = _observer = None


def _replacement(target):
    """Observe a style replacement before its first instruction, only for a recorded call."""
    actual = dispatch.body(target)
    if actual is None:
        return
    code = dispatch.code(actual)
    frame, public, _ = dispatch.forwarded(sys._getframe(1), code)
    if public is not None and frame is not None:
        for recording in _active.get(id(frame.f_code), ()):
            if recording.frames and recording.frames[-1].frame is frame:
                recording.helper(code, plain=actual is target)


def _observe(code, offset):
    """Cache registration retains its argument without changing its contents."""
    frame = sys._getframe(1).f_back
    if frame is not None:
        for recording in _active.get(id(frame.f_code), ()):
            if recording.frames and recording.frames[-1].frame is frame:
                recording.frames[-1].observed(frame.f_lasti)


def _dispatch(code, offset):
    owners = _active.get(id(code), ())
    frame = sys._getframe(1)
    for recording in owners:
        try:
            t = recording.frames[-1] if recording.frames else None
            if t is None or t.frame is not frame:
                if get_ident() != recording.thread:
                    continue
                if id(code) in recording.helpers:
                    back = dispatch.forwarded(frame.f_back, code)[0]
                    if not any(c.frame is back for c in recording.frames):
                        continue
                t = recording.switch(frame, code)
            recording.events += 1
            if t.loop and offset == t.loop.end:
                t.loop.checkpoint()
            elif t.loop and offset < t.loop.end:
                if len(owners) == 1:
                    return sys.monitoring.DISABLE
            else:
                recording.instruction(t, offset)
        except Exception:  # noqa: BLE001 - A monitoring callback must never raise into the user's drawing.
            recording.frames.clear()
            recording.objects.clear()


def recorded(frame):
    """The trace of a live frame under an armed recording."""
    # A nested popup can also be recording this caller. Prefer the selection binding now.
    found = None
    for recording in _active.get(id(frame.f_code), ()):
        for trace in reversed(recording.frames):
            if trace.frame is frame:
                if found is None or recording.drawing is not None:
                    found = trace
                break
    if found is not None and found.loop:
        found.loop.expose(False)
    return found


class _Writes:
    """One capture's evidence for an exact list or dictionary."""
    __slots__ = ('owner', 'safe', 'labels', 'lost')

    def __init__(self, owner):
        self.owner, self.safe = owner, None
        self.labels, self.lost = {}, False


class Recording:
    def __init__(self):
        self.codes, self.frames = (), []
        self.suspended, self.writes = {}, {}
        self.styles = []
        self.declarations = {}
        self.factories = {}
        self.paint = self.answers = None
        self.inputs = self.function = self.supplied = None
        self.completed = None
        self.returned = {}
        self.watching, self.helpers = {}, set()
        self.parameters = ()
        self.drawing = None
        self.picking = False
        self.objects = {}  # Hold fresh objects until the next outermost call.
        self.thread = self.site = self.view = None
        self.events = 0

    def escape(self, *items):
        """An opaque operation may change state even if nobody uses its result."""
        pending = list(items)
        seen = set()
        while pending:
            item = pending.pop()
            if item is None or id(item) in seen:
                continue
            seen.add(id(item))
            if isinstance(item, _Stream):
                item.state.lost = True
                # Consuming one cursor can advance the cursors it wraps. A fresh cursor
                # over the same input collection still starts at the beginning.
                for source in item.sources:
                    if isinstance(source, _Stream) or type(item) is _Producer:
                        pending.append(source)
                    elif isinstance(source, Pack):
                        pending.extend(source.parts)
                    elif type(source) is _View and type(source.mapping) is Map:
                        pending.extend(source.mapping.parts.values())
            elif type(item) is _View:
                pending.append(item.mapping)
            elif type(item) is Map:
                item.state.lost = True
                pending.extend(item.parts.values())
            elif isinstance(item, Pack):
                if type(item) is _List:
                    item.state.lost = True
                pending.extend(item.parts)
            elif isinstance(item, Live):
                if type(item.value) in (dict, list):
                    self.forget(item.value)
                if item.bound is not None:
                    pending.append(item.bound)
                pending.extend(link for link in item.links if type(link) is _Opaque)
            elif isinstance(item, _Opaque):
                pending.extend(item.possible)
                pending.extend(item.links)

    def capture(self, function, args, inputs, *, kwargs=None, bind=None):
        """Run the real call once. Bind its result now or keep a segment for a later consumer."""
        target = function.__func__ if type(function) is MethodType else function
        if type(target) is not FunctionType:
            return function(*args, **(kwargs or {})), None
        self.view = dispatch.code(target)
        self.inputs, self.function = inputs, target
        kwargs = kwargs or {}
        self.completed = []
        try:
            if bind is not None:
                labels = (None,) * (len(args) + (target is not function))
                try:
                    self.supplied = dispatch.bind(target, labels, dict.fromkeys(kwargs))
                except TypeError:
                    return function(*args, **kwargs), None
            if not self.arm((self.view,)):
                return function(*args, **kwargs), None
            value = function(*args, **kwargs)
            root = self.frames[0] if self.frames else None
            if root and root.code is self.view and root.done:
                # A disagreement disproves the trace. Agreement alone never proves an owner.
                if root.result is not None and _disagrees(root.result.value, value):
                    return value, None
                if bind is not None:
                    return value, bind(root, value)
                calls = tuple((t.code, t.entry, t.result) for t in (root, *reversed(self.completed)))
                return value, Segment(inputs, root.result, calls)
            return value, None
        finally:
            self.stop()
            self.completed = self.supplied = self.inputs = self.function = None

    def helper(self, code, *, plain=True):
        if id(code) in self.watching and sys.monitoring.get_local_events(_slot, code) & sys.monitoring.events.INSTRUCTION:
            return
        if self.arm((code,)) and plain:
            self.helpers.add(id(code))

    def arm(self, codes, *, returns=False):
        """Record these code objects from their next call on. Returns False without sys.monitoring."""
        global _slot, _observer
        monitor = getattr(sys, 'monitoring', None)
        if monitor is None:
            return False
        if _slot is None:
            slot = next((i for i in (3, 4) if monitor.get_tool(i) is None), None)
            if slot is None:
                return False
            from meltygui.core.rendering.retained_gui_prototype import RetainedGui
            _observer = RetainedGui.associate
            monitor.use_tool_id(slot, 'MeltyGUI origins')
            monitor.register_callback(slot, monitor.events.PY_START, _observe)
            monitor.set_local_events(slot, _observer.__code__, monitor.events.PY_START)
            monitor.register_callback(slot, monitor.events.INSTRUCTION, _dispatch)
            monitor.register_callback(slot, monitor.events.PY_RETURN, _sort_key)
            _slot = slot
            dispatch.trace_target = _replacement
        self.thread = get_ident()
        for code in codes:
            if entry := dispatch.record_at(code):
                code = entry.original.__code__
            owners = _active.setdefault(id(code), [])
            if self not in owners:
                owners.append(self)
                self.watching[id(code)] = code
            event = monitor.events.PY_RETURN if returns else monitor.events.INSTRUCTION
            previous = monitor.get_local_events(_slot, code)
            if previous & event:
                monitor.set_local_events(_slot, code, 0)
            monitor.set_local_events(_slot, code, previous | event)
        return True

    def pause(self, *, keep_items=False):
        """Release arithmetic tracing. The picker may still need this pass's stored items."""
        global _slot, _observer
        if not keep_items:
            self.objects.clear()
        if self.frames:
            self.codes = tuple(self.watching.values())
        for trace in (*self.frames, *(self.completed or ()), *self.suspended.values()):
            trace.release()
        self.frames.clear()
        self.suspended.clear()
        self.writes.clear()
        if not self.watching:
            return
        monitor = sys.monitoring
        for key, code in self.watching.items():
            owners = _active[key]
            owners.remove(self)
            if not owners:
                monitor.set_local_events(_slot, code, 0)
                del _active[key]
        self.styles.clear()
        self.declarations.clear()
        self.returned.clear()
        self.factories.clear()
        self.watching.clear()
        self.helpers.clear()
        if not _active:
            monitor.set_local_events(_slot, _observer.__code__, 0)
            monitor.register_callback(_slot, monitor.events.PY_START, None)
            monitor.register_callback(_slot, monitor.events.INSTRUCTION, None)
            monitor.register_callback(_slot, monitor.events.PY_RETURN, None)
            monitor.free_tool_id(_slot)
            _slot = _observer = None
            dispatch.trace_target = None

    def stop(self):
        self.pause()
        self.codes = ()

    def instruction(self, t, offset):
        if t.loop:
            t.loop.expose(True)
        stack = t.stack
        if offset in t.handlers:
            # A failed pull still advances a shared iterator. A failed store never commits.
            for kind, *args in t.pending:
                try:
                    if kind == 'iter' and stack and type(stack[-1]) is _Iteration:
                        stack[-1].advance()
                    elif kind == 'collect' and args[0] in (next, list, tuple):
                        _collect(*args)
                    elif kind in ('sorted', 'extend'):
                        self.escape(args[0])
                    elif kind == 'mutate' and args[0] is list.extend:
                        self.escape(args[1], *args[2])
                    elif kind == 'unpack':
                        self.escape(args[2])
                    elif kind == 'unseen':
                        self.escape(*args)
                except (ValueError, RuntimeError, StopIteration):
                    pass
            t.sort = None
            t.pending.clear()
            stack.clear()
        elif t.pending:
            self.settle(t, offset)
        while t.guards:
            guard = t.guards[-1]
            if guard.start < offset < guard.end:
                break
            # A conditional expression leaves its chosen arm on the stack at the join.
            if len(stack) > guard.depth and stack[-1] is not guard.condition:
                stack[-1] = t.guarded(stack[-1])
            t.guards.pop()
        t.call = None
        handler, inst, _ = t.table.get(offset, _UNKNOWN)
        if handler is None:
            self.escape(*stack)
            stack.clear()
        elif type(handler) is tuple:
            pops, pushes = handler
            if pops and pushes:
                inputs = t.take(pops)
                self.escape(*inputs)
                stack.extend([_Opaque(*inputs)] * pushes)
            elif pops:
                popped = t.take(pops)
                if inst.opname not in ('POP_TOP', 'END_FOR'):
                    self.escape(*popped)
            elif pushes:
                stack.extend([None] * pushes)
        else:
            handler(self, t, inst)
            if t.reads is not None and handler in (_load_attr, _load_global, _subscript):
                t.note_read(stack[-1], (t.code, inst.offset) if handler is _subscript else None)

    def switch(self, frame, code):
        frames = self.frames
        for i in range(len(frames) - 1, -1, -1):
            t = frames[i]
            if t.frame is frame:
                child = frames[i + 1] if i + 1 < len(frames) else None
                del frames[i + 1:]
                # A direct call that returned normally hands its result's origin back.
                if (child is not None and child.done and child.direct and child.caller is t
                        and t.call is not None and t.stack):
                    t.stack[-1] = child.result
                    if self.completed is not None:
                        self.completed.append(child)
                    if child.result is not None and (self.site or self.supplied is not None):
                        self.returned.setdefault(child.result, []).append((child.code, child.entry, child.result))
                return t
        while frames and (frames[-1].done or not _above(frames[-1].frame, frame)):
            frames.pop()
        if not frames:
            self.objects.clear()
        suspended = self.suspended.get(frame)
        t = suspended or Trace(self, frame, code)
        # Closing a partially consumed generator can enter its exception handler
        # directly. Only an ordinary resume requests another input.
        if code.co_flags & CO_GENERATOR and frames and frame.f_lasti not in t.handlers:
            producer = _request(frames[-1])
            if suspended:
                if producer is not t.producer:
                    self.escape(t.producer, producer)
            elif producer is not None and producer.code is code:
                t.producer = producer
                self.suspended[frame] = t
            elif producer is not None:
                self.escape(producer)
        if not suspended:
            self.receive(t)
        frames.append(t)
        return t

    def receive(self, t):
        """Parameters take the origins of the recorded call that is running this frame."""
        frame, code = t.frame, t.code
        values = frame.f_locals
        back, public, actual, direct = dispatch.caller(frame.f_back, code)
        given = {}
        only, positional_names, keywords_only, extra, rest = dispatch.layout(code)
        names = only + positional_names
        caller = next((c for c in reversed(self.frames) if c.frame is back), None)
        # While a call runs, f_lasti rests on the CALL instruction or its inline cache.
        if (caller is not None and caller.call is not None
                and caller.call[0] <= back.f_lasti < caller.table[caller.call[0]][2]):
            _, callee, positional, keywords = caller.call
            function = callee.value if isinstance(callee, Live) else None
            receiver = callee.bound if isinstance(callee, Live) else None
            if type(function) is MethodType:
                receiver = Live(function.__self__)
                receiver.reached(callee, '__self__')
                function = function.__func__
            target = actual or dispatch.body(function)
            if (type(target) is FunctionType and (public is None or function is public)
                    and dispatch.code(target) is code):
                t.function = target
                t.caller, t.direct = caller, direct
                if t.direct and caller.reads is not None:
                    t.reads = caller.reads
                # A bound method receives the same path as an explicit first argument.
                if receiver is not None and (not names or values.get(names[0]) is receiver.value):
                    positional = (receiver, *positional)
                given = dispatch.bind(target, positional, keywords, view=not direct)
                caller.observed(caller.call[0])
        if self.inputs is not None and not self.frames and code is self.view:
            t.function = self.function
            if self.inputs:
                given = dispatch.bind(self.function, self.inputs, {})
        if t.producer is not None:
            p = t.producer
            t.function = p.function
            given = dispatch.bind(p.function, p.links, p.kw) if p.function else {'.0': p.links[0]}
        if extra in given:
            t.names[extra] = Pack(given.pop(extra), False)
        if rest in given:
            t.names[rest] = Map(given.pop(rest))
        for name in names + keywords_only:
            value = values.get(name, MISSING)
            origin = given.get(name)
            if _lost(origin):
                t.names[name] = _Lost(origin)
                continue
            if isinstance(origin, Vector) and type(value) is type(origin.prototype) and origin.value == tuple(value):
                t.names[name] = origin
                continue
            if type(origin) is _Partial and origin.value is MISSING:
                origin.value = value
            if type(origin) is _Opaque and type(value) is list:
                origin.value = value
            if isinstance(origin, (Pack, Map, _Stream, _View)) and origin.value is MISSING:
                self.note(value, origin)
            if origin is None or origin.value is MISSING or not (origin.value is value or _same(origin.value, value)):
                origin = self.live(value)
                if type(origin) is Live:
                    origin = Arg(t, name, value)
                    origin.omitted = (name not in self.supplied if self.supplied is not None and not self.frames
                                      else t.direct and name not in given)
                    if name in given:
                        source = given[name]
                        origin.links = (source if type(source) is _Opaque else _Opaque(source),)
            if type(origin) is Live and origin.owner is None and type(value) in (dict, LiveDict) and not t.direct:
                # A module dictionary passed into a view also has a row for that view's argument.
                source, origin = origin, Arg(t, name, value)
                origin.links = (source,)
            if type(origin) is Live and origin.name is None:
                origin.name = name
            t.names[name] = origin
            t.labels[id(origin)] = name
        if rest and rest not in t.names:
            # An entry through the renderer still has individual keyword origins.
            options = values.get(rest, {})
            packed = t.names[rest] = Map({k: Arg(t, k, v) for k, v in options.items()})
            packed.value = options
        for name in code.co_freevars:
            if type(value := values.get(name)) in _VALUES:
                t.names[name] = Arg(t, name, value)
        t.entry = t.names.copy()
        if rest:
            for key, part in t.names[rest].parts.items():
                t.entry.setdefault(key, part)

    stores = staticmethod(stores)

    def iterations(self, frame, offset):
        trace = next((t for t in reversed(self.frames) if t.frame is frame), None)
        for start, stop, names in _iterations(frame.f_code):
            if start < offset < stop:
                cursor = None
                if trace:
                    cursor = next((x for x in trace.stack if type(x) is _Iteration
                                   and trace.table[x.offset][2] == start), None)
                if trace and trace.loop and trace.table[trace.loop.iterator.offset][2] == start:
                    cursor = trace.loop.iterator
                if cursor is not None and cursor.source is not None and type(cursor.source.value) is range:
                    continue
                yield names, cursor

    def item(self, loops):
        """Prefer the actual producer's row. Keys survive filtering and reordering."""
        parts, witnesses = [], []
        for frame, (names, cursor) in loops:
            values = frame.f_locals
            item = cursor.current if cursor is not None else None
            ordered = cursor is not None and type(cursor.source) is _Opaque and any(
                isinstance(arg, Live) and arg.value is sorted for arg in cursor.source.possible)
            keys, row = [], None
            if item is not None:
                keys = list(_keys(item))
                if keys:
                    parts.append(('item', tuple(keys)))
                    continue
            for name in names:
                value = values.get(name, MISSING)
                found = self.objects.get(id(value))
                if found and found[2] is not None:
                    if found[2] is False:
                        ordered = True
                    elif row and row != found[2]:
                        return None, ()
                    else:
                        row = found[2]
                elif type(value) is dict:
                    tag = value.get('id', value.get('key', MISSING))
                    if Identities.is_key(tag):
                        keys.append(tag)
                    else:
                        witnesses.append(Identity(value))
                elif not ordered and type(value) is not float and Identities.is_key(value):
                    keys.append(value)
                elif type(value) not in (int, float, tuple, bool, type(None)) and value is not MISSING:
                    witnesses.append(Identity(value))
            if row:
                parts.append(('store', row))
            elif keys:
                parts.append(('item', tuple(keys)))
            elif ordered:
                return None, ()
        return ((*parts, *witnesses), ()) if parts else ((), tuple(witnesses))

    def slots(self, owner, *, forget=False):
        slots = self.writes.get(id(owner))
        if slots is None:
            slots = self.writes[id(owner)] = _Writes(owner)
        if forget:
            # An opaque operation can introduce a new slot as well as replace an old one.
            slots.safe, slots.lost = None, True
            slots.labels.clear()
        elif slots.safe is None:
            # Every subsequent observed store checks only its own key.
            slots.safe = type(owner) is list or all(map(_plain_key, owner))
        return slots if slots.safe else None

    def forget(self, owner):
        self.slots(owner, forget=True)

    def stored(self, code, values, slot, origin=None, loop=None):
        """Link a tuple and its unpacked components to this execution's producing slot."""
        name, index = slot
        owner, key = values.get(name), values.get(index, MISSING)
        if type(owner) is not dict:
            return
        if not _plain_key(key) or not Identities.is_key(key):
            self.forget(owner)
            return
        if self.slots(owner) is None:
            return
        value = owner.get(key, MISSING)
        if type(value) is not tuple:
            if origin is not None:
                self.note(value, origin)
            return
        path = code.co_filename, code.co_qualname, name, key
        if loop:
            origin = (*loop, value)
        self.remember(value, origin, path)
        for i, item in enumerate(value):
            if type(item) is float:
                part = origin.parts[i] if type(origin) is Pack and i < len(origin.parts) else origin
                self.remember(item, part, path)

    def remember(self, value, origin, path=None):
        address = id(value)
        previous = self.objects.get(address)
        if previous is not None:
            if path is None:
                path = previous[2]
            elif previous[2] is not None and previous[2] != path:
                path = False  # A shared component proves neither item.
        self.objects[address] = value, origin, path

    def live(self, value):
        """The origin of an object seen again, or a constant."""
        found = self.objects.get(id(value))
        if found is None:
            # Locals holding a fresh result are looked at only now, when an unknown object turns up.
            for t in self.frames:
                if t.fresh:
                    for name, origin in t.fresh.items():
                        if t.names.get(name) is origin:
                            self.note(t.local(name), origin)
                    t.fresh.clear()
            found = self.objects.get(id(value))
        if found is not None and found[0] is value:
            if found[2] is False or found[1] is None:
                return Live(value)
            if type(found[1]) is not tuple:
                return found[1]
            loop, inputs, stored = found[1]
            # A tuple can contain a value used to compute that same row.
            self.remember(value, None)
            self.note(stored, loop.expand(inputs).pop())
            return self.live(value)
        return Live(value)

    def note(self, value, origin):
        """Follow a fresh object by identity. Constants and small integers are shared, so never those."""
        if type(origin) is Calc:
            if type(value) is float and value == origin.value:
                self.remember(value, origin)
        elif type(origin) is _List and type(value) is list:
            origin.value = value
            self.remember(value, origin)
        elif isinstance(origin, (_Stream, _View)):
            origin.value = value
            self.remember(value, origin)
        elif type(origin) is Pack:
            if origin.fresh and type(value) is tuple and len(value) == len(origin.parts):
                self.remember(value, origin)
                for item, part in zip(value, origin.parts):
                    if part is not None:
                        self.note(item, part)
        elif ((type(origin) is _Record and type(value) is origin.cls)
              or (type(origin) is Map and type(value) is dict and value.keys() == origin.parts.keys())):
            origin.value = value
            self.remember(value, origin)

    def settle(self, t, offset):
        pending, t.pending = t.pending, []
        for kind, *rest in pending:
            if kind == 'cache':
                target, cached, fresh = rest
                if offset == target and cached.root is not None:
                    # Only this slot would receive a changed result. Other aliases keep the old object.
                    kept = _Record(fresh.cls, (), fresh.parts)
                    kept.value = cached.value
                    self.objects[cached.keys] = cached.root.value, kept
            elif kind == 'unseen':
                self.escape(*rest)
            elif kind == 'store':
                self.stored(t.code, t.frame.f_locals, *rest)
            elif kind == 'iter':
                if offset == rest[0]:
                    iterator = t.stack[-1] if t.stack else None
                    entry = None
                    if type(iterator) is _Iteration:
                        entry = iterator.advance()
                    t.stack.append(entry)
                else:
                    # A short zip can consume from its earlier columns even on exhaustion.
                    iterator = t.pop()
                    if type(iterator) is _Iteration and isinstance(iterator.source, _Stream):
                        iterator.advance()
            elif kind == 'collect':
                t.sort = None
                t.stack[-1] = _collect(*rest)
            elif kind == 'sorted':
                target, = rest
                result, t.stack[-1] = t.stack[-1], Live(None)
                if type(result) is _List and not _lost(result):
                    target.parts[:] = result.parts
                else:
                    self.escape(target)
            elif kind == 'extend':
                target, rows, source = rest
                if _lost(source):
                    self.escape(target)
                else:
                    target.parts.extend(rows)
            elif kind == 'unpack':
                rows, inst, source = rest
                if rows is None or _lost(source):
                    t.stack.extend([_Lost(source)] * len(unpack(inst)))
                    continue
                parts = list(rows)
                for index in unpack(inst):
                    t.stack.append(_List(parts[index]) if type(index) is slice else
                                   parts[index] if -len(parts) <= index < len(parts) else None)
            elif kind == 'slot':
                owner, key, item = rest
                slots = self.slots(owner)
                if slots is None:
                    continue
                if type(owner) is list:
                    key %= len(owner)
                value = owner[key]
                if item is not None and item.value is MISSING:
                    self.note(value, item)
                slots.labels[key] = value, item
            elif kind == 'delete':
                target, key = rest
                if key is MISSING:
                    self.escape(target)
                else:
                    del target.parts[key]
            elif kind == 'write':
                target, key, item = rest
                if type(key) is int or type(target) is Map and key is not MISSING:
                    target.parts[key] = item
                elif type(key) is slice and (rows := _rows(self, item)) is not None:
                    target.parts[key] = list(rows)
                else:
                    self.escape(target, item)
            elif kind == 'mutate':
                function, target, args = rest
                if function is list.append:
                    target.parts.append(args[0])
                elif function is list.extend:
                    rows = _rows(self, args[0])
                    if rows is None:
                        self.escape(target, args[0])
                    else:
                        target.parts.extend(list(rows))
                elif function is list.remove:
                    # Matching values could require user comparisons.
                    self.escape(target)
                elif function is list.insert:
                    if args[0] is None or type(args[0].value) is not int:
                        self.escape(target)
                    else:
                        target.parts.insert(args[0].value, args[1])
                elif function is list.pop:
                    if args and (args[0] is None or type(args[0].value) is not int):
                        self.escape(target)
                    else:
                        t.stack[-1] = target.parts.pop(args[0].value if args else -1)
                else:
                    function(target.parts)
            elif kind == 'load':
                t.stack.append(self.load(t, rest[0]))
            else:
                owner, key, origin = rest
                if type(owner) is dict and (not _plain_key(key) or self.slots(owner) is None):
                    continue
                try:
                    self.note(owner[key], origin)
                except (LookupError, TypeError):
                    pass

    def load(self, t, name, *, reading=True):
        origin = t.names.get(name)
        if _lost(origin):
            # A scalar observed after a lost position is a measurement, never a write path.
            value = t.local(name)
            if type(value) not in _SCALARS:
                return _Lost(origin)
            observed = _Lost(origin)
            observed.value, observed.name = value, name
            return observed
        if origin is None or type(origin) in (_Opaque, _Nested):
            lost = origin
            value = t.local(name)
            if value is MISSING:
                return None
            origin = t.names[name] = self.live(value)
            if type(origin) is Live and type(lost) is _Opaque and type(value) is list:
                # An unobserved transformation cannot give a temporary a writable address.
                lost.value = value
                t.names[name] = lost
                return lost
            if type(origin) is Live and lost is not None:
                origin.links = (lost,)
            if origin.name is None:
                origin.name = name
        if type(origin) is _Partial and origin.value is MISSING:
            origin.value = t.local(name)
        elif isinstance(origin, (_Stream, _View, _List)) and origin.value is MISSING:
            self.note(t.local(name), origin)
        t.labels[id(origin)] = name
        if reading and t.reads is not None and t.code is self.view:
            t.note_read(origin, (name, origin is t.entry.get(name)))
        return origin

    def store(self, t, name, origin, inst):
        t.lines[name] = inst.positions.lineno
        origin = t.guarded(origin)
        t.names[name] = origin
        t.values = None
        if origin is not None:
            if origin.name is None:
                origin.name = name
            t.labels[id(origin)] = name
            kind = type(origin)
            if kind in (Map, _Record) or (kind is Pack and origin.fresh) or (kind is Calc and type(origin.value) is float):
                t.fresh[name] = origin

    def entry(self, base, key):
        """One element of a tuple or one entry of a plain dictionary, by the key this run used."""
        if _lost(base):
            return _Lost(base)
        if key is MISSING or base is None:
            return None
        if type(base) is _Deferred:
            base = self.live(base.value)
        if type(key) is slice:
            if isinstance(base, Pack):
                parts = base.parts[key]
                return _List(parts) if type(base) is _List else Pack(parts, False)
            if isinstance(base, Live) and type(base.value) in (list, tuple):
                parts = [self.entry(base, i) for i in range(len(base.value))[key]]
                return _List(parts) if type(base.value) is list else Pack(parts, False)
            return None
        if isinstance(base, Pack):
            if type(key) is int and -len(base.parts) <= key < len(base.parts):
                return base.parts[key]
            return None
        if type(base) is Map:
            part = base.parts.get(key)
            owner = base.value
            if owner is MISSING or part is None:
                return part
            value = owner.get(key, MISSING)
            return part if part.value is value or _same(part.value, value) else None
        if not isinstance(base, Live):
            return None
        owner = base.value
        if type(owner) in (list, dict):
            if not _plain_key(key):
                return None
            slots = self.slots(owner)
            if slots is None:
                return None
            if type(owner) is list and type(key) is int and -len(owner) <= key < 0:
                key += len(owner)
            stored = slots.labels.get(key)
            if stored is not None:
                try:
                    if owner[key] is stored[0] and stored[1] is not None:
                        return stored[1]
                except (LookupError, TypeError):
                    pass
                return _Lost(base)
            if slots.lost:
                return _Lost(base)
        if type(owner) in (dict, LiveDict):
            if key not in owner:
                return None
            found = self.live(owner[key])
            if type(found) is Live:
                found.root, found.keys, found.owner = base.root or base, (*base.keys, key), owner
                found.original = found.value
        elif type(owner) is _Located and type(key) is int and -len(owner) <= key < len(owner):
            found = Live(owner[key])
            found.root, found.indices = base, (key % len(owner),)
        elif type(owner) in (tuple, list) and type(key) is int and -len(owner) <= key < len(owner):
            found = self.live(owner[key])
            if type(base) is Arg and type(owner) is tuple:
                found = Arg(base.trace, base.key, owner[key])
                found.root, found.omitted = base.root or base, base.omitted
                found.indices = (*base.indices, key % len(owner))
                found.reached(base, key)
                return found
            if type(found) is Live and type(owner) is list:
                found.root, found.keys, found.owner = base, (key % len(owner),), owner
                found.original = found.value
            if type(found) is Live and type(owner) is tuple and base.owner is not None:
                found.root, found.keys, found.owner = base.root, base.keys, base.owner
                found.original, found.namespace = base.original, base.namespace
                found.indices = (*base.indices, key % len(owner))
        else:
            return None
        if type(found) is Live:
            found.reached(base, key)
        return found

    def pure(self, t, callee, args):
        """Keep every operand, including limits that only become active during an edit."""
        function = callee.value if isinstance(callee, Live) else None
        if any(arg is None or type(arg.value) not in _NUMBER for arg in args):
            return _Partial(args) if function is min or function is max else None
        if function is float and len(args) == 1:
            return args[0]
        if function is int or function is round:
            return _Partial(args)
        if type(function) is not BuiltinFunctionType:
            return None
        if (function is min or function is max) and len(args) > 1:
            return Calc(function.__name__, tuple(args), tuple(t.labels.get(id(arg)) for arg in args),
                        function(arg.value for arg in args))
        if function in MATH and len(args) == 1:
            try:
                value = function(args[0].value)
            except (ArithmeticError, ValueError):
                return None
            return Calc(function.__name__, (args[0],), (t.labels.get(id(args[0])),), value)
        return None
