"""Numeric Source references and editable selections. See docs/SOURCE_BINDINGS.md."""
import math
from collections.abc import Mapping
from types import CodeType
from weakref import WeakValueDictionary

from meltygui.model.source_expression_model import Deepest, Expression
from meltygui.model.source_file_model import File, opened
from meltygui.model.tree_model import spell


def _number(value):
    if type(value) not in (float, int) or not math.isfinite(value):
        raise ValueError('Expected a finite Python number')
    return value


def field(document, path):
    """Reuse the native tree's value and the range that a tree edit would replace."""
    *parents, key = path if isinstance(path, tuple) else (path,)
    branch = document.tree
    for name in parents:
        branch = branch[name]
    tree = branch.tree
    _, low, high = tree.spot(branch, key)
    value = _number(branch[key])
    if tree.version != tree.source.head:
        # While the next reading is pending, the old number may have become a formula.
        value = _numeric_text(tree.source.native.slice(low, high))
    return _bind(tree.source, low, high, value)


def _numeric_text(token):
    if token.startswith(('+', '-')):
        token = token[0] + token[1:].lstrip()
    try:
        value = int(token, 0)
    except ValueError:
        value = float(token)
    return _number(value)


def literal(owner, start, end, value):
    """Positions use the one-based lines and UTF-8 byte columns of co_positions()."""
    _number(value)
    line, low = start
    last, high = end
    if line < 1 or line != last or not 0 <= low < high:
        raise ValueError('Expected a single-line numeric range')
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
    rows = file.native.texts(line - 1, 1)
    if not rows or high > len(row := rows[0].encode()):
        raise ValueError('The literal is outside the document')
    if (low and row[low-1:low] in b'0123456789_.') or (
            high < len(row) and row[high:high+1] in b'0123456789_.eEjJ'):
        raise ValueError('The source location covers only part of a number')
    token = row[low:high].decode()
    current = _numeric_text(token)
    if type(current) is not type(value) or current != value:
        raise ValueError('The literal has changed since the calculation')
    offset = file.native.start(line - 1) + len(row[:low].decode())
    return _bind(file, offset, offset + len(token), value)


def _bind(file, low, high, value):
    sites = getattr(file, '_numeric_sites', None)
    if sites is None:
        sites = file._numeric_sites = _Sites(file)
        file.models.add(sites)
    return sites.bind(low, high, value)


class _Sites:
    """One reference per occurrence, even across repeated calls and aliases."""

    def __init__(self, file):
        self.file = file
        self.version = file.head
        self.live = WeakValueDictionary()
        self.edits = None
        self.readers = None

    def bind(self, low, high, value):
        key = low, high
        ref = self.live.get(key)
        if ref is None:
            ref = self.live[key] = _Literal(self, *key, value)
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
            edits = [(at, at + gone, came, None, None, 0)
                     for _, _, at, gone, came, _ in self.file.since(self.version)]
        self.version = self.file.head
        live, self.live = self.live, WeakValueDictionary()
        for ref in live.values():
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
            if edits:
                if low < edits[-1][1]:
                    raise ValueError('Overlapping literal edits')
                parts.append(self.file.native.slice(edits[-1][1], low))
            text = spell(value)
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


class _Literal:
    def __init__(self, sites, low, high, value):
        self.sites, self.low, self.high = sites, low, high
        self._value = value

    @property
    def value(self):
        self.sites.note()
        if self.low < 0:
            raise ValueError('The source changed over this literal. Bind it again.')
        return self._value

    @value.setter
    def value(self, value):
        _write({self: value})

    @property
    def code(self):
        self.value
        return self.sites.file.native.slice(self.low, self.high)


def _write(values):
    grouped = {}
    for ref, value in values.items():
        old = ref.value
        if _number(value) != old or type(value) is not type(old):
            grouped.setdefault(ref.sites, []).append((ref, value))
    plans = [(sites, sites.prepare(items)) for sites, items in grouped.items()]
    for sites, plan in plans:
        sites.apply(*plan)


class Bindings(Mapping):
    """A fixed set of keys. Attribute and item assignment share the same write path."""
    __slots__ = ('_fields', '_optimizer')

    def __init__(self, fields, *, optimizer=Deepest):
        if not all(isinstance(v, (_Literal, Expression)) for v in fields.values()):
            raise TypeError('Each field must be a Source literal or an Expression')
        object.__setattr__(self, '_fields', fields.copy())
        object.__setattr__(self, '_optimizer', optimizer)

    def __iter__(self):
        return iter(self._fields)

    def __len__(self):
        return len(self._fields)

    def __getitem__(self, key):
        return self._fields[key].value

    def __setitem__(self, key, target):
        field = self._fields[key]
        if isinstance(field, _Literal):
            field.value = target
        else:
            _write(field.solve(_number(target), self._optimizer))

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name) from None

    def __setattr__(self, name, value):
        if name not in self._fields or hasattr(type(self), name):
            raise AttributeError(name)
        self[name] = value
