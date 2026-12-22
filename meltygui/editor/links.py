"""Where this editor shows a property or a changed range. No screen coordinates survive a frame."""
from bisect import bisect_left, bisect_right
from difflib import SequenceMatcher

from meltygui.core.rendering.links import Site
from meltygui.core.runtime.background import Background
from meltygui.model.source_scope_model import Scope
from meltygui.model.source_model import Source
from meltygui.model.tree_model import Branch


def changes(left, right):
    """Line ranges, with exact changed columns on paired lines. Gaps stay empty."""
    a, b = left.split('\n'), right.split('\n')
    for op, i, j, k, l in SequenceMatcher(None, a, b).get_opcodes():
        if op == 'equal':
            continue
        old, new = [], []
        if op == 'replace':
            for n, (x, y) in enumerate(zip(a[i:j], b[k:l])):
                if len(x) + len(y) > 1024:
                    continue
                for kind, p, q, r, s in SequenceMatcher(None, x, y).get_opcodes():
                    if kind != 'equal':
                        old.append((i+n, p, q))
                        new.append((k+n, r, s))
        yield op, (i, j, old), (k, l, new)


def replace_lines(doc, first, stop, lines):
    """Keep the newline on the correct side of a gap at the very end."""
    lo = doc.start(first) if first < doc.lines else doc.size
    hi = doc.start(stop) if stop < doc.lines else doc.size
    text = '\n'.join(lines)
    if lines and stop < doc.lines:
        text += '\n'
    elif lines and first == doc.lines:
        text = '\n' + text
    elif not lines and stop == doc.lines and lo:
        lo -= 1
    doc.replace(lo, hi, text)

class Page:
    def __init__(self, editor):
        self.ed = editor
        self.editable = False
        self.identity = object()
        self.key = self.job = None

    def field(self, owner, path, frame):
        ed = self.ed
        source = ed.source
        if isinstance(owner, Scope) and owner.file is source:
            path, owner = owner.key_path + path, source
        if isinstance(owner, Branch) and owner.tree.source is source:
            path, owner = owner.path + path, source
        if owner is not source or source.grown is None or ed.seen != ed.doc.version:
            return
        tree, index = source.grown, 0
        if tree.shape is None:
            return
        for key in path:
            found = source.native.tree_find(index, key)
            if found is None:
                return
            index = found[0]
        span = tree.where(path[:-1], path[-1], index)
        if span is None:
            return
        line, col = ed.doc.place(span[0])
        last, end = ed.doc.place(span[1])
        number = ed.numbers.number(line)
        def reveal():
            if number is not None:
                ed.handle.jump(number, column=col, flash=False)
        if ed.rows.hidden(line):
            return Site(None, reveal=reveal)
        left, top = frame.origin
        y = top + ed.rows.row(line) * ed.lh - ed.handle.scroll[1]
        x = left + ed.x(line, col) - ed.scroll_x
        right = left + ed.x(line, end) - ed.scroll_x if line == last else frame.clip[2]
        tail = 0.
        if line == last and span[1] < ed.doc.end(line):
            tail = left + ed.x(line, ed.doc.end(line) - ed.doc.start(line)) - ed.scroll_x
        return Site((max(left + ed.gutter, x), y, right, y + ed.lh), reveal=reveal, tail=tail)

    def compare(self, other, wake):
        a, b = self.ed.doc, other.ed.doc
        if self.ed.seen != a.version or other.ed.seen != b.version:
            return ()
        if a.source is b.source or a.size + b.size > 250_000:
            return ()
        key = a.version, other.identity, b.version
        if self.key != key:
            if self.job is not None and not self.job.done():
                return ()
            self.key = key
            def read():
                result = tuple(changes(a.source.text, b.source.text))
                return result if (a.version, b.version) == (key[0], key[2]) else ()
            self.job = Background.submit_io(read)
            self.job.add_done_callback(lambda _: wake())
        return self.job.result() if self.job.done() else ()

    def visible(self, changes, side, frame):
        """Diff ranges are ordered on both sides. Project only those touching either viewport."""
        ed = self.ed
        def line(y):
            row = int((y-frame.origin[1]+ed.handle.scroll[1]) // ed.lh)
            return ed.rows.line(max(0, min(ed.rows.count-1, row)))
        start = bisect_left(changes, line(frame.clip[1]), key=lambda change: change[side][1])
        stop = bisect_right(changes, line(frame.clip[3])+1, key=lambda change: change[side][0])
        return set(range(start, stop))
    def transfer(self, other, left, right):
        # Restrict the experimental gesture to two editable, in-memory buffers.
        if not all(page.editable and type(page.ed.given) is Source for page in (self, other)):
            return None
        def apply(forward):
            src, dst, old, new = (self, other, left, right) if forward else (other, self, right, left)
            lines = src.ed.doc.rows(old[0], old[1]-old[0])
            dst.ed.handle.ask('replace_lines', dst.ed.doc.version, new[0], new[1], lines)
        return apply

    def region(self, data, frame):
        first, end, marks = data
        ed = self.ed
        left, top = frame.origin
        top -= ed.handle.scroll[1]
        def y(line):
            row = ed.rows.row(line) if line < ed.doc.lines else ed.rows.count
            return top + row * ed.lh
        lo, hi = y(first), y(end)
        if first == end:
            lo, hi = lo - 1, lo + 1
        elif hi <= lo:
            hi = lo + ed.lh
        full = frame.clip[0], lo, frame.clip[2], hi
        number = ed.numbers.number(min(first, ed.doc.lines-1))
        def reveal():
            if number is not None:
                ed.handle.jump(number, flash=False)
        if hi < frame.clip[1] or lo > frame.clip[3]:
            return Site(None, reveal=reveal)
        def x(line, column):
            return left + max(ed.gutter, ed.x(line, column) - ed.scroll_x)
        details = []
        for line, start, stop in marks:
            at = y(line)
            if frame.clip[1] - ed.lh < at < frame.clip[3] and not ed.rows.hidden(line):
                a = x(line, start)
                details.append((a, at + 1, max(a + 2, x(line, stop)), at + ed.lh - 1))
        return Site(full, tuple(details), reveal)
