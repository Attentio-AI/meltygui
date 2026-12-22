"""Wheel over either editor or the gap between them. Edits stay in memory."""
from bisect import bisect_left, bisect_right
from difflib import SequenceMatcher
from functools import lru_cache
from math import ceil

from meltygui import Source, columns, gui, imgui, os_window
from meltygui.rust import draw_editor

INK = {"insert": (.04, .72, .33, .55), "delete": (1., .12, .08, .52), "replace": (.09, .57, 1., .59)}


@lru_cache(maxsize=1)
def changes(a, av, b, bv):
    return SequenceMatcher(None, a.rows(0, a.lines), b.rows(0, b.lines)).get_opcodes()


def breaks(ed, height):
    # Split matching text at folds and where the viewport centre reaches either end stop.
    rows = ed.rows
    half = ceil(height / (2 * ed.lh))
    cuts = {rows.line(half), rows.line(rows.count - half)}
    cuts.update(line + 1 for fold in rows.closed(0) for line in fold)
    return sorted(cuts)


def boundaries(a, b, height):
    left, right = breaks(a, height), breaks(b, height)
    yield 0, 0, None
    for kind, i, j, p, q in changes(a.doc, a.doc.version, b.doc, b.doc.version):
        if kind == "equal":
            cuts = {x - i for x in left[bisect_right(left, i):bisect_left(left, j)]}
            cuts.update(y - p for y in right[bisect_right(right, p):bisect_left(right, q)])
            for d in sorted(cuts):
                yield i + d, p + d, None
        yield j, q, INK.get(kind)


def coordinates(ed, lines, height):
    edges = [ed.rows.before(i) * ed.lh for i in lines]
    limit = max(0, int(edges[-1] - height))
    offsets = [min(limit, max(0, y - height // 2)) for y in edges]
    return edges, offsets


def project(value, axis, other):
    if value <= 0:
        return other[0]
    i = bisect_right(axis, value)
    if i == len(axis):
        return other[-1]
    part = (value - axis[i - 1]) / (axis[i] - axis[i - 1])
    return other[i - 1] + part * (other[i] - other[i - 1])


class Comparison:
    layout = last = None

    def sync(self, cache, before, after):
        panes = {ed.source: (node, ed) for node, ed in cache.editors.items()}
        if before not in panes or after not in panes:
            return
        self.cache, self.panes = cache, (panes[before], panes[after])
        (first, a), (second, b) = self.panes
        rects = cache.window_rect(first), cache.window_rect(second)
        height = min(rect[3] for rect in rects)
        current = tuple(ed.pane.scroll_offset[1] for _, ed in self.panes)
        layout = height, *((ed, ed.doc.version, ed.rows.stamp, ed.rows.count, ed.lh) for _, ed in self.panes)
        if layout != self.layout:
            self.layout = layout
            i, j, self.ink = zip(*boundaries(a, b, height))
            self.left, x = coordinates(a, i, height)
            self.right, y = coordinates(b, j, height)
            self.axes = x, y
            self.distance = [0]
            for k in range(1, len(x)):
                self.distance.append(self.distance[-1] + max(x[k] - x[k - 1], y[k] - y[k - 1]))
            # Recover a saved point even inside a run where one coordinate is constant.
            self.position = project(sum(current), list(map(sum, zip(x, y))), self.distance)
            for node in (first, second, cache.graph.parent(first)):
                cache.imgui_input.vertical_scroll[node] = self.scroll
            self.scroll(0)
        elif current != self.last:
            # A scrollbar, search, caret or jump moved one editor.
            side = 0 if current[0] != self.last[0] else 1
            self.position = project(current[side], self.axes[side], self.distance)
            self.scroll(0)
        return rects

    def scroll(self, delta):
        self.position = min(self.distance[-1], max(0, self.position + delta))
        self.last = tuple(int(project(self.position, self.distance, axis) + .5) for axis in self.axes)
        for (node, ed), offset in zip(self.panes, self.last):
            if ed.pane.scroll_offset[1] != offset:
                ed.pane.scroll_offset = (0., float(offset))
                self.cache.wake(node)

    def ribbons(self, rects):
        if not rects:
            return
        (x, y, w, h), (u, v, _, k) = rects
        ox, oy = self.cache.origin
        left, right = x + w + ox, u + ox
        a, b = self.last
        start = min(bisect_right(self.left, a), bisect_right(self.right, b))
        stop = max(bisect_left(self.left, a+h), bisect_left(self.right, b+k))
        dl = imgui.get_window_draw_list()
        dl.push_clip_rect(left, oy + max(y, v), right, oy + min(y+h, v+k), True)
        for i in range(start, min(stop + 1, len(self.ink))):
            if self.ink[i]:
                dl.add_quad_filled(left, oy + y + self.left[i-1] - a, right, oy + v + self.right[i-1] - b,
                                   right, oy + v + self.right[i] - b, left, oy + y + self.left[i] - a, self.ink[i])
        dl.pop_clip_rect()


@gui
def editors(input_value, split: list, event=None):
    event.mouse_wheel()  # Include the gap in the shared gesture.
    with columns(("before", "after"), sizes=split or None, mins=(220, 220), padding=32) as panes:
        with panes.cell("before"):
            draw_editor(input_value[0], name="Before", fold_defaults=False)
        with panes.cell("after"):
            draw_editor(input_value[1], name="After", fold_defaults=False)
        split[:] = panes.sizes()


if __name__ == "__main__":
    from scroll_sample import revisions

    before_text, after_text = revisions()
    sources = Source(before_text, "before.py"), Source(after_text, "after.py")
    comparison = Comparison()

    @os_window(name="Shared position", app_id="meltygui-shared-position", width=1100, height=640, use_cache=False)
    def demo(cache=None):
        editors(sources)
        comparison.ribbons(comparison.sync(cache, *sources))
