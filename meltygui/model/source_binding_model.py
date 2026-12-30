"""Scalar Source references and editable selections. See docs/SOURCE_BINDINGS.md."""
import math
import re
import sys
import weakref
from bisect import bisect_left
from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import field as data_field
from functools import lru_cache
from importlib.util import resolve_name
from inspect import getattr_static
from operator import getitem
from types import CodeType, MemberDescriptorType, ModuleType, SimpleNamespace
from weakref import WeakSet, WeakValueDictionary

from meltygui.core.rendering.keyed import FROZEN_SEQUENCE
from meltygui.model.live_dict_model import LiveDict
from meltygui.model.source_expression_model import (
    Deepest,
    Expression,
    _Observed,
    _solve_components,
)
from meltygui.model.source_file_model import File, opened
from meltygui.model.source_model import Source
from meltygui.model.tree_model import keys_of, spell

_SCALARS = (int, float, bool, str)
_VALUES = (*_SCALARS, tuple)


def _scalar(value):
    return value if type(value) in (bool, str) else _number(value)


def _target(old, value):
    if type(old) in (bool, str):
        if type(value) is not type(old):
            raise ValueError(f'Expected a {type(old).__name__} value')
        return value
    return _number(value)


def _number(value):
    if type(value) not in (float, int) or not math.isfinite(value):
        raise ValueError('Expected a finite Python number')
    return value


def field(document, path):
    """Reuse the native tree's value and the range that a tree edit would replace."""
    *parents, key = path if isinstance(path, tuple) else (path,)
    branch = document.tree
    sites = _sites(branch.tree.source)
    sites.refresh()
    for name in parents:
        branch = _branch(branch, name)
    return _field(sites, branch, key)


def _key(branch, key):
    if type(key) is int and key < 0 and branch.kind == 'tuple':
        key += len(branch)
    return key


def _branch(branch, key):
    """Keep the tree's per-element spans without changing its public tuple values."""
    key = _key(branch, key)
    value = branch[key]
    if type(value) is tuple:
        return branch.kids[key]
    return value


def _shape(branch):
    lengths = []
    while branch is not None:
        if branch.kind == 'tuple':
            lengths.append(len(branch))
        branch = branch.parent
    return tuple(lengths)


def _field(sites, branch, key):
    key = _key(branch, key)
    if type(branch[key]) is tuple:
        inner = branch.kids[key]
        return _Tuple((_field(sites, inner, i) for i in range(len(inner))), (branch, key))
    low, high, value = _location(branch, key)
    return sites.bind(low, high, value, (branch, key, branch.kind, _shape(branch)))


def _location(branch, key):
    tree = branch.tree
    _, low, high = tree.spot(branch, key)
    value = _scalar(branch[key])
    if tree.version != tree.source.head:
        value = _literal_text(tree.source.native.slice(low, high))
    return low, high, value


def _unique(branch, key):
    while branch is not None:
        if branch.kind in ('module', 'class', 'locals', 'block') and ('#' in key or f'{key}#1' in branch):
            return False
        branch, key = branch.parent, branch.key
    return True


def _scope(document, line):
    if line is None:
        return 0, document.native.lines - 1, -1
    defs = document.defs
    index = bisect_left(defs, line, key=lambda row: row[2])
    if index == len(defs) or defs[index][2] != line:
        raise ValueError('The caller moved')
    return line, defs[index][3], index


@lru_cache(maxsize=128)
def _unpack_line(document, version, line, name):
    first, last, index = _scope(document, line)
    row, = (at for at, _, key, kind, scope in document.bindings(first, last)
            if scope == index and key == name and kind == 'assign')
    return row


@lru_cache(maxsize=128)
def _arguments(document, version, line, name):
    """Argument offsets in the current text, including calls inside return statements."""
    native = document.native
    first, last, _ = _scope(document, line)

    # A literal edit can move later arguments. Read offsets from the current statement text.
    lines = {row for row, _, callee, *_ in document.calls(first, last) if callee == name}
    prefix = 'def _():\n    '
    found = []
    for start, end in document.statements(first, last):
        if lines.isdisjoint(range(start, end + 1)):
            continue
        offset = native.start(start)
        text = prefix + native.slice(offset, native.start(end + 1))
        raw = text.encode()
        for _, _, _, callee, args, _ in Source._layout(text, partial=True)[2]:
            if callee == name:
                found.append({kw or i: (offset + len(raw[:lo].decode()) - len(prefix), raw[lo:hi].decode())
                              for i, (kw, lo, hi) in enumerate(args)})
    return found


@lru_cache(maxsize=128)
def _literal_text(token):
    if token in ('True', 'False'):
        return token == 'True'
    if token.lstrip('rRuU').startswith(("'", '"')):
        # Decode escapes with the same parser that reads named assignments.
        return _scalar(Source('value = ' + token)['value'])
    if token.startswith(('+', '-')):
        token = token[0] + token[1:].lstrip()
    try:
        value = int(token, 0)
    except ValueError:
        value = float(token)
    return _number(value)


def _source_span(document, start, end, *, numeric=False):
    """Convert CPython's one-based lines and UTF-8 byte columns to Source offsets."""
    (line, low), (last, high) = start, end
    native = document.native
    rows = native.texts(line - 1, last - line + 1)
    if len(rows) != last - line + 1 or low >= len(first := rows[0].encode()) or high > len(rows[-1].encode()):
        raise ValueError('The source range is outside the document')
    if numeric and ((low and first[low-1:low] in b'0123456789_.') or (
            high < len(first) and first[high:high+1] in b'0123456789_.eEjJ')):
        raise ValueError('The source location covers only part of a number')
    return (native.start(line - 1) + len(first[:low].decode()),
            native.start(last - 1) + len(rows[-1].encode()[:high].decode()))


def literal(owner, start, end, value):
    """Positions use the one-based lines and UTF-8 byte columns of co_positions()."""
    _scalar(value)
    line, low = start
    last, _ = end
    if line < 1 or low < 0 or end <= start or (last != line and type(value) is not str):
        raise ValueError('Expected a literal range')
    if isinstance(owner, CodeType):
        if owner.co_filename.startswith('<'):
            raise ValueError('A code object needs a source file')
        if not any(first is not None and first <= line <= (final or first)
                   for first, final, _, _ in owner.co_positions()):
            raise ValueError('The literal is outside the executing code')
        file = opened(owner.co_filename)
    else:
        file = getattr(owner, 'file', owner)
    if isinstance(file, File):
        file.ready()
        if not file.loaded:
            raise LookupError('Source is still loading')
    offset, stop = _source_span(file, start, end, numeric=type(value) in (int, float))
    current = _literal_text(file.native.slice(offset, stop))
    if type(current) is not type(value) or current != value:
        raise ValueError('The literal has changed since the calculation')
    sites = _sites(file)
    sites.refresh()
    return sites.bind(offset, stop, value)


class _Located(tuple):
    """A parsed numeric tuple. All uses share its origin. Only Inspect binds the actual numbers."""
    held = None

    def __new__(cls, values, name, document, version=None, span=None):
        result = super().__new__(cls, values)
        result.name, result.document, result.version, result.span = name, document, version, span
        return result

    def __reduce__(self):
        return tuple, (tuple(self),)

    def bind(self):
        """The owner can be lazy for an imported value. A changed reading needs fresh positions."""
        cached = self.held and self.held()
        if cached is not None:
            sites = cached.parts[0].sites
            sites.note()
            if sites.external == self.external:
                return cached
        if self.span is None:
            resolved = self.document()
            if resolved is None:
                return None
            doc, span = resolved
        else:
            doc, span = self.document, self.span
        if doc.fixed or (self.version is not None and doc.head != self.version):
            return None
        first, low, last, high = span
        rows = doc.native.texts(first, last - first + 1)
        if len(rows) != last - first + 1:
            return None
        sites = _sites(doc)
        sites.refresh()
        parts = []
        for line, row in enumerate(rows, first):
            start = len(row.encode()[:low].decode()) if line == first else 0
            stop = len(row.encode()[:high].decode()) if line == last else len(row)
            if (line == first and row[start:start+1] != '(') or (line == last and row[stop-1:stop] != ')'):
                return None
            for token in re.finditer(r'[^,()#\s]+', row[start:stop]):
                if len(parts) == len(self):
                    break
                value = _literal_text(token[0])
                if type(value) not in (int, float) or value != self[len(parts)]:
                    return None
                pos = doc.native.start(line) + start + token.start()
                parts.append(sites.bind(pos, pos + len(token[0]), value))
        if len(parts) != len(self):
            return None
        field = _Numbers(parts)
        self.external, self.held = sites.external, weakref.ref(field)
        return field


def _sites(file):
    sites = getattr(file, '_numeric_sites', None)
    if sites is None:
        sites = file._numeric_sites = _Sites(file)
        file.models.add(sites)
    return sites


class _Sites:
    """One reference per occurrence, even across repeated calls and aliases."""

    def __init__(self, file):
        self.file = file
        self.version = file.head
        self.external = file.head
        self.pending = None
        self.live = WeakValueDictionary()
        self.edits = None
        self.readers = None

    def refresh(self):
        # Our own splices already know which numbers moved. A text edit can
        # move the keys while leaving every number at exactly the same offset.
        tree = self.file.grown
        if tree is not None and tree.version < self.external:
            tree.sync()
            if tree.version < self.external:
                from meltygui.model.source_file_model import framing
                if framing():
                    tree.note()
                    raise LookupError('Waiting for the edited source')
                tree.read()
        if self.pending is None:
            return
        for ref in self.pending:
            branch, key, kind, shape = ref.field
            if branch.kind != kind or _shape(branch) != shape or not _unique(branch, key):
                continue
            try:
                low, high, value = _location(branch, key)
            except (LookupError, TypeError, ValueError):
                continue
            if type(value) is type(ref._value) and value == ref._value:
                ref.low, ref.high = low, high
                self.live[low, high] = ref
        self.pending = None

    def bind(self, low, high, value, field=None):
        key = low, high
        ref = self.live.get(key)
        if ref is None:
            ref = self.live[key] = _Literal(self, *key, value)
        if field is not None:
            ref.field = field
        return ref

    def note(self):
        if isinstance(self.file, File):
            self.file.arrive()
        if self.readers is None:
            from meltygui.model.source_file_model import framing
            if not framing():
                return
            from meltygui.core.rendering.gui_readers import Readers
            self.readers = Readers()
        self.readers.note()

    def feed(self):
        """Follow the same splices as the editor. Never guess a replacement by value."""
        if self.version == self.file.head:
            return
        edits = self.edits
        if edits is None:
            self.external = self.file.head
            edits = [(at, at + gone, came, None, None, 0)
                     for _, _, at, gone, came, _ in self.file.since(self.version)]
        self.version = self.file.head
        live, self.live = self.live, WeakValueDictionary()
        for ref in live.values():
            if self.edits is None and ref.field is not None:
                ref.low = -1
                if self.pending is None:
                    self.pending = WeakSet()
                self.pending.add(ref)
                continue
            for low, high, size, owner, value, pad in reversed(edits):
                if ref is owner:
                    ref.low, ref.high = low + pad, low + size - pad
                    ref._value = value
                elif owner is None and (low == ref.high or high == ref.low):
                    # An insertion at either end can turn 0.5 into a different token.
                    ref.low = -1
                    break
                elif high <= ref.low:
                    ref.low += size - (high - low)
                    ref.high += size - (high - low)
                elif low < ref.high:
                    ref.low = -1
                    break
            else:
                self.live[ref.low, ref.high] = ref
        if self.readers is not None:
            self.readers.wake()

    def prepare(self, fields):
        """One splice per document, with all the positions in the original text."""
        if self.file.fixed:
            raise ValueError('Read-only source')
        edits, parts = [], []
        for ref, value in sorted(fields, key=lambda item: item[0].low):
            low, high = ref.low, ref.high
            old = self.file.native.slice(low, high)
            current = _literal_text(old)
            if type(current) is not type(ref._value) or current != ref._value:
                raise ValueError('The literal changed before the edit')
            if edits:
                if low < edits[-1][1]:
                    raise ValueError('Overlapping literal edits')
                parts.append(self.file.native.slice(edits[-1][1], low))
            text = spell(value, old)
            # Match the tree's 15-digit float spelling before adding parentheses.
            if type(value) is float:
                value = float(text)
            # Keep the reference inside parentheses protecting a negative power base.
            pad = 0
            if text.startswith('-'):
                native = self.file.native
                line, _ = native.place(high)
                following = native.slice(high, native.start(line + 1)).lstrip()
                if following.startswith(('**', '.', '\\')):
                    text, pad = '(' + text + ')', 1
            edits.append((low, high, len(text), ref, value, pad))
            parts.append(text)
        return edits, ''.join(parts)

    def apply(self, edits, text):
        self.edits = edits
        try:
            self.file.splice(edits[0][0], edits[-1][1], text)
        finally:
            self.edits = None
        # Match Tree.put so a second control can read the edit before the next parse lands.
        for _, _, _, ref, value, _ in edits:
            if ref.field is not None:
                branch, key, _, _ = ref.field
                tree = branch.tree
                tree.pending[branch.path, key] = (value, self.file.head, ref.low, ref.high)
                if tree.tuples:
                    tree.tuples.clear()


class _Literal:
    field = preview = None
    def __init__(self, sites, low, high, value):
        self.sites, self.low, self.high = sites, low, high
        self._value = value

    @property
    def value(self):
        self.sites.note()
        if self.sites.pending is not None:
            self.sites.refresh()
        if self.low < 0:
            raise ValueError('The source changed over this literal. Bind it again.')
        return self._value

    @value.setter
    def value(self, value):
        _write({self: value})

    @property
    def code(self):
        _ = self.value
        return self.sites.file.native.slice(self.low, self.high)


class _Tuple:
    """A tree of scalar bindings. The mapping exposes only ordinary Python tuples."""

    def __init__(self, parts, site=None):
        self.parts = tuple(parts)
        self.site = site

    @property
    def value(self):
        return tuple(part.value for part in self.parts)

    @value.setter
    def value(self, target):
        _write(self.solve(target, Deepest))

    def _rows(self, target):
        if type(target) is not tuple or len(target) != len(self.parts):
            raise ValueError('Expected the same tuple shape')
        for part, item in zip(self.parts, target):
            if isinstance(part, _Tuple):
                yield from part._rows(item)
            else:
                yield part, item

    def solve(self, target, optimizer, *, pins=()):
        direct, numeric = {}, []
        for part, item in self._rows(target):
            if isinstance(part, _Observed):
                continue
            if type(item) in (bool, str):
                old = part.value
                if _target(old, item) != old:
                    direct[part] = item
            else:
                numeric.append((part, _number(item)))
        direct.update(_solve_components(numeric, optimizer, pins=pins))
        return direct

    @property
    def code(self):
        if self.site is None:
            return spell(self.value)
        _ = self.value
        branch, key = self.site
        _, low, high = branch.tree.spot(branch, key)
        return branch.tree.source.native.slice(low, high)


class _Numbers(_Tuple):
    """Parsed channels are floats even when the text spells one as an integer."""
    @_Tuple.value.getter
    def value(self):
        return tuple(float(part.value) for part in self.parts)

    def _rows(self, target):
        for part, item in super()._rows(target):
            if item != part.value:
                yield part, item


@dataclass(frozen=True, slots=True)
class _Attribute:
    """An override can move a read between a class and its instance without changing the value."""
    name: str

    def owner(self, obj):
        cls = type(obj)
        if cls is SimpleNamespace:
            return obj
        if (type(cls) is not type or cls.__getattribute__ is not object.__getattribute__
                or cls.__setattr__ is not object.__setattr__):
            return None
        try:
            own = object.__getattribute__(obj, '__dict__')
        except AttributeError:
            own = {}
        return obj if self.name in own or type(getattr_static(cls, self.name, None)) is MemberDescriptorType else cls


def _route_key(route, *, moving=False):
    # A list item can move between frames while the same objects still own it.
    return tuple((id(parent), None if moving and type(parent) is list else key, id(child))
                 for parent, key, child in route)


def _path_key(owner, key, original, route):
    return id(owner), key, id(original), _route_key(route)


@dataclass(frozen=True, slots=True)
class _Member:
    """One read path. Numeric trials share a variable for the same slot and component."""
    entry: object
    indices: tuple
    route: tuple = data_field(default=(), compare=False)

    @property
    def owner(self):
        return self.entry.owner

    @property
    def value(self):
        if self.route:
            self.entry.check(self.route)
        value = self.entry.value
        for index in self.indices:
            value = value[index]
        return value


def _runtime(entry, value, indices=(), route=None):
    if type(value) is tuple:
        return _Tuple(_runtime(entry, part, (*indices, i), route) for i, part in enumerate(value))
    _scalar(value)
    return _Member(entry, indices, route or ()) if indices or route is not None else entry


def _replace(value, indices, new):
    if not indices:
        return new
    key = indices[0]
    return FROZEN_SEQUENCE.edit(value, key, _replace(value[key], indices[1:], new))


class Identity:
    __slots__ = ('value',)

    def __init__(self, value):
        self.value = value

    def __hash__(self):
        return id(self.value)

    def __eq__(self, other):
        return type(other) is Identity and self.value is other.value


class _ItemRef:
    """A value owned by a live dictionary, including normal @save state."""
    definition = None
    kind = 'runtime'

    def bind_path(self, items, route):
        """Intern the destination separately from the path that authorizes each use."""
        slot = type(self), self.address, id(self.original)
        entry = items.setdefault(slot, self)
        self.check(route)
        return _runtime(entry, entry.original, route=route)

    @staticmethod
    def check(route):
        """Reject a detached container even when its leaf is still shared."""
        for obj, key, expected in route:
            if type(key) is _Attribute:
                current = key.owner(obj)
            elif type(obj) in (dict, list, tuple, LiveDict):
                try:
                    current = obj[key]
                except (LookupError, TypeError) as exc:
                    raise ValueError('The selected path disappeared') from exc
            else:
                current = getattr_static(obj, key, None)
                if type(current) is MemberDescriptorType:
                    current = current.__get__(obj)
            if current is not expected:
                raise ValueError('The selected owner changed')

    @property
    def address(self):
        return id(self.owner), self.keys[-1]

    def ready(self):
        if isinstance(self.definition, File):
            self.definition.ready(reading=True)
            self.locate()
        return not isinstance(self.definition, File)

    def __init__(self, root, keys, owner):
        self.root, self.keys, self.owner = root, keys, owner
        self.original = owner[keys[-1]]

    @property
    def value(self):
        owner = self.owner
        value = owner[self.keys[-1]] if type(owner) is list else owner.get(self.keys[-1])
        if type(self.original) is tuple:
            if value is not self.original:
                raise ValueError('The dictionary tuple changed')
            return value
        return _target(self.original, value)

    def put(self, value):
        self.owner[self.keys[-1]] = value

    def write(self, value):
        self.put(value)
        self.original = value
        from meltygui.core.rendering.gui_prototype import _window
        window = _window.get()
        if window is not None:
            window.cache.invalidate(self.root)
            if self.owner is not self.root:
                window.cache.invalidate(self.owner)


def _definition(document, path, value):
    """Share the same literal sites as a direct Source edit, including tuple members."""
    try:
        ref = Source(document, path)
    except LookupError as exc:
        # A held row can outlive the first async reading. Keep a pending file
        # distinct from a dynamic value that really has no defining literal.
        file = getattr(document, 'file', document)
        if not isinstance(exc, KeyError) or file.grown.version < 0:
            file.grown.note()
            return file
        return None
    except (TypeError, ValueError):
        return None

    def matches(field, item):
        if not isinstance(field, _Tuple):
            if type(item) in (bool, str):
                return type(item) is type(field.value)
            return type(item) in (int, float) and type(field.value) in (int, float)
        return (type(item) is tuple and len(item) == len(field.parts)
                and all(matches(part, v) for part, v in zip(field.parts, item)))

    return ref if matches(ref, value) else None


class _ModuleRef(_ItemRef):
    """Keep the live import chain and the assignment at its defining end."""

    def __init__(self, namespace, name):
        super().__init__(namespace, (name,), namespace)
        self.locate()

    def locate(self):
        namespace, name = self.root, self.keys[0]
        self.definition = None
        self.aliases = {}
        while (id(namespace), name) not in self.aliases:
            self.aliases[id(namespace), name] = namespace
            path = namespace.get('__file__')
            if not isinstance(path, str) or not path.endswith(('.py', '.pyw')):
                break
            file = opened(path)
            self.definition = _definition(file, name, self.original)
            if self.definition is not None or name in file.tree:
                break
            # Follow an explicit from-import, including a renamed or re-exported constant.
            imported = next(((module, key) for local, module, key in file.table[1] if local == name and key), None)
            if not imported:
                break
            module, key = imported
            if module.startswith('.'):
                try:
                    module = resolve_name(module, namespace.get('__package__'))
                except ImportError:
                    break
            source = sys.modules.get(module)
            if type(source) is not ModuleType or vars(source).get(key) is not self.original:
                break
            namespace, name = vars(source), key

    @classmethod
    def bind(cls, items, namespace, name):
        ref = cls(namespace, name)
        key = 'module', *next(reversed(ref.aliases))
        if key in items:
            shared, field = items[key]
            shared.aliases.update(ref.aliases)
        else:
            field = _runtime(ref, ref.original)
            items[key] = ref, field
        return field

    def put(self, value):
        for (_, name), namespace in self.aliases.items():
            namespace[name] = value


class _AttributeRef(_ItemRef):
    """The state of an omitted view argument or an instance field."""

    def __init__(self, owner, name, value):
        self.owner = self.root = owner
        self.keys, self.original = (name,), value

    @property
    def value(self):
        value = getattr_static(self.owner, self.keys[0])
        if type(value) is MemberDescriptorType:
            value = value.__get__(self.owner)
        if type(self.original) is tuple and value is not self.original:
            raise ValueError('The attribute tuple changed')
        return value

    def put(self, value):
        setattr(self.owner, self.keys[0], value)


class _ClassRef(_ItemRef):
    """Inspect edits the defining assignment. A normal class view still edits the lookup class."""

    def __init__(self, root, keys, owner, namespace):
        from meltygui.core.rendering.gui_readers import Readers
        from meltygui.view.common.class_view import fields

        if type(owner) is not type or fields(owner) is None or any(k.startswith('_') for k in keys):
            raise ValueError('Expected a public class field')
        self.root, self.keys, self.owner = root, keys, owner
        self.readers = Readers()
        self.readers.note()
        self.original = self.read()
        if type(self.original) not in _VALUES:
            raise ValueError('Expected a scalar or tuple class field')
        name = keys[-1]
        self.base = next(base for base in owner.__mro__ if name in vars(base))
        try:
            self.scope = Source(self.base)
            self.path = name
        except TypeError:
            # run_path leaves no module in sys.modules after the script returns.
            if not namespace or self.base.__module__ != namespace.get('__name__') or not namespace.get('__file__'):
                return
            self.scope = opened(namespace['__file__'])
            self.path = (*keys_of(self.base.__qualname__), name)
        self.locate()

    def locate(self):
        self.definition = _definition(self.scope, self.path, self.original)

    @staticmethod
    def resolve(root, keys):
        owner = root
        for name in keys[:-1]:
            if type(owner) is not type:
                raise ValueError('The class changed')
            owner = getattr_static(owner, name, None)
        return owner

    def read(self):
        if self.resolve(self.root, self.keys) is not self.owner:
            raise ValueError('The class changed')
        return getattr_static(self.owner, self.keys[-1], None)

    @property
    def value(self):
        if self.read() is not self.original:
            raise ValueError('The class field changed')
        return self.original

    def put(self, value):
        if self.definition is not None:
            site = self.definition.site if isinstance(self.definition, _Tuple) else self.definition.field
            branch, key = site[:2]
            branch.tree.source._tree_edit(branch, key, value)
        if self.read() != value:
            setattr(self.base, self.keys[-1], value)
        self.readers.wake()

    def write(self, value):
        super().write(value)
        self.original = self.read()  # Source can have rebuilt the assignment.


def _write(values):
    grouped, runtime = {}, {}
    for ref, value in values.items():
        old = ref.value
        if _target(old, value) != old or type(value) is not type(old):
            if isinstance(ref, (_Member, _ItemRef)):
                entry, indices = (ref.entry, ref.indices) if isinstance(ref, _Member) else (ref, ())
                if not entry.ready():
                    raise ValueError('Source is still loading')
                if entry.definition is not None and type(value) is float:
                    value = float(spell(value))  # Use the same precision in the live namespace and Source.
                runtime[entry] = _replace(runtime.get(entry, entry.value), indices, value)
                ref = entry.definition
                if ref is None:
                    continue
                for index in indices:
                    ref = ref.parts[index]
                _ = ref.value  # Follow a moved definition before preparing the batch.
            grouped.setdefault(ref.sites, []).append((ref, value))
    plans = [(sites, sites.prepare(items)) for sites, items in grouped.items()]
    if plans:
        from meltygui.model import inspect_literal_model
        changes = inspect_literal_model.prepare(plans)
        for sites, plan in plans:
            sites.apply(*plan)
        inspect_literal_model.install(changes)
    for ref, value in runtime.items():
        ref.write(value)


@dataclass(frozen=True, slots=True)
class Metadata:
    """Facts about one field in one inspection. New facts get defaults here."""
    owner: str
    usage: str = 'unknown'
    affects: tuple[str, ...] = ()


def _owner(field):
    if isinstance(field, _Member):
        return _owner(field.entry)
    if isinstance(field, _Tuple):
        owners = {_owner(part) for part in field.parts}
        return owners.pop() if len(owners) == 1 else 'calculation'
    if isinstance(field, (_Literal, _ClassRef, _ModuleRef)):
        return 'source'
    if isinstance(field, _ItemRef):
        return field.kind
    if isinstance(field, Expression):
        return 'calculation'
    return 'observation'


def _slot(field, *, strict=False):
    """Where an edit lands across recordings. Aliases share a slot, tuple components do not."""
    if isinstance(field, _Member):
        slot = _slot(field.entry, strict=strict), field.indices
        return (*slot, _route_key(field.route, moving=True)) if strict and field.route else slot
    if isinstance(field, _ItemRef):
        address = type(field), field.address
        if strict and field.kind != 'source' and type(field.original) is tuple:
            return address, Identity(field.original)
        return address
    if isinstance(field, _Tuple):
        return tuple(_slot(part, strict=strict) for part in field.parts)
    if isinstance(field, Expression):
        return tuple(_slot(part, strict=strict) for part in field._order)
    return field


class _Dependencies:
    """The outputs reached by each binding or container entry, for one selection only."""

    def __init__(self, *, complete=True):
        self.outputs = {}
        self.direct = set()
        self.uncertain = set()
        self.complete = complete
        self.selection = None

    def add(self, key, output):
        if output is None:
            if key in self.uncertain:
                return False
            self.uncertain.add(key)
        else:
            targets = self.outputs.setdefault(key, {})
            if output in targets:
                return False
            targets[output] = None
        return True

    def follow(self, field, output):
        if not self.add(field, output):
            return
        if isinstance(field, Expression):
            for part in field.inputs.values():
                self.follow(part, output)
        elif isinstance(field, _Tuple):
            for part in field.parts:
                self.follow(part, output)
        elif isinstance(field, _Member):
            self.follow(field.entry, output)
        elif isinstance(field, _ItemRef) and hasattr(field, 'keys'):
            self.add(field.address, output)

    def metadata(self, field, owner):
        access = getattr(field, 'access', None)
        targets = self.outputs.get(field, ()) or self.outputs.get(access, ())
        uncertain = not self.complete or field in self.uncertain or access in self.uncertain
        if not targets and isinstance(field, _Tuple):
            targets = dict.fromkeys(name for part in field.parts for name in self.outputs.get(part, ()))
            uncertain |= any(part in self.uncertain for part in field.parts)
        usage = 'used' if targets else 'unknown' if uncertain else 'unused'
        return Metadata(owner, usage, tuple(targets))


class Bindings(Mapping):
    """A fixed set of keys. Attribute and item assignment share the same write path."""
    __slots__ = ('_actions', '_dependencies', '_fields', '_host', '_optimizer', '_revisions',
                 '_route', '_stack', '_types')

    def __init__(self, fields, *, optimizer=Deepest):
        if not all(isinstance(v, (_Literal, _ItemRef, _Member, _Tuple, Expression, _Observed)) for v in fields.values()):
            raise TypeError('Each field must be a Source scalar, tuple or Expression')
        object.__setattr__(self, '_fields', fields.copy())
        object.__setattr__(self, '_optimizer', optimizer)
        object.__setattr__(self, '_stack', None)
        object.__setattr__(self, '_route', None)
        object.__setattr__(self, '_revisions', {})
        object.__setattr__(self, '_actions', {})
        object.__setattr__(self, '_dependencies', None)
        object.__setattr__(self, '_types', {})
        object.__setattr__(self, '_host', None)

    def __iter__(self):
        return iter(self._fields)

    def __len__(self):
        return len(self._fields)

    def _destination(self, key):
        return _slot(self._fields[key], strict=True)

    def _project(self, parent, step, key):
        # The same group can also appear inside a loop or a second layer.
        if self._route is None and parent._route is not None and self._dependencies is parent._dependencies:
            object.__setattr__(self, '_route', (*parent._route, (step, key)))
        return self

    @property
    def _selection(self):
        return self._dependencies and self._dependencies.selection

    def __getitem__(self, key):
        field = self._fields[key]
        selection = self._selection
        if not selection:
            return field.value
        try:
            value = field.value
        except (LookupError, ValueError, AttributeError):
            if not selection.live(self):
                current, _ = selection.resolve(self, key, None, reading=True)
                return current[key]
            # During input the preceding presentation can outlive a moved owner.
            # Keep the row under the pointer. Writes always recheck the live path.
            if field in selection.values:
                return selection.values[field]
            raise
        if selection.live(self):
            selection.values[field] = value
        return value._project(self, getitem, key) if isinstance(value, Bindings) else value

    def metadata(self, key, *path, result=None) -> Metadata:
        """Describe a field relative to the picked drawing or a named calculation."""
        deps = self._dependencies
        if result is not None:
            root = self._fields[result]
            deps = _Dependencies(complete=isinstance(root, (Expression, _Tuple, _Literal)))
            deps.follow(root, result)
        if path:
            from meltygui.model.inspect_state_model import nested_metadata
            return nested_metadata(self, key, path, deps)
        return self._describe(key, deps)

    def _describe(self, key, deps):
        field = self._fields[key]
        owner = _owner(field)
        return deps.metadata(field, owner) if deps is not None else Metadata(owner)

    def _editable(self, key, indices=()):
        field = self._fields[key]
        selection = self._selection
        if selection and not selection.allows(self, key):
            return False
        for index in indices:
            if not isinstance(field, _Tuple):
                break
            field = field.parts[index]
        if isinstance(field, _Tuple):
            return any(self._editable(key, (*indices, i)) for i in range(len(field.parts)))
        if isinstance(field, _Observed):
            return False
        inputs = field._order if isinstance(field, Expression) else (field,)
        for ref in inputs:
            owner = ref.entry if isinstance(ref, _Member) else ref
            if isinstance(owner, _ItemRef) and not owner.ready():
                return False
        return bool(inputs)

    def __delitem__(self, key):
        self._local(key)

    def _local(self, key, *override):
        selection = self._selection
        if selection:
            current, _ = selection.resolve(self, key, None)
            if current is not self:
                if _slot(current._actions[key]) != _slot(self._actions[key]):
                    raise ValueError('The local owner changed')
                return current._local(key, *override)
            if selection.defer(self._local, key, *override):
                return
        slot = self._actions[key]
        if override:
            slot.write(*override)
        else:
            slot.reset()

    def __setitem__(self, key, target):
        self._assign(key, target)

    def _inputs(self, key):
        field = self._fields[key]
        if not isinstance(field, Expression):
            return {}
        return self._choices(field, self._fields)

    @staticmethod
    def _choices(field, catalog):
        names = {}
        for name, item in catalog.items():
            names.setdefault(id(item), name)
            if isinstance(item, _Observed) and isinstance(item.value, Bindings):
                for label, inner in item.value._fields.items():
                    names.setdefault(id(inner), label)
        return {names[id(item)]: item for item in field._order if id(item) in names}

    def assign(self, key, target, *, through):
        """Fit a result using only the named input, as in the collection's input selector."""
        field = self._fields[key]
        selected = self._fields.get(through)
        if not isinstance(field, Expression) and selected is field:
            self._assign(key, target)
        elif isinstance(field, Expression) and id(selected) in field._depths:
            # The selector shows one label per slot. A caller can use any alias of that slot.
            self._assign(key, target, selected)
        else:
            self._assign(key, target, self._inputs(key)[through])

    def _assign(self, key, target, through=None):
        selection = self._selection
        if selection:
            current, via = selection.resolve(self, key, through)
            if current is not self:
                return current._assign(key, target, via)
            if selection.defer(self._assign, key, target, through):
                return
        if self._host is not None:
            self._host.check()
        if not self._editable(key):
            raise ValueError(f'{key} has no writable input')
        field = self._fields[key]
        if through is not None and (not isinstance(field, Expression) or id(through) not in field._depths):
            raise ValueError('The selected input changed')
        # A direct name follows its Source path. Other rows rely on the
        # calculation or call that discovery matched in this revision.
        site = field.field if isinstance(field, _Literal) else field.site if isinstance(field, _Tuple) else None
        if not site or site[1] != key:
            for sites, revision in self._revisions.items():
                sites.note()
                if sites.external != revision:
                    raise ValueError('The inspected calculation changed. Inspect it again.')
        if isinstance(field, _Tuple):
            _write(field.solve(target, self._optimizer))
        elif isinstance(field, _ItemRef) and type(field.value) not in _SCALARS:
            field.write(target)
        elif isinstance(field, (_Literal, _ItemRef, _Member)):
            _write({field: target})
        elif through is not None:
            start = {item: item.value for item in field._order}
            try:
                values = field._attempt(_number(target), start, (through,), self._optimizer())
            except (ArithmeticError, ValueError):
                values = None
            if values is not None:
                _write({through: values[through]})
        else:
            _write(field.solve(_number(target), self._optimizer))
        if selection:
            selection.wrote(self, key)
        if self._host is not None:
            self._host.wake(getattr(field, 'owner', None))

    def __getattr__(self, name):
        if name == 'stack' and name not in self._fields and self._stack is not None:
            return self._stack
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name) from None

    def __setattr__(self, name, value):
        if name not in self._fields or hasattr(type(self), name):
            raise AttributeError(name)
        self[name] = value
