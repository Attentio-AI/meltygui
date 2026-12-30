"""Locate the same Python call in a new Source revision. Offsets only identify one running version."""
from functools import lru_cache
from weakref import ref

from meltygui.core.runtime import dispatch
from meltygui.model.origin_model import _table, local_access
from meltygui.model.source_binding_model import _sites, _source_span, _unique
from meltygui.model.source_file_model import opened
from meltygui.model.tree_model import keys_of


@lru_cache(maxsize=256)
def _calls(code):
    """Use the recorder's instruction boundaries, including CPython's caches after CALL."""
    table, _ = _table(code)
    names, calls = {}, {}
    for _, inst, end in table.values():
        p = inst.positions
        start = p.lineno, p.col_offset
        # On 3.13 CALL_KW loads the tuple of keyword names at the callee's source position.
        _, reads = local_access(inst)
        if reads:
            names[start] = reads[0]
        elif inst.opname.startswith('LOAD_') and inst.opname != 'LOAD_CONST':
            names[start] = inst.argval
        if inst.opname not in ('CALL', 'CALL_KW', 'CALL_FUNCTION_EX') or end not in table:
            continue
        following = table[end][1]
        written, _ = local_access(following)
        # A store at a branch join can receive the result of either arm.
        target = written[0] if written and not following.is_jump_target else None
        calls[inst.offset] = inst, end, start, names.get(start), target
    return calls


def named(code, name):
    return dict(sorted((start, target) for _, _, start, called, target in _calls(code).values()
                       if called == name))


def _shape(code, call):
    """Compare actual operands, including the names of keyword arguments, across a move."""
    pos = call.positions
    lo, hi = (pos.lineno, pos.col_offset), (pos.end_lineno, pos.end_col_offset)
    table, _ = _table(code)
    return [(i.opname, code.co_consts[i.arg] if i.opname == 'KW_NAMES' else i.argval)
            for _, i, _ in table.values() if i.offset <= call.offset
            and i.positions.lineno and i.positions.col_offset is not None
            and lo <= (i.positions.lineno, i.positions.col_offset)
            and (i.positions.end_lineno, i.positions.end_col_offset) <= hi]


def _statement(doc, code, call):
    pos = call.positions
    if pos.lineno is None or pos.col_offset is None:
        return
    try:
        a, b = _source_span(doc, (pos.lineno, pos.col_offset), (pos.end_lineno, pos.end_col_offset))
    except ValueError:
        # The executing body may still draw after its source was shortened.
        return
    start, stop = doc.native.place(a), doc.native.place(b)
    prefix = (*keys_of(code.co_qualname), 'locals')
    rows = [(first, last, tuple(path)) for first, left, last, right, _, path in doc.sites
            if (first, left) <= start and stop <= (last, right) and tuple(path[:len(prefix)]) == prefix]
    if len(rows) != 1:
        return
    first, last, path = rows[0]
    parent = doc.tree.down(path[:-1])
    if parent is not None and _unique(parent, path[-1]):
        return path, first, last


class CallSite:
    """Watch only a selected call path. A function can disappear while the popup is open."""

    def __init__(self, function, code, offset):
        self.function = ref(function)
        self.code, self.offset = code, offset
        self.sites = _sites(opened(code.co_filename))
        self.version = self.sites.file.head
        self.revision = self.anchor = None
        self.read()

    def read(self):
        doc = self.sites.file
        doc.ready()
        if not doc.loaded or doc.tree.at() < 0 or doc.version != doc.head:
            return
        self.revision = self.sites.external
        self.call = next((i for i, end, *_ in _calls(self.code).values()
                          if i.offset <= self.offset < end), None)
        if self.call:
            self.anchor = _statement(doc, self.code, self.call)
            self.literal(self.code)

    def literal(self, updated):
        # In-place constant edits preserve the layout but can move text on the same line.
        self.code = updated
        self.version = self.sites.file.head
        if self.anchor:
            _, first, last = self.anchor
            self.text = self.lines(first, last)

    def lines(self, first, last):
        return tuple(s.strip() for s in self.sites.file.native.texts(first, last - first + 1))

    def agrees(self):
        function = self.function()
        self.sites.note()
        return (function is not None and dispatch.code(function) is self.code
                and (self.revision is None or self.sites.external == self.revision))

    def current(self):
        if self.agrees():
            if self.revision is None:
                self.read()
            return
        function = self.function()
        if function is None or self.sites.external == self.revision:
            raise ValueError('The selected definition changed')
        code = dispatch.code(function)
        if (code.co_filename, code.co_qualname) != (self.code.co_filename, self.code.co_qualname):
            raise ValueError('The selected definition changed')
        doc = self.sites.file
        self.sites.refresh()
        if doc.tree.at() < 0 or doc.version != doc.head:
            raise LookupError('Waiting for Source')
        if code is self.code:
            # An edit in a helper can leave its caller's instructions and positions intact.
            edits = doc.since(self.version)
            first = code.co_firstlineno - 1
            last = max(line for _, _, line in code.co_lines() if line is not None)
            if edits is not None and all(s.line >= last or (s.line + s.gone < first and s.gone == s.came)
                                         for _, s, *_ in edits):
                return code, self.offset
            raise LookupError('Waiting for the edited definition')
        if not self.anchor:
            raise ValueError('The selected site changed')
        expected = _shape(self.code, self.call)
        matches = []
        for inst, *_ in _calls(code).values():
            if inst.opname != self.call.opname or _shape(code, inst) != expected:
                continue
            anchor = _statement(doc, code, inst)
            if anchor and anchor[0] == self.anchor[0] and self.lines(*anchor[1:]) == self.text:
                matches.append(inst.offset)
        if len(matches) != 1:
            raise ValueError('The selected call is no longer unique')
        return code, matches[0] + (self.offset - self.call.offset)
