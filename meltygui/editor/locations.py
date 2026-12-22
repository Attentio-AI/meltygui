"""Compose a Source path with the editor's own column, fold and scroll maps."""
from bisect import bisect_right

from meltygui.core.rendering.locations import Span


class Text:
    prefix = ()

    def __init__(self, editor):
        self.ed = editor
        self.root = editor.source

    def extents(self, height):
        """Skip collapsed interiors even when one fold covers millions of changes."""
        ed = self.ed
        top = ed.handle.scroll[1]
        first = int(top // ed.lh)
        last = min(int((top + height) // ed.lh), ed.rows.count - 1)
        low, high = ed.rows.line(first), ed.rows.line(last)
        if high - low == last - first:
            yield low + 1, high + 1
            return
        previous = low
        for row in range(first + 1, last + 1):
            line = ed.rows.line(row)
            if line != previous + 1:
                yield low + 1, previous + 1
                low = line
            previous = line
        yield low + 1, high + 1

    def span(self, path):
        if isinstance(path, Span):
            return path
        tree = self.root.grown
        if not path or tree is None or tree.shape is None:
            return
        node = 0
        for key in path:
            found = self.root.native.tree_find(node, key)
            if found is None:
                return
            node = found[0]
        offsets = tree.where(path[:-1], key, node)
        if offsets is not None:
            a, b = map(self.ed.doc.place, offsets)
            return Span(a[0] + 1, a[1], b[0] + 1, b[1])

    def at(self, x, y):
        """Deepest key at a point, including children of closed branches."""
        ed, native = self.ed, self.root.native
        if x < ed.gutter or y + ed.handle.scroll[1] >= ed.rows.count * ed.lh:
            return
        line, column = ed.spot(x, y, ed.handle.scroll[1])
        point = line, column
        tree = self.root.grown
        if tree is None or tree.version != self.root.head:
            return Span(line + 1, column, line + 1, column)
        node, path, best = 0, (), None
        while count := native.tree_count(node):
            def entry(i):
                key = native.tree_keys(node, i, 1)[0]
                child = native.tree_find(node, key)[0]
                return key, child, native.tree_span(child)

            index = bisect_right(range(count), point, key=lambda i: entry(i)[2][:2]) - 1
            if index < 0:
                break
            key, child, span = entry(index)
            # Parameters and locals can share the same def header.
            if key == 'locals' and index and line == span[0]:
                key, child, span = entry(index - 1)
            path += (key,)
            if span[:2] <= point <= span[2:4]:
                best = path
            node = child
        return best or Span(line + 1, column, line + 1, column)

    def where(self, span, width, height):
        """A local rectangle and why it is approximate, if hidden."""
        line, col, last, end = span
        ed = self.ed
        gap = (line, col) == (last, end)
        if last > line and end == 0:
            last -= 1
            end = None
        line -= 1
        last -= 1
        y = ed.rows.row(line) * ed.lh - ed.handle.scroll[1]
        bottom = (ed.rows.row(last) + 1) * ed.lh - ed.handle.scroll[1]
        left = min(ed.gutter + 1, width)
        if y >= height or bottom <= 0:
            edge = height - 5 if y >= height else 1
            return (left, edge, left + 14, edge + 4), 'below' if y >= height else 'above'
        if ed.rows.hidden(line):
            # The clickable badge is already measured in the painted block.
            row = ed.rows.row(line)
            for block, _, top, count in ed.shown:
                if top <= row < top + count:
                    for at, low, high, _, _ in ed.spots.get(block.key, ()):
                        if at == row - top and left <= low < width:
                            return (low, y + 2, high, y + ed.lh - 2), 'fold'
            return (left, y + ed.lh - 3, left + 14, y + ed.lh - 1), 'fold'
        if gap and not col:
            return (left, y, left + 12, y + 2), ''
        x = ed.x(line, col) - ed.scroll_x
        if gap and 0 <= x < width:
            return (x, y + ed.lh / 2 - 1, x + 3, y + ed.lh / 2 + 1), ''
        if last != line:
            return (left, y + 1, width - 6, bottom - 1), ''
        if end is None:
            end = ed.doc.end(line) - ed.doc.start(line)
        right = max(x + 3, ed.x(line, end) - ed.scroll_x)
        if x >= width or right < left:
            edge = width - 6 if x >= width else left
            return (edge, y + 2, edge + 4, bottom - 2), 'side'
        return (max(left, x - 2), y + 1, right + 2, bottom - 1), ''

    def tail(self, span):
        """Exit below any code following this field on the same row."""
        if span.line == span.last:
            line = span.line - 1
            end = self.ed.doc.end(line) - self.ed.doc.start(line)
            if end > span.end:
                return self.ed.x(line, end) - self.ed.scroll_x + 8
        return 0.

    def reveal(self, cache, node, span):
        number = self.ed.numbers.number(span.line - 1)
        if number is not None:
            self.ed.handle.jump(number, column=span.col)
