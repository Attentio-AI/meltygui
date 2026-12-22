"""Wheel either version, even across the empty side of a change. Edit freely."""
from bisect import bisect_left, bisect_right
from difflib import SequenceMatcher
from functools import lru_cache
from itertools import pairwise
from operator import itemgetter

from meltygui import Source, columns, gui, imgui, os_window
from meltygui.core.input.event import SCROLL, WHEEL
from meltygui.rust import draw_editor


def checkpoints(a, b):
    """Keep one unique matching line per block, in order."""
    a, b = a.split('\n'), b.split('\n')
    sample = set(a[15::32])

    def unique(rows):
        seen = {}
        for i, row in enumerate(rows):
            if row in sample:
                seen[row] = -1 if row in seen else i
        return seen

    left, right = unique(a), unique(b)
    points = [(0, 0)]
    for i in range(15, len(a), 32):
        x, y = points[-1]
        j = right.get(a[i], -1)
        if left[a[i]] < 0 or j <= y:
            # In repeated text trust a whole block at the last known offset.
            j = y + i - x
            if a[i:i+32] != b[j:j+32]:
                continue
        points.append((i, j))
    return points + [(len(a), len(b))]


def changes(editors, versions, start, end):
    def sample(ed, low, high):
        def text(i, j):
            if ed.rows.runs:
                return [ed.doc.line(n) for n in ed.rows.span(i, j)]
            return ed.doc.rows(i, j - i)

        if not ed.doc.size:
            return [], lambda i: 0
        # No landmarks for a long stretch. Treat the unseen middle as changed.
        if high - low > 192:
            lines = text(low, low + 96) + [object()] + text(high - 96, high)
            return lines, lambda i: low + i if i <= 96 else high + i - len(lines)
        return text(low, high), lambda i: low + i

    (a, left), (b, right) = (sample(*args) for args in zip(editors, start, end))
    if a == b:
        return []
    return [(kind, (left(i), right(p)), (left(j), right(q)))
            for kind, i, j, p, q in SequenceMatcher(None, a, b).get_opcodes() if kind != 'equal']


def project(path, pos, side=None, delta=0):
    """Walk the longer edge of each segment, or locate a thumb/keyboard jump."""
    if side is not None:
        if pos[side] == 0:
            return path[0]
        if pos[side] == path[-1][side]:
            return path[-1]
    if delta < 0:
        path = path[::-1]
    for a, b in pairwise(path):
        if a == b:
            continue
        dx, dy = b[0] - a[0], b[1] - a[1]
        if side is None:
            if (sum(b) - sum(pos)) * delta <= 0:
                continue
            axis = int(abs(dy) > abs(dx))
            target = pos[axis] + delta
            if (target - b[axis]) * delta > 0:
                delta, pos = target - b[axis], b
                continue
        else:
            axis, target = side, pos[side]
            if target > b[axis] or (target == b[axis] and pos[1-axis] > b[1-axis]):
                continue
            if b[axis] == a[axis]:
                return tuple(max(x, y) for x, y in zip(pos, a))
        t = (target - a[axis]) / (b[axis] - a[axis])
        return round(a[0] + t * dx), round(a[1] + t * dy)
    return path[-1]


class Diff:
    def __init__(self, before, after):
        self.sources = Source(before, 'before.py'), Source(after, 'after.py')
        self.changes = lru_cache(12)(changes)
        self.points = checkpoints(before, after)
        self.versions = (0, 0)
        self.pos = None
        self.remainder = 0.

    def update(self):
        for side, source in enumerate(self.sources):
            edits = source.since(self.versions[side])
            if edits is None:
                self.points = checkpoints(*(s.text for s in self.sources))
                break
            for _, edit, *_ in edits:
                # Retire touched checkpoints. Unchanged text moves with the splice.
                lo = bisect_left(self.points, edit.line, lo=1, key=itemgetter(side))
                hi = bisect_right(self.points, edit.line + edit.gone, lo=lo, key=itemgetter(side))
                del self.points[lo:hi]
                shift = edit.came - edit.gone
                if shift:
                    dx, dy = (0, shift) if side else (shift, 0)
                    self.points[lo:] = [(x + dx, y + dy) for x, y in self.points[lo:]]
        self.versions = tuple(s.head for s in self.sources)

    def nearby(self, side, margin=0):
        """Find both ends even when neither end of the hunk is on screen."""
        ed = self.editors[side]
        y = self.pos[side]
        def key(point):
            return ed.rows.before(point[side]) * ed.lh

        lo = max(0, bisect_left(self.points, y - margin, key=key) - 1)
        hi = bisect_right(self.points, y + self.height + margin, key=key) + 1
        rows = [tuple(e.rows.before(i) for e, i in zip(self.editors, point))
                for point in self.points[lo:hi]]
        versions = tuple((e.doc.version, e.rows.stamp) for e in self.editors)
        # Keep every checkpoint as a vertex. Its slope must survive a change of viewport.
        hunks, path = [], [rows[0]]
        for a, b in pairwise(rows):
            local = self.changes(self.editors, versions, a, b)
            hunks.extend(local)
            for _, start, end in local:
                path.extend((start, end))
            path.append(b)
        return hunks, [tuple(max(0, min(int(e.rows.count * e.lh - self.height),
                                        int(r * e.lh - self.height / 2)))
                             for e, r in zip(self.editors, point)) for point in path]

    def move(self, pos):
        for node, ed, y in zip(self.nodes, self.editors, pos):
            if ed.handle.scroll[1] != y:
                ed.pane.scroll_offset = (0., y)
                self.cache.invalidate_id(node)
        self.pos = pos

    def wheel(self, position, delta):
        router = self.cache.imgui_input
        left, top, right, bottom = self.gap
        x, y = position
        gap = left <= x <= right and top <= y <= bottom and not self.cache.focus.stack
        if not delta[1] or not gap and router.owner(router.hit(position), SCROLL | WHEEL) not in self.nodes:
            return False
        motion = delta[1] + self.remainder
        step = round(motion)
        self.remainder = motion - step
        if step:
            _, path = self.nearby(0, abs(step))
            self.move(project(path, self.pos, delta=step))
        return True

    def draw(self, cache):
        panes = {ed.source: node for node, ed in cache.editors.items()}
        if not all(s in panes for s in self.sources):
            return
        self.cache = cache
        self.nodes = tuple(panes[s] for s in self.sources)
        self.editors = tuple(cache.editors[n] for n in self.nodes)
        (x, y, w, h), (u, v, _, k) = map(cache.window_rect, self.nodes)
        self.height = min(h, k)
        cache._scroll_handler = self.wheel
        previous, self.pos = self.pos, tuple(e.handle.scroll[1] for e in self.editors)
        self.update()
        side = int(previous is not None and previous[1] != self.pos[1])
        hunks, path = self.nearby(side)
        if previous and previous != self.pos:
            self.move(project(path, self.pos, side))
        ox, oy = cache.origin
        left, right = x + w + ox, u + ox
        dl = imgui.get_window_draw_list()
        self.gap = left, oy + max(y, v), right, oy + min(y + h, v + k)
        dl.push_clip_rect(*self.gap, True)
        ink = {'insert': (.04, .72, .33, .55), 'delete': (1., .12, .08, .52), 'replace': (.09, .57, 1., .59)}
        a, b = self.editors
        top, other = oy + y - self.pos[0], oy + v - self.pos[1]
        for kind, (i, p), (j, q) in hunks:
            dl.add_quad_filled(left, top + i * a.lh, right, other + p * b.lh,
                               right, other + q * b.lh, left, top + j * a.lh, ink[kind])
        dl.pop_clip_rect()


@gui
def compare(input_value, split: list):
    with columns(('before', 'after'), sizes=split or None, mins=238, padding=30) as panes:
        with panes.cell('before'):
            draw_editor(input_value.sources[0], name='Before')
        with panes.cell('after'):
            draw_editor(input_value.sources[1], name='After')
        split[:] = panes.sizes()


if __name__ == '__main__':
    from scroll_sample import revisions
    diff = Diff(*revisions())

    @os_window(name='Nearby diff', app_id='meltygui-nearby-diff', width=1100, height=520, use_cache=False)
    def demo(cache=None):
        compare(diff)
        diff.draw(cache)
