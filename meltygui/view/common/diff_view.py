"""Compare two editable Sources and give each visible change to a marker."""
from difflib import SequenceMatcher
from itertools import pairwise
from typing import NamedTuple
from weakref import ref

from meltygui import columns, gui, imgui
from meltygui.core.runtime.background import Background
from meltygui.model.source_model import Source
from meltygui.model.source_scope_model import Scope
from meltygui.rust import draw_editor

COLORS = {'insert': (.12, 1., .56), 'delete': (1.25, .25, .12), 'replace': (.24, .56, 1.4)}


class Span(NamedTuple):
    """Half-open source lines, the editor's bounds and the two displayed edges in overlay pixels."""
    source: Source
    first: int
    stop: int
    box: tuple
    top: float
    bottom: float


def edits(old, new):
    """Unique lines still in order give exact matches in one pass."""
    positions = {text: i for i, text in enumerate(new)}
    pairs = [(i, positions[text]) for i, text in enumerate(old) if text in positions]
    if len(positions) != len(new) or any(j >= k for (_, j), (_, k) in pairwise(pairs)):
        # A repeated suffix can have no unique line to anchor the match.
        i, j = len(old), len(new)
        while i and j and old[i - 1] == new[j - 1]:
            i -= 1
            j -= 1
        yield from SequenceMatcher(None, old[:i], new[:j], autojunk=j > 512).get_opcodes()
        if i < len(old):
            yield 'equal', i, len(old), j, len(new)
        return

    # Adjacent matches bound each gap. Include both file edges.
    a = b = 0
    for (i, j), (u, v) in pairwise([(-1, -1), *pairs, (len(old), len(new))]):
        if u == i + 1 and v == j + 1:
            continue
        if a <= i:
            yield 'equal', a, i + 1, b, j + 1
        kind = 'insert' if u == i + 1 else 'delete' if v == j + 1 else 'replace'
        yield kind, i + 1, u, j + 1, v
        a, b = u, v
    if a < len(old):
        yield 'equal', a, len(old), b, len(new)


def changes(left, right):
    return list(edits(left.text().split('\n'), right.text().split('\n')))


class Alignment:
    """The shared position in rows. Shorter sides pause at the end of a change."""

    def __init__(self):
        self.stamp = self.targets = self.pending = None
        self.place = 0.

    def compare(self, stamp, panes, cache):
        # One outstanding comparison per pair. A worker never holds the view or its panes.
        docs = [source.native for source, _, _ in stamp]
        ops = None
        if self.pending:
            revision, job = self.pending
            if not job.done():
                return False
            self.pending = None
            if revision == stamp:
                ops = job.result()
        if ops is None:
            if sum(d.lines for d in docs) > 4096 or sum(d.size for d in docs) > 262144:
                owner, node = ref(cache), cache.current

                def ready(_):
                    window = owner()
                    if window is not None:
                        window.wake(node)

                job = Background.submit_io(changes, *docs)
                self.pending = stamp, job
                job.add_done_callback(ready)
                return False
            ops = changes(*docs)
        self.blocks = []
        start = 0
        for tag, a, b, c, d in ops:
            spans = []
            for pane, doc, lo, hi in zip(panes, docs, (a, c), (b, d)):
                spans.append(tuple(pane.row(i + 1) if i < doc.lines else pane.rows for i in (lo, hi)))
            length = max(y - x for x, y in spans)
            self.blocks.append((start, length, tag, spans, ((a, b), (c, d))))
            start += length
        return True

    def locate(self, side, row, near=0.):
        for start, length, _, spans, _ in self.blocks:
            first, end = spans[side]
            if row < end:
                return start + row - first
            if row == end and end - first < length:
                return min(max(near, start + end - first), start + length)
        return start + length

    def project(self):
        for start, length, _, spans, _ in self.blocks:
            if self.place <= start + length:
                return [min(first + self.place - start, end) for first, end in spans]

    def follow(self, sources, panes, boxes, cache):
        stamp = [(s, s.head, p.rows) for s, p in zip(sources, panes)]
        scrolls = [p.scroll[1] for p in panes]
        heights = [p.line_height for p in panes]
        if stamp != self.stamp or self.targets is None:
            if not self.compare(stamp, panes, cache):
                self.targets = None
                return False
            anchors = [self.locate(i, scrolls[i] / heights[i], self.place)
                       for i in (0, 1) if self.targets is None or stamp[i] != self.stamp[i]]
            self.place = max(anchors)
            self.stamp = stamp
        elif scrolls != self.targets:
            side = 0 if scrolls[0] != self.targets[0] else 1
            self.place = self.locate(side, scrolls[side] / heights[side], self.place)
        self.panes = panes
        self.limits = [max(0, int(p.rows * h - box[3])) for p, h, box in zip(panes, heights, boxes)]
        self.end = max(self.locate(i, self.limits[i] / heights[i]) for i in (0, 1))
        self(0.)
        return True

    def __call__(self, dy):
        if dy and self.targets is None:
            return False
        previous = self.place
        self.place = min(max(previous + dy / self.panes[0].line_height, 0.), self.end)
        self.targets = [min(round(r * p.line_height), limit)
                        for r, p, limit in zip(self.project(), self.panes, self.limits)]
        for pane, target in zip(self.panes, self.targets):
            pane.scroll_to(target)
        return self.place != previous


@gui(listen=(), through=True, no_save=('alignment',))
def compare(before, after, mark, alignment: Alignment, cache=None):
    sides = before, after
    boxes = [side.here for side in sides]
    if not all(boxes):
        return
    panes = [side.state.pane if side.state is not None else None for side in sides]
    sources = [side.input_value for side in sides]
    if not all(panes) or not all(isinstance(s, Source) and getattr(s, 'loaded', True) for s in sources):
        alignment.targets = None
        return
    if not alignment.follow(sources, panes, boxes, cache):
        return
    for _, _, kind, spans, lines in alignment.blocks:
        if kind == 'equal':
            continue
        ends = []
        for source, pane, box, rows, limits in zip(sources, panes, boxes, spans, lines):
            y = box[1] - pane.scroll[1]
            ends.append(Span(source, *limits, box, *(y + row * pane.line_height for row in rows)))
        if max(s.bottom for s in ends) >= boxes[0][1] and min(s.top for s in ends) <= boxes[0][1] + boxes[0][3]:
            mark(kind, *ends)


def draw_ribbon(kind, old, new):
    color = COLORS[kind]
    ink = imgui.get_window_draw_list()
    left, right = old.box[0] + old.box[2], new.box[0]
    edges = []
    for span in (old, new):
        x, y, w, h = span.box
        a, b = span.top, span.bottom
        seam = a == b
        if seam:
            a, b = a - 1, b + 1
        edges.append((a, b))
        ink.push_clip_rect(x, y, x + w, y + h, True)
        ink.add_rect_filled(x, a, x + w, b, (*color, .56 if seam else .042))
        ink.pop_clip_rect()
    (a, b), (c, d) = edges
    x, top, bottom = left, a, b
    for step in range(1, 13):
        t = step / 12
        s = t * t * (3 - 2 * t)
        u, high, low = left + t * (right - left), a + s * (c - a), b + s * (d - b)
        ink.add_quad_filled(x, top, u, high, u, low, x, bottom, (*color, .15))
        x, top, bottom = u, high, low


@gui(no_save=('alignment',))
def draw_diff(before: Source | Scope, after: Source | Scope, mark=draw_ribbon, split=None, draw_state=None, *, alignment: Alignment):
    """Edit two Sources side by side. Call mark(kind, old, new) for each visible change.
    The old and new spans carry source, first, stop, box, top and bottom.
    Line ranges are zero-based and exclude stop. Edits update each Source
    directly. The returned change flag refers to the first Source.
    """
    old = before.file if isinstance(before, Scope) else before
    new = after.file if isinstance(after, Scope) else after
    with columns(('before', 'gap', 'after'), sizes=split, fixed=(None, 72, None), padding=0) as panes:
        with panes.cell('before'):
            changed, value, a = draw_editor(old if old is not None else '',
                                            editable=not getattr(old, 'fixed', False),
                                            fold_defaults=False, on_scroll=alignment, return_extras=True)
        with panes.cell('after'):
            _, _, b = draw_editor(new if new is not None else '',
                                  editable=not getattr(new, 'fixed', False),
                                  fold_defaults=False, on_scroll=alignment, return_extras=True)
        sizes = panes.sizes()
        if sizes != split:
            draw_state.split = sizes
    compare(a, b, mark, alignment, left=0., top=0.)
    return changed, before if isinstance(before, Scope) else value
