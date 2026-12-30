"""Record the instructions a selected drawing runs. Each value keeps where it came from.

Recording starts with the code objects passed to `arm` and can follow helpers
as they run. `stop` releases the recording. For a new opcode, add a handler
in `_OPS` or describe its pops and pushes in `_EFFECTS` to retain possible
inputs. An unlisted opcode currently clears the tracked operand stack and
can lose dependencies.
"""
import math
import sys
from _collections import _tuplegetter
from copy import copy
from dis import Bytecode, opmap
from functools import lru_cache
from inspect import getattr_static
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

MISSING = object()
_NUMBER = (int, float)
_SYMBOLS = ('+', '-', '*', '/', '**')
# Pure C functions the calculation can follow: name -> slope at a value.
MATH = {
    math.cos: lambda v: -math.sin(v), math.sin: math.cos, math.sqrt: lambda v: .5 / math.sqrt(v),
    math.exp: math.exp, math.log: lambda v: 1 / v, abs: lambda v: 1. if v >= 0 else -1.,
}


class Origin:
    """`value` is what this run computed. `name` is the first local that held it."""
    __slots__ = ('links', 'name', 'value')

    def __init__(self, value):
        self.value, self.name = value, None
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
    __slots__ = ('parts',)

    def __init__(self, parts):
        Origin.__init__(self, MISSING)
        self.parts = parts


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
                 'stack', 'table', 'values', 'version')

    def __init__(self, recording, frame, code):
        self.recording, self.frame, self.code = recording, frame, code
        self.values, self.fresh = None, {}
        self.function = None
        self.version = literals.layout(code)
        self.table, self.handlers = _table(self.version.base if self.version else code)
        self.globals = frame.f_globals
        self.loop = None
        self.lines = {}
        self.stack, self.names, self.labels = [], {}, {}
        self.conditions, self.guards = {}, []
        self.reads = {} if code is recording.view and recording.site is None else None
        self.entry = {}
        self.call, self.kw, self.pending = None, (), []
        self.result, self.done, self.caller, self.direct = None, False, None, False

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
    value, p = inst.argval, inst.positions
    if t.version:
        value = t.code.co_consts[t.version.slots.get(inst.offset, inst.arg)]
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


def _load_pair(self, t, inst):
    for name in inst.argval:
        t.stack.append(self.load(t, name))


def _load_clear(self, t, inst):
    t.stack.append(t.names.get(inst.argval))
    t.names[inst.argval] = None
    t.values = None


def _store_fast(self, t, inst):
    self.store(t, inst.argval, t.pop(), inst)


def _store_pair(self, t, inst):
    for name in inst.argval:
        self.store(t, name, t.pop(), inst)


def _store_load(self, t, inst):
    self.store(t, inst.argval[0], t.pop(), inst)
    # The fused load sees the new locals, including any just-unpacked dictionary row.
    t.pending.append(('load', inst.argval[1]))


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
        return held if type(held) in _VALUES or _namedtuple(type(held)) else MISSING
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
    if inst.argval in ('get', 'items', 'keys') and (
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
    elif inst.argval == 'append' and isinstance(base, Live) and type(base.value) is list:
        origin = Live(list.append)
        origin.bound = base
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
        t.stack.append(_binary(symbol, a, b, t.labels))


def _binary(symbol, a, b, labels):
    if (a is None or b is None or symbol not in _SYMBOLS
            or type(a.value) not in _NUMBER or type(b.value) not in _NUMBER):
        return _Partial((a, b))
    try:
        x, y = a.value, b.value
        value = x + y if symbol == '+' else x - y if symbol == '-' else x * y if symbol == '*' \
            else x / y if symbol == '/' else x ** y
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


def _build_tuple(self, t, inst):
    t.stack.append(Pack(t.take(inst.arg), True))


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
            target.parts.clear()
        else:
            target.parts[key] = value


def _starred(self, t, inst):
    last = t.pop()
    t.pop()
    t.stack.append(_Tail((last,), False))


def _merge(self, t, inst):
    source = t.pop()
    dest = t.stack[-inst.arg]
    if type(dest) is Map and type(source) is Map:
        dest.parts.update(source.parts)
    elif type(dest) is Map and isinstance(source, Live) and type(source.value) is dict:
        dest.parts.update((key, self.entry(source, key)) for key in source.value)
    else:
        t.stack[-inst.arg] = None


def _call_ex(self, t, inst):
    kw = t.pop() if inst.arg & 1 else Map({})
    args, callee = t.pop(), t.pop()
    t.pop()
    if isinstance(args, Live) and type(args.value) is tuple:
        args = Pack([self.entry(args, i) for i in range(len(args.value))], False)
    if type(args) is Pack and type(kw) is Map:
        _invoke(self, t, inst, callee, args.parts, kw.parts)
    else:
        t.stack.append(_Opaque(callee, args, kw))


def _subscript(self, t, inst):
    index, base = t.pop(), t.pop()
    found = _indexed(self, base, index)
    t.stack.append(found if found is not None else _Opaque(base, index))


def _indexed(self, base, index, default=MISSING):
    key = _constant_key(index)
    if key is MISSING:
        return None
    if default is not MISSING:
        # Repeating a lookup must never call a user key's comparison.
        owner = base.value
        if type(owner) is dict and any(not Identities.is_key(k) for k in owner):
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
    if key.opname == 'LOAD_FAST_LOAD_FAST':
        return key.argval
    if owner.opname in ('LOAD_FAST', 'LOAD_DEREF') and key.opname in ('LOAD_FAST', 'LOAD_DEREF'):
        return owner.argval, key.argval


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
    if type(value) in (Calc, Pack) or self.site is not None:
        slot = stores(t.code).get(t.table[inst.offset][2])
        if slot and (type(base) is Map or isinstance(base, Live) and type(base.value) is dict):
            t.pending.append(('store', slot, value if type(value) in (Calc, Pack) else None))
        elif type(value) in (Calc, Pack) and key is not MISSING and isinstance(base, Live) and type(base.value) in (dict, list):
            t.pending.append(('item', base.value, key, value))
    if type(base) is Map:
        if key is MISSING:
            base.parts.clear()
        else:
            base.parts[key] = value


def _unpack(self, t, inst):
    base = t.pop()
    for i in reversed(range(inst.arg)):
        part = self.entry(base, i)
        t.stack.append(part if part is not None else _Opaque(base))


def _copy(self, t, inst):
    stack = t.stack
    if len(stack) < inst.arg:
        stack[:0] = [None] * (inst.arg - len(stack))
    stack.append(stack[-inst.arg])


def _swap(self, t, inst):
    stack = t.stack
    if len(stack) < inst.arg:
        stack[:0] = [None] * (inst.arg - len(stack))
    stack[-1], stack[-inst.arg] = stack[-inst.arg], stack[-1]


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
    callee = b if b is not None else a
    split = len(args) - len(kw)
    return callee, args[:split], dict(zip(kw, args[split:]))


def _call(self, t, inst):
    _invoke(self, t, inst, *_arguments(t, inst))


def _invoke(self, t, inst, callee, args, kw):
    t.call = inst.offset, callee, args, kw
    if (isinstance(callee, Live) and callee.value is list.append and callee.bound is not None
            and len(args) == 1 and type(args[0]) in (Calc, Pack)):
        t.pending.append(('item', callee.bound.value, -1, args[0]))
    source = _iterable(callee, args, kw)
    if source is not None:
        t.stack.append(source)
        return
    function = callee.value if isinstance(callee, Live) else None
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
    if (type(function) is FunctionType and not hasattr(function, '__gui_definition__')
            and function.__module__ not in (__name__, 'meltygui.model.derivatives_model')):
        self.helper(dispatch.code(function))
    result = None if kw else self.pure(t, callee, args)
    t.stack.append(result if result is not None else _Opaque(callee, *args, *kw.values()))


def _compare(self, t, inst):
    # The interpreter decides the comparison. Keep text and switches without repeating it.
    right, left = t.pop(), t.pop()
    t.stack.append(_Partial((left, right)))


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
    if depth and t.stack[-1] is condition and t.table[following][1].opname == 'POP_TOP':
        depth -= 1
    t.guards.append(_Guard(inst.offset, _joins(t.version.base if t.version else t.code)[inst.offset], depth, condition))
    parts = condition.operands if type(condition) is _Partial else (condition,)
    choices = tuple(p for p in parts if p is not None and type(p.value) in (bool, str))
    if choices:
        t.conditions[inst.offset] = choices


def _iterable(callee, args, kw):
    """Origins shared by the full recording and the picker. Never invoke a factory."""
    function = callee.value if isinstance(callee, Live) else None
    if ((function is dict.items or function is dict.keys) and not (args or kw)
            and callee.root is not None and type(callee.root.value) is dict):
        return _Items(callee.root, function is dict.items)
    if len(args) == 1 and (function is iter or function is list or function is tuple or function is reversed):
        source = args[0]
        if type(source) in (_Items, _Columns):
            return source
        if isinstance(source, Live) and type(source.value) is dict:
            return _Items(source, False)
    if function is zip:
        return _Columns(args, _range_column(args))
    if function is enumerate and args:
        start = args[1] if len(args) > 1 else kw.get('start', MISSING)
        first = 0 if start is MISSING else getattr(start, 'value', None)
        return _Columns((None, args[0]), (0, first, 1) if type(first) is int else None)


def _range_column(columns):
    """A range in zip supplies a row number just like the counter in enumerate."""
    for index, column in enumerate(columns):
        if isinstance(column, Live) and type(column.value) is range:
            return index, column.value.start, column.value.step
        if type(column) is _Opaque and column.possible:
            function, *args = column.possible
            if isinstance(function, Live) and function.value is range and args:
                start = 0 if len(args) == 1 else getattr(args[0], 'value', None)
                step = 1 if len(args) < 3 else getattr(args[2], 'value', None)
                if type(start) is int and type(step) is int and step:
                    return index, start, step


class _Items(Origin):
    """A plain dictionary exposes exactly the same slots through items() and indexing."""
    __slots__ = ('mapping', 'pairs')

    def __init__(self, mapping, pairs):
        super().__init__(MISSING)
        self.mapping, self.pairs, self.links = mapping, pairs, (mapping,)

    def entry(self, recorder, key):
        if Identities.is_key(key):
            return Pack((Live(key), recorder.entry(self.mapping, key)), False) if self.pairs else Live(key)


class _Columns(Origin):
    """Parallel iterables contribute independent origins. Never run a user iterator."""
    __slots__ = ('counter', 'sources')

    def __init__(self, sources, counter):
        super().__init__(MISSING)
        self.sources = self.links = tuple(sources)
        self.counter = counter


_DICT_ITEMS = type({}.items())
_DICT_KEYS = type({}.keys())


def _entry_keys(source, path=()):
    """Paths to dictionary keys in one result, including a view saved in a local."""
    if type(source) is _Columns:
        for i, column in enumerate(source.sources):
            yield from _entry_keys(column, (*path, i))
    elif type(source) is _Items:
        yield (*path, 0) if source.pairs else path
    elif isinstance(source, Live):
        if type(source.value) is _DICT_ITEMS:
            yield (*path, 0)
        elif type(source.value) in (dict, _DICT_KEYS):
            yield path


class _Iteration(Origin):
    """Track the index of a plain sequence without advancing the user's iterator."""

    __slots__ = ('index', 'offset', 'source')

    def __init__(self, source, offset):
        super().__init__(MISSING)
        self.source, self.index, self.offset = source, 0, offset
        self.links = (source,)

    def entry(self, recorder, index):
        source = self.source
        if source is None or type(source.value) not in (tuple, list):
            return None
        item = recorder.entry(source, index)
        if type(item) is Live and isinstance(source, Live):
            item.links = (source,)
        return item


def _get_iter(self, t, inst):
    t.stack.append(_Iteration(t.pop(), inst.offset))


def _for_iter(self, t, inst):
    t.pending.append(('iter', t.table[inst.offset][2]))


def _return_value(self, t, inst):
    t.result, t.done = t.guarded(t.pop()), True


def _return_const(self, t, inst):
    _load_const(self, t, inst)
    t.result, t.done = t.guarded(t.pop()), True


_OPS = {
    'LOAD_CONST': _load_const, 'LOAD_FAST': _load_fast, 'LOAD_FAST_CHECK': _load_fast, 'LOAD_DEREF': _load_fast,
    'LOAD_NAME': _load_fast, 'LOAD_FAST_LOAD_FAST': _load_pair, 'LOAD_FAST_AND_CLEAR': _load_clear,
    'STORE_FAST': _store_fast, 'STORE_DEREF': _store_fast, 'STORE_NAME': _store_fast,
    'STORE_FAST_STORE_FAST': _store_pair, 'STORE_FAST_LOAD_FAST': _store_load, 'DELETE_FAST': _delete_fast,
    'LOAD_GLOBAL': _load_global, 'LOAD_ATTR': _load_attr, 'BINARY_OP': _binary_op, 'UNARY_NEGATIVE': _negative,
    'BUILD_TUPLE': _build_tuple, 'BUILD_MAP': _build_map, 'BUILD_CONST_KEY_MAP': _build_const_key_map,
    'BINARY_SUBSCR': _subscript, 'STORE_SUBSCR': _store_subscript, 'UNPACK_SEQUENCE': _unpack,
    'COPY': _copy, 'SWAP': _swap, 'KW_NAMES': _kw_names, 'CALL': _call, 'CALL_KW': _call,
    'GET_ITER': _get_iter, 'FOR_ITER': _for_iter, 'RETURN_VALUE': _return_value, 'RETURN_CONST': _return_const,
    'MAP_ADD': _map_add, 'CALL_FUNCTION_EX': _call_ex, 'DICT_MERGE': _merge, 'DICT_UPDATE': _merge,
    'COMPARE_OP': _compare, 'IS_OP': _compare, 'CONTAINS_OP': _compare,
    'POP_JUMP_IF_TRUE': _condition, 'POP_JUMP_IF_FALSE': _condition,
    'POP_JUMP_IF_NONE': _condition, 'POP_JUMP_IF_NOT_NONE': _condition,
    'UNARY_NOT': _formatted, 'FORMAT_VALUE': _formatted, 'FORMAT_SIMPLE': _formatted,
    'FORMAT_WITH_SPEC': _formatted, 'BUILD_STRING': _build_string,
}
# Exact (pops, pushes) of opcodes that carry no origin. A callable takes the argument.
_EFFECTS = {
    'RESUME': (0, 0), 'NOP': (0, 0), 'EXTENDED_ARG': (0, 0), 'MAKE_CELL': (0, 0), 'COPY_FREE_VARS': (0, 0),
    'JUMP_FORWARD': (0, 0), 'JUMP_BACKWARD': (0, 0), 'JUMP_BACKWARD_NO_INTERRUPT': (0, 0),
    'PUSH_NULL': (0, 1), 'POP_TOP': (1, 0), 'END_FOR': (2, 0), 'GET_LEN': (0, 1),
    'UNARY_INVERT': (1, 1), 'TO_BOOL': (0, 0), 'BINARY_SLICE': (3, 1), 'STORE_SLICE': (4, 0), 'DELETE_SUBSCR': (2, 0),
    'STORE_ATTR': (2, 0), 'DELETE_ATTR': (1, 0), 'STORE_GLOBAL': (1, 0), 'LIST_APPEND': (1, 0), 'SET_ADD': (1, 0),
    'LIST_EXTEND': (1, 0), 'SET_UPDATE': (1, 0),
    'LIST_TO_TUPLE': (1, 1), 'CALL_INTRINSIC_1': (1, 1), 'CALL_INTRINSIC_2': (2, 1), 'BEFORE_WITH': (1, 2),
    'LOAD_BUILD_CLASS': (0, 1), 'CONVERT_VALUE': (0, 0),
    'BUILD_LIST': lambda n: (n, 1), 'BUILD_SET': lambda n: (n, 1), 'BUILD_SLICE': lambda n: (n, 1),
    'UNPACK_EX': lambda n: (1, (n & 0xff) + (n >> 8) + 1),
    'MAKE_FUNCTION': (lambda flags: (1 + flags.bit_count(), 1)) if sys.version_info < (3, 13) else (1, 1),
    'SET_FUNCTION_ATTRIBUTE': (2, 1),
}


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
        handler = _OPS.get(inst.opname)
        if handler is None:
            handler = _EFFECTS.get(inst.opname)
            if callable(handler):
                handler = handler(inst.arg)
        table[inst.offset] = handler, inst, following.offset if following else -1
    for i, inst in enumerate(rows):
        if inst.opname == 'COMPARE_OP' and _cache_guard(rows[i-3:i+5]):
            jump = rows[i+1]
            table[inst.offset] = (0, 0), inst, jump.offset
            table[jump.offset] = _cache, jump, rows[i+2].offset
        elif inst.argrepr == 'INTRINSIC_LIST_TO_TUPLE' and rows[i-1].opname == 'LIST_APPEND':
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
        elif handler not in (_load_global, _load_const, _binary_op, _negative, _call, _build_tuple):
            return False
    return True


def assigned(step):
    """Local names written by one instruction, including CPython's fused stores."""
    op, inst, _ = step
    if op is _store_fast:
        return (inst.argval,)
    if op is _store_pair:
        return inst.argval
    return inst.argval[:1] if op is _store_load else ()


def _targets(steps):
    """Paths within one iterator result, including nested unpacking and fused local stores."""
    pending = [()]
    for index, step in enumerate(steps):
        op, inst, _ = step
        if op is _unpack or inst.opname == 'UNPACK_EX':
            size = inst.arg if op is _unpack else (inst.arg & 255) + (inst.arg >> 8) + 1
            parent = pending.pop()
            pending.extend((*parent, i) for i in reversed(range(size)))
        elif names := assigned(step):
            for name in names:
                yield pending.pop(), name, index + 1
                if not pending:
                    return
        elif inst.opname != 'EXTENDED_ARG':
            return


@lru_cache(maxsize=256)
def _stores_for_row(code, offset):
    rows = list(_table(code)[0].values())
    start = next(i for i, (_, inst, _) in enumerate(rows) if inst.offset == offset)
    targets = tuple(_targets(rows[start:]))
    if targets:
        # Repeated targets such as _, (_, gain) expose only their last store.
        last = {name: path for path, name, _ in targets}
        return rows[start + targets[-1][2] - 1][2], last


def _bind_row(recorder, trace, iterator, targets):
    """Use the keys Python actually stored, even after next() on a saved iterator."""
    values = {path: trace.local(name) for name, path in targets.items()}

    def read(column, path, packed=MISSING, position=None):
        value = values.get(path, packed)
        if type(column) is _Columns:
            # A saved iterator may already have advanced. Only use its actual counter.
            if column.name is not None:
                position = None
            if column.counter:
                index, start, step = column.counter
                counter = value[index] if type(value) is tuple else values.get((*path, index))
                if type(counter) is int:
                    position = (counter - start) // step
            return Pack(tuple(read(part, (*path, i), value[i] if type(value) is tuple else MISSING, position)
                              for i, part in enumerate(column.sources)), False)
        if isinstance(column, Live) and type(column.value) in (tuple, list) and position is not None and position >= 0:
            item = recorder.entry(column, position)
            if item is not None and (value is MISSING or item.value is value):
                return item
        if type(column) is _Items and column.pairs:
            if value is MISSING:
                return column.entry(recorder, values.get((*path, 0), MISSING))
            if type(value) is tuple and len(value) == 2:
                pair = column.entry(recorder, value[0])
                # A materialized pair can predate a change to the dictionary.
                if pair is not None and pair.value is not MISSING and pair.value[1] is value[1]:
                    return pair
        return recorder.live(value) if value is not MISSING else None

    row = read(iterator.source, (), position=iterator.index - 1)
    for name, path in targets.items():
        item = row
        for index in path:
            item = recorder.entry(item, index)
        if item is not None and (type(item) is Pack or item.value is values[path]):
            trace.names[name] = item


def _header(rows, end):
    """Keep the iterator expression and the local assignments it reads, in execution order."""
    blocks, needed = [], set()
    for i in range(end - 1, -1, -1):
        op, inst, _ = rows[i]
        if end is not None:
            if op is _for_iter or inst.opname.startswith('STORE_') or inst.opname == 'POP_TOP':
                blocks.append(rows[i+1:end])
                end = None
            else:
                if op is _load_fast:
                    needed.add(inst.argval)
                elif op is _load_pair:
                    needed.update(inst.argval)
                continue
        if not needed or op is _for_iter:
            break
        if op is _store_fast and inst.argval in needed:
            needed.remove(inst.argval)
            if i and rows[i-1][0] in (_call, _load_fast):
                end = i + 1
    if end is not None:
        blocks.append(rows[:end])
    return tuple(step for block in reversed(blocks) for step in block)


@lru_cache(maxsize=512)
def _iterations(code, offset):
    """The locals carrying data at a repeated use. Ignore synthetic positions."""
    rows = list(_table(code)[0].values())
    result = []
    for i, (op, inst, _) in enumerate(rows):
        if op is not _for_iter or not inst.offset < offset < inst.argval:
            continue
        header = _header(rows, i)
        functions = {load.argval for op, load, _ in header
                     if op is _load_global or load.opname in ('LOAD_DEREF', 'LOAD_NAME')}
        methods = {load.argval for op, load, _ in header if op is _load_attr}
        targets = tuple(_targets(rows[i+1:]))
        names = tuple(name for path, name, _ in targets
                      if 'enumerate' not in functions or not path or path[0] != 0)
        ordered = bool(functions & {'sorted', 'reversed'} or 'values' in methods)
        result.append((targets, names, ordered, 'values' in methods, 'range' in functions, header))
    return result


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
        if not item or body[-4][0] is not _build_tuple:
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
        loop = _Loop(t, end, spec, _Iteration(t.pop(), inst.offset))
        if recorder.site and loop.valid():
            t.loop = loop
        else:
            # Restore disabled offsets when an operand or the selected call changed.
            t.stack.append(loop.iterator)
            sys.monitoring.set_local_events(_slot, t.code, 0)
            sys.monitoring.set_local_events(_slot, t.code, sys.monitoring.events.INSTRUCTION)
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
        if type(self.iterator.source) is _Columns:
            return False
        if self.item:
            target = self.item[0]
            if type(self.t.local(target)) is not dict or type(self.names.get(target)) is Map:
                return False
        elif self.t.code is not self.t.recording.site[0] or self.draw[-1][1].offset != self.t.recording.site[1]:
            return False
        return all(type(v) in _SCALARS or type(v) is BuiltinFunctionType and v in MATH
                   for v in self.globals.values())

    def checkpoint(self):
        self.iterator.index += 1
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
        if type(self.iterator.source) is _Items:
            entry = self.iterator.source.entry(recorder, inputs[0] if self.iterator.source.pairs else inputs)
        else:
            entry = self.iterator.entry(recorder, index) if index is not None else None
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
_slot = None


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


class Recording:
    def __init__(self):
        self.codes, self.frames = (), []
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
        self.objects = {}  # Hold fresh objects until the next outermost call.
        self.thread = self.site = self.view = None
        self.events = 0

    def capture(self, function, args, inputs, *, kwargs=None, bind=None):
        """Run the real call once. Bind its result now or keep a segment for a later consumer."""
        target = function.__func__ if type(function) is MethodType else function
        if type(target) is not FunctionType:
            return function(*args, **(kwargs or {})), None
        self.view = dispatch.code(target)
        self.inputs, self.function = inputs, target
        kwargs = kwargs or {}
        self.completed = []
        if bind is not None:
            count = min(self.view.co_argcount, len(args) + (target is not function))
            self.supplied = set(self.view.co_varnames[:count]).union(kwargs)
        try:
            if not self.arm((self.view,)):
                return function(*args, **kwargs), None
            value = function(*args, **kwargs)
            root = self.frames[0] if self.frames else None
            if root and root.code is self.view and root.done:
                if bind is not None:
                    return value, bind(root, value)
                calls = tuple((t.code, t.entry, t.result) for t in (root, *reversed(self.completed)))
                return value, Segment(inputs, root.result, calls)
            return value, None
        finally:
            # Only literal locations and parameter ownership survive the call.
            for trace in (*self.frames, *self.completed):
                trace.frame = trace.caller = trace.call = trace.loop = trace.reads = trace.values = None
                trace.names.clear()
                trace.stack.clear()
                trace.fresh.clear()
            self.completed = self.supplied = self.inputs = self.function = None
            self.stop()

    def helper(self, code, *, plain=True):
        if id(code) not in self.watching and self.arm((code,)) and plain:
            self.helpers.add(id(code))

    def arm(self, codes):
        """Record these code objects from their next call on. Returns False without sys.monitoring."""
        global _slot
        monitor = getattr(sys, 'monitoring', None)
        if monitor is None:
            return False
        if _slot is None:
            slot = next((i for i in (3, 4) if monitor.get_tool(i) is None), None)
            if slot is None:
                return False
            monitor.use_tool_id(slot, 'MeltyGUI origins')
            monitor.register_callback(slot, monitor.events.INSTRUCTION, _dispatch)
            _slot = slot
            dispatch.trace_target = _replacement
        self.thread = get_ident()
        for code in codes:
            if entry := dispatch.record_at(code):
                code = entry.original.__code__
            owners = _active.setdefault(id(code), [])
            if self not in owners:
                if owners:  # Another inspector may have disabled some offsets.
                    monitor.set_local_events(_slot, code, 0)
                owners.append(self)
                self.watching[id(code)] = code
                monitor.set_local_events(_slot, code, monitor.events.INSTRUCTION)
        return True

    def pause(self, *, keep_items=False):
        """Release arithmetic tracing. The picker may still need this pass's stored items."""
        global _slot
        if not keep_items:
            self.objects.clear()
        if not self.watching:
            return
        monitor = sys.monitoring
        if self.frames:
            self.codes = tuple(self.watching.values())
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
        self.frames.clear()
        if not _active:
            monitor.register_callback(_slot, monitor.events.INSTRUCTION, None)
            monitor.free_tool_id(_slot)
            _slot = None
            dispatch.trace_target = None

    def stop(self):
        self.pause()
        self.codes = ()

    def instruction(self, t, offset):
        if t.loop:
            t.loop.expose(True)
        stack = t.stack
        if t.pending:
            self.settle(t, offset)
        while t.guards:
            guard = t.guards[-1]
            if guard.start < offset < guard.end:
                break
            # A conditional expression leaves its chosen arm on the stack at the join.
            if len(stack) > guard.depth and stack[-1] is not guard.condition:
                stack[-1] = t.guarded(stack[-1])
            t.guards.pop()
        if offset in t.handlers:
            stack.clear()
        t.call = None
        handler, inst, _ = t.table.get(offset, _UNKNOWN)
        if handler is None:
            stack.clear()
        elif type(handler) is tuple:
            pops, pushes = handler
            if pops and pushes:
                stack.extend([_Opaque(*t.take(pops))] * pushes)
            elif pops:
                del stack[max(0, len(stack) - pops):]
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
        t = Trace(self, frame, code)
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
                given.update(zip(names, positional))
                given.update((k, keywords[k]) for k in positional_names + keywords_only if k in keywords)
                if extra:
                    t.names[extra] = Pack(positional[len(names):], False)
                if rest:
                    t.names[rest] = Map({k: v for k, v in keywords.items() if k not in positional_names + keywords_only})
        if self.inputs is not None and not self.frames and code is self.view:
            t.function = self.function
            given.update(zip(names, self.inputs))
        for name in names + keywords_only:
            value = values.get(name, MISSING)
            origin = given.get(name)
            if isinstance(origin, Vector) and type(value) is type(origin.prototype) and origin.value == tuple(value):
                t.names[name] = origin
                continue
            if type(origin) is _Partial and origin.value is MISSING:
                origin.value = value
            if origin is not None and origin.value is MISSING and type(origin) in (Pack, Map):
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
        for targets, names, ordered, values_only, positional, header in _iterations(frame.f_code, offset):
            keys = []
            source = self.iterator_source(frame, header) if not values_only and header else None
            for key in _entry_keys(source):
                for path, name, _ in targets:
                    if key[:len(path)] == path:
                        keys.append((name, key[len(path):]))
                    elif path[:len(key)] == key:
                        # The dictionary key itself was unpacked.
                        keys.append((name, ()))
            if keys or not positional:
                yield names, ordered, values_only, keys

    def iterator_source(self, frame, header):
        """Read the running iterator. The initial pick has no arithmetic trace yet."""
        offset = header[-1][1].offset
        for trace in reversed(self.frames):
            if trace.frame is frame:
                if trace.loop and trace.loop.iterator.offset == offset:
                    return trace.loop.iterator.source
                for item in trace.stack:
                    if type(item) is _Iteration and item.offset == offset:
                        return item.source
                break

        trace = Trace(self, frame, frame.f_code)
        for op, inst, _ in header[:-1]:
            if op is _call:
                trace.stack.append(_iterable(*_arguments(trace, inst)))
            elif op in (_load_fast, _load_pair, _load_global, _load_attr, _load_const, _kw_names, _store_fast):
                op(self, trace, inst)
            elif op is _subscript:
                index, base = trace.pop(), trace.pop()
                mapping = isinstance(base, Live) and type(base.value) is dict
                trace.stack.append(_indexed(self, base, index, None) if mapping else None)
            elif type(op) is tuple:
                self.instruction(trace, inst.offset)
            else:
                trace.stack.clear()
        return trace.pop()

    def item(self, loops):
        """One key per enclosing iteration. A stored row survives unpacking and sorting."""
        parts, witnesses = [], []
        for frame, (names, ordered, values_only, entries) in loops:
            values = frame.f_locals
            if entries:
                keys = []
                for name, path in entries:
                    key = values.get(name, MISSING)
                    for index in path:
                        key = key[index] if type(key) is tuple and index < len(key) else MISSING
                    if not Identities.is_key(key):
                        return None, ()
                    keys.append(key)
                parts.append(('item', tuple(keys)))
                continue
            keys, row = [], None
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
                elif not values_only and type(value) is not float and Identities.is_key(value):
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

    def stored(self, code, values, slot, origin=None, loop=None):
        """Link a tuple and its unpacked components to this execution's producing slot."""
        name, index = slot
        owner, key = values.get(name), values.get(index, MISSING)
        if type(owner) is not dict or not Identities.is_key(key):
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
            elif kind == 'store':
                self.stored(t.code, t.frame.f_locals, *rest)
            elif kind == 'iter':
                if offset == rest[0]:
                    iterator = t.stack[-1] if t.stack else None
                    entry = None
                    if isinstance(iterator, _Iteration):
                        source = iterator.source
                        if type(source) is _Columns or (type(source) is _Items and source.pairs):
                            if plan := _stores_for_row(t.code, offset):
                                t.pending.append(('row', *plan, iterator))
                        else:
                            entry = iterator.entry(self, iterator.index)
                        iterator.index += 1
                    t.stack.append(entry)
                else:
                    t.pop()
            elif kind == 'row':
                after, targets, iterator = rest
                if offset == after:
                    _bind_row(self, t, iterator, targets)
                elif offset < after:
                    t.pending.append((kind, *rest))
            elif kind == 'load':
                t.stack.append(self.load(t, rest[0]))
            else:
                owner, key, origin = rest
                try:
                    self.note(owner[key], origin)
                except (LookupError, TypeError):
                    pass

    def load(self, t, name, *, reading=True):
        origin = t.names.get(name)
        if origin is None or type(origin) is _Opaque:
            lost = origin
            value = t.local(name)
            if value is MISSING:
                return None
            origin = t.names[name] = self.live(value)
            if type(origin) is Live and lost is not None:
                origin.links = (lost,)
            if origin.name is None:
                origin.name = name
        if type(origin) is _Partial and origin.value is MISSING:
            origin.value = t.local(name)
        elif (type(origin) in (_Items, _Columns) and type(value := t.local(name)) in (tuple, list)
              and origin.value is not value):
            # Materialized rows support indexing as well as iteration.
            origin = t.names[name] = copy(origin)
            origin.value = value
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
        if key is MISSING or base is None:
            return None
        if type(base) in (_Items, _Columns) and type(base.value) in (tuple, list):
            base = Live(base.value)
        if type(base) in (Pack, Vector):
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
