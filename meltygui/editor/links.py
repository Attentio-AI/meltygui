"""Map paths and line edits to the existing Pane's content geometry.

Only line edits survive a frame. Always project through the current folds, scroll
and clip. A missing box still has a jump destination for F8.
"""
from bisect import bisect_left, bisect_right
from difflib import SequenceMatcher

from meltygui.model.source_model import Source
from meltygui.model.source_scope_model import Scope
from meltygui.model.tree_model import Branch


def owner(value):
    if isinstance(value, (Scope, Source)):
        return value.tree
    if isinstance(value, Branch):
        return value


def literal(branch, parts):
    """Use the same splice-aware range that will receive a property edit."""
    tree, node = branch.tree, branch.entry()
    for key in parts:
        found = tree.source.native.tree_find(node, key) if node >= 0 else None
        if found is None:
            return
        node = found[0]
    return tree.where(branch.path + parts[:-1], key, node)


def changes(left, right):
    """One pair of ranges per changed line, empty ranges are insertion points."""
    for kind, i, end, j, stop in SequenceMatcher(None, left, right).get_opcodes():
        if kind == 'equal':
            continue
        while i < end or j < stop:
            a = left[i] if i < end else ''
            b = right[j] if j < stop else ''
            prefix = 0
            limit = min(len(a), len(b))
            while prefix < limit and a[prefix] == b[prefix]:
                prefix += 1
            suffix = 0
            while prefix + suffix < limit and a[-suffix-1] == b[-suffix-1]:
                suffix += 1
            yield ('insert' if i == end else 'delete' if j == stop else 'change',
                   (i, prefix, len(a) - suffix, i == end), (j, prefix, len(b) - suffix, j == stop))
            i += i < end
            j += j < stop


def compare(stamp):
    lines = []
    for store, version in stamp:
        if store.version != version:
            return ()
        lines.append(store.texts(0, store.lines))
    return tuple(changes(*lines))


class Comparison:
    """One version pair. Large jobs may finish late, only the current one is read."""
    def __init__(self, cache, pages):
        self.stamp = tuple((p.doc.store, p.doc.version) for p in pages)
        self.pending = None
        self.edits = ()
        if self.stamp[0] == self.stamp[1]:
            return
        if all(store.lines < 180 and store.size < 16000 for store, _ in self.stamp):
            self.edits = compare(self.stamp)
        else:
            from meltygui.core.runtime.background import Background
            self.pending = Background.submit_io(compare, self.stamp)
            node = pages[0].node
            self.pending.add_done_callback(lambda done: None if done.cancelled() else cache.wake(node))

    def close(self):
        if self.pending:
            self.pending.cancel()

    def visible(self, pages):
        if self.pending and self.pending.done():
            self.edits = self.pending.result()
            self.pending = None
        if not self.edits:
            return
        indices = set()
        for side, page in enumerate(pages, 1):
            first, last = page.bounds()
            def line(edit):
                return edit[side][0]
            indices.update(range(bisect_left(self.edits, first, key=line),
                                 bisect_right(self.edits, last, key=line)))
        for i in sorted(indices):
            kind, first, second = self.edits[i]
            a, b = pages[0].project(*first), pages[1].project(*second)
            if a[0] or b[0]:
                yield i, kind, a, b

class Page:
    def __init__(self, cache, node):
        self.node = node
        self.pane = cache.link_panes[node]
        self.x, self.y = cache.position(node)
        self.clip = cache.graph.clip_rect(node)
        self.ed = self.pane.ed
        self.doc = self.ed.doc

    def bounds(self):
        top = self.y - self.pane.scroll[1]
        first, last = ((y-top) // self.pane.line_height for y in self.clip[1::2])
        line = self.ed.rows.line
        return line(max(0, int(first)-1)), line(int(last)+1)+1
    def field(self, span):
        line, start = self.doc.place(span[0])
        last, end = self.doc.place(span[1])
        return self.project(line, start, end if line == last else len(self.doc.line(line)))

    def project(self, line, first, end, gap=False):
        pane, ed = self.pane, self.ed
        target = min(line, self.doc.lines - 1)
        number = ed.numbers.number(target)
        jump = (pane, number, first) if number is not None else None
        if ed.rows.hidden(target):
            return None, jump, None
        row = pane.rows if line > target else ed.rows.row(line)
        height = pane.line_height
        sx, sy = pane.scroll
        y = self.y + row * height - sy
        l, t, r, b = self.clip
        bottom = min(b, y + (2 if gap else height - 1))
        top = max(t, y - 2 if gap else y + 1)
        if top >= bottom:
            return None, jump, None
        x = self.x - sx
        low = x + ed.x(target, first)
        high = low + 12 if gap else max(low + 4, x + ed.x(target, end))
        left = max(l, self.x + ed.gutter, low - 2)
        right = min(r, high + 2)
        if left >= right:
            return None, jump, None
        # Send a stroke beneath any following code before it curves away.
        edge = self.x + ed.gutter
        tail = min(r, x + ed.x(target, len(self.doc.line(target))) + 8) if not gap else min(r, edge + 160)
        return (left, top, right, bottom), jump, (max(l, self.x + 3), tail)
