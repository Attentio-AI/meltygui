"""Numeric Source references and editable selections. See docs/SOURCE_BINDINGS.md."""
import math
from bisect import bisect_left
from collections.abc import Mapping
from functools import lru_cache
from types import CodeType
from weakref import WeakSet, WeakValueDictionary

from meltygui.model.source_expression_model import Deepest, Expression
from meltygui.model.source_file_model import File, opened
from meltygui.model.source_model import Source
from meltygui.model.tree_model import spell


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
        branch = branch[name]
    low, high, value = _location(branch, key)
    return sites.bind(low, high, value, (branch, key, branch.kind))


def _location(branch, key):
    tree = branch.tree
    _, low, high = tree.spot(branch, key)
    value = _number(branch[key])
    if tree.version != tree.source.head:
        value = _numeric_text(tree.source.native.slice(low, high))
    return low, high, value


def _unique(branch, key):
    while branch is not None:
        if branch.kind in ('module', 'class', 'locals', 'block') and ('#' in key or f'{key}#1' in branch):
            return False
        branch, key = branch.parent, branch.key
    return True


@lru_cache(maxsize=128)
def _arguments(document, version, line, name):
    """Argument offsets in the current text, including calls inside return statements."""
    native = document.native
    if line is None:
        first, last = 0, native.lines - 1
    else:
        defs = document.defs
        index = bisect_left(defs, line, key=lambda row: row[2])
        if index == len(defs) or defs[index][2] != line:
            raise ValueError('The caller moved')
        first, last = line, defs[index][3]

    # Only numeric splices can be newer than the tree. They keep line
    # numbers but can change every subsequent column and character offset.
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
    sites = _sites(file)
    sites.refresh()
    return sites.bind(offset, offset + len(token), value)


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
            branch, key, kind = ref.field
            if branch.kind != kind or not _unique(branch, key):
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
            current = _numeric_text(self.file.native.slice(low, high))
            if type(current) is not type(ref._value) or current != ref._value:
                raise ValueError('The literal changed before the edit')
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
    field = None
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


class _ItemRef:
    """A number owned by a live dictionary, including normal @save state."""

    def __init__(self, root, keys, owner):
        self.root, self.keys, self.owner = root, keys, owner

    @property
    def value(self):
        owner = self.root
        for key in self.keys[:-1]:
            if type(owner) is not dict:
                raise ValueError('The dictionary changed')
            owner = owner.get(key)
        if owner is not self.owner:
            raise ValueError('The dictionary changed')
        return _number(owner.get(self.keys[-1]))

    def write(self, value):
        self.owner[self.keys[-1]] = value
        from meltygui.core.rendering.gui_prototype import _window
        window = _window.get()
        if window is not None:
            window.cache.invalidate(self.root)
            if self.owner is not self.root:
                window.cache.invalidate(self.owner)


def _write(values):
    grouped, runtime = {}, []
    for ref, value in values.items():
        old = ref.value
        if _number(value) != old or type(value) is not type(old):
            if isinstance(ref, _ItemRef):
                runtime.append((ref, value))
            else:
                grouped.setdefault(ref.sites, []).append((ref, value))
    plans = [(sites, sites.prepare(items)) for sites, items in grouped.items()]
    for sites, plan in plans:
        sites.apply(*plan)
    for ref, value in runtime:
        ref.write(value)


class Bindings(Mapping):
    """A fixed set of keys. Attribute and item assignment share the same write path."""
    __slots__ = ('_fields', '_optimizer', '_revisions')

    def __init__(self, fields, *, optimizer=Deepest):
        if not all(isinstance(v, (_Literal, _ItemRef, Expression)) for v in fields.values()):
            raise TypeError('Each field must be a Source literal or an Expression')
        object.__setattr__(self, '_fields', fields.copy())
        object.__setattr__(self, '_optimizer', optimizer)
        object.__setattr__(self, '_revisions', {})

    def __iter__(self):
        return iter(self._fields)

    def __len__(self):
        return len(self._fields)

    def __getitem__(self, key):
        return self._fields[key].value

    def __setitem__(self, key, target):
        field = self._fields[key]
        # A direct name follows its Source path. Other rows rely on the
        # calculation or call that discovery matched in this revision.
        if not (isinstance(field, _Literal) and field.field and field.field[1] == key):
            for sites, revision in self._revisions.items():
                sites.note()
                if sites.external != revision:
                    raise ValueError('The inspected calculation changed. Inspect it again.')
        if isinstance(field, (_Literal, _ItemRef)):
            _write({field: target})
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
