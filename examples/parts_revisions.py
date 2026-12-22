"""Two editors on two versions of a text, and one ordinary view that joins what differs.

    .venv/bin/python examples/parts_revisions.py

Both panes are the stock editor. `changes` is one more call in the app, drawn over them
(`through=True`). It asks where each editor has drawn its lines (`shown`), tints what differs,
joins it across the divider and scrolls the two together (`spot.scroll`).

One number holds both panes: `Walk.u`, a place in the alignment of the two texts. An equal line
advances both sides, a line only one text has advances that side alone. So a pane without the
lines waits while the other passes through them, whichever of the two is scrolled.

Try: scroll the right pane through the 72 `toe` lines. In the middle move the pointer to the left
pane, scroll on, then back up to the top. Go on down past the 47 `legacy` lines. Type in either.
"""
from bisect import bisect_right
from difflib import SequenceMatcher

from meltygui import Source, columns, gui, imgui, os_window, shown, where
from meltygui.rust import draw_editor

# Levers: (r, g, b) of each kind of change, above 1 for HDR light, and how much of it a fill and an edge show.
TINTS = {'replace': (0.35, 0.65, 1.7), 'insert': (0.25, 1.5, 0.5), 'delete': (1.8, 0.35, 0.3)}
FILL, EDGE = 0.04, 0.45
SLICE = 2.0                         # width in pixels of the strips a ribbon is filled with
STILL = 0.02                        # lines a pane may be off its place before that counts as a scroll
JUMP = 0.5                          # of a pane's height: a longer move in one run is a jump (Ctrl+Home, find)


def points(name, n):
    return [f'{name}_{i+1:02} = {(i + 1) / (n + 1):.4f}' for i in range(n)]


def revisions():
    """The sample: an old text with 47 `legacy` lines the new one lacks, a new one with 72 `toe` lines."""
    head = ['"""Camera response"""', 'EXPOSURE = 1.0', 'GAMMA = 1.2', 'WHITE = 4.0', '']
    first = ['', 'def exposure(signal):', '    return signal * EXPOSURE', '', '']
    second = ['', 'def exposure(signal):', '    scaled = signal * EXPOSURE',
              '    return max(0, scaled) ** GAMMA', '', '']
    gate = ['SHADOW_END = 0.25', '']
    bridge = ['', 'def blend(a, b, f):', '    return a + f * (b - a)', '', 'MID_START = 0.3']
    common = bridge + points('mid', 34) + ['MID_END = 0.68', '']
    tail = ['', 'HIGHLIGHT_START = 0.7'] + points('highlight', 39) + [
        '', 'def finish(signal):', '    return min(WHITE, exposure(signal))', '', 'OUTPUT = finish(1.0)']
    old = head + first + points('shadow', 23) + gate + common + points('legacy', 47) + tail
    new = head + second + points('shadow', 23) + gate + points('toe', 72) + common + tail
    new[1] = 'EXPOSURE = 1.5'
    return '\n'.join(old) + '\n', '\n'.join(new) + '\n'


# --- the alignment: plain Python, no drawing ----------------------------------
class Alignment:
    """Two texts as one walk of length `knots[-1][0]`. `knots` are (u, old line, new line) where the
    ranges of the diff meet and straight in between. A replaced range is as long as its longer side."""

    def __init__(self, old, new):
        a, b = old.split('\n'), new.split('\n')
        self.lines = len(a), len(b)
        self.ranges = SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
        self.knots = [(0.0, 0, 0)]
        for _, _, left, _, right in self.ranges:
            u, l, r = self.knots[-1]
            self.knots.append((u + max(left - l, right - r), left, right))

    def at(self, u):
        """(old line, new line) at `u`."""
        index = min(max(bisect_right(self.knots, u, key=lambda knot: knot[0]), 1), len(self.knots) - 1)
        (u0, l0, r0), (u1, l1, r1) = self.knots[index - 1], self.knots[index]
        return l0 + (u - u0) * ((l1 - l0) / (u1 - u0)), r0 + (u - u0) * ((r1 - r0) / (u1 - u0))

    def first(self, side, line):
        """The first `u` at which `side` (0 old, 1 new) is at `line`."""
        for before, after in zip(self.knots, self.knots[1:]):
            low, high = before[side + 1], after[side + 1]
            if low <= line <= high:
                return before[0] + (after[0] - before[0]) * ((line - low) / (high - low) if high > low else 0.0)
        return self.knots[-1][0] if line > 0 else 0.0

    def nearest(self, tops):
        """The `u` whose two lines are closest to `tops`: exact for a pair the walk passes through."""
        places = [self.first(side, tops[side]) for side in (0, 1)] + [knot[0] for knot in self.knots]
        return min(places, key=lambda u: sum(abs(line - top) for line, top in zip(self.at(u), tops)))


class Walk:
    """Where the two panes are in the alignment: `u`, and `tops`, the line at each one's top edge as last put."""

    def __init__(self):
        self.texts = self.alignment = self.tops = None
        self.u = 0.0

    def read(self, old, new):
        """Compare the texts again when one changed. The panes stay, so `u` is looked up from them."""
        if self.texts != (old, new):
            self.texts, self.alignment = (old, new), Alignment(old, new)
            if self.tops is not None:
                self.u = self.alignment.nearest(self.tops)

    def follow(self, tops, room):
        """The panes are at `tops` and show `room` lines each: where they go, None when neither was scrolled.
        The one someone scrolled moves `u` by as much. After a jump it stays and the other comes to it."""
        if self.tops is None:
            self.u = self.alignment.nearest(tops)
        else:
            by, side = max(((now - put, side) for side, (now, put) in enumerate(zip(tops, self.tops))),
                           key=lambda move: abs(move[0]))
            if abs(by) < STILL:
                return None
            self.u = self.alignment.first(side, tops[side]) if abs(by) > JUMP * room[side] else self.u + by
        ends = [max(count - rows, 0.0) for count, rows in zip(self.alignment.lines, room)]
        last = max(self.alignment.first(side, end) for side, end in enumerate(ends))
        self.u = min(max(self.u, 0.0), last)
        return tuple(min(line, end) for line, end in zip(self.alignment.at(self.u), ends))


# --- the relation: one view over both editors ---------------------------------
class Pane:
    """One editor as `changes` sees it: its frame, the lines it has drawn and the one nearest its top edge."""

    def __init__(self, source):
        self.lines = sorted((spot for spot in shown(source) if len(spot.value) == 2), key=lambda spot: spot.value[1])
        self.frame = next(iter(where(source, draw_editor)), None)
        if self.lines and self.frame:
            self.near = min(self.lines, key=lambda spot: abs(spot.y - self.frame.y))
            self.high = self.near.height
            self.top = self.near.value[1] + (self.frame.y - self.near.y) / self.high
            self.room = self.frame.height / self.high
            self.gone = 0                           # pixels `go` scrolled: the spots are where they were before

    def go(self, top):
        """Scroll by whole pixels until line `top` is at the top edge."""
        self.gone = round((top - self.top) * self.high)
        if self.gone:
            self.near.scroll(0.0, self.gone)
        self.top += self.gone / self.high

    def y(self, line):
        """The top of `line` now. Out of sight it follows from the drawn line before it, in a fold it is the fold's end."""
        after = bisect_right(self.lines, line, key=lambda spot: spot.value[1])
        near = self.lines[max(after - 1, 0)]
        y = near.y + (line - near.value[1]) * self.high
        return (min(y, self.lines[after].y) if 0 < after < len(self.lines) else y) - self.gone


def ribbon(draw, x0, x1, a, b, fill, edge):
    """The span `a` at x0 joined to the span `b` at x1."""
    count = max(int((x1 - x0) / SLICE), 1)
    wide = (x1 - x0) / count
    for i in range(count):
        t = (i + 0.5) / count
        t *= t * (3.0 - 2.0 * t)
        draw.add_rect_filled(x0 + i * wide, a[0] + (b[0] - a[0]) * t, x0 + (i + 1) * wide, a[1] + (b[1] - a[1]) * t, fill)
    third = (x1 - x0) / 3.0
    for y0, y1 in zip(a, b):
        draw.add_bezier_cubic(x0, y0, x0 + third, y0, x1 - third, y1, x1, y1, edge, 1.0)


@gui(through=True, no_save=('walk',))
def changes(input_value: Source, new: Source, old_text: str, new_text: str, walk: Walk):
    """What differs between two texts, over the editors that show them, and the two scrolled as one."""
    left, right = panes = Pane(input_value), Pane(new)
    if not all(pane.lines and pane.frame for pane in panes):
        return
    walk.read(old_text, new_text)
    goal = walk.follow((left.top, right.top), (left.room, right.room))
    if goal is not None:
        for pane, top in zip(panes, goal):
            pane.go(top)
        walk.tops = left.top, right.top

    draw = imgui.get_window_draw_list()
    a, b = left.near, right.near                    # their x and width are every line's
    y, bottom = left.frame.y, left.frame.y + left.frame.height
    draw.push_clip_rect(a.x, y, b.x + b.width, bottom, True)
    for kind, l0, l1, r0, r1 in walk.alignment.ranges:
        ends = (left.y(l0), left.y(l1)), (right.y(r0), right.y(r1))
        if kind == 'equal' or not any(low <= bottom and high >= y for low, high in ends):
            continue
        fill, edge = (*TINTS[kind], FILL), (*TINTS[kind], EDGE)
        for spot, (low, high) in zip((a, b), ends):
            draw.add_rect_filled(spot.x, low, spot.x + spot.width, high, fill)
            for line in {low, high}:
                draw.add_line(spot.x, line, spot.x + spot.width, line, edge, 1.0)
        ribbon(draw, a.x + a.width, b.x, *ends, fill, edge)
    draw.pop_clip_rect()


# --- the app ------------------------------------------------------------------
if __name__ == '__main__':
    old, new = (Source(text, None) for text in revisions())

    @os_window(name='Revisions', app_id='meltygui-parts-revisions', width=1180, height=760)
    def app(split: list):
        with columns(('old', 'new'), sizes=split or None, padding=0) as panes:
            with panes.cell('old'):
                draw_editor(old, fold_defaults=False)
            with panes.cell('new'):
                draw_editor(new, fold_defaults=False)
            split[:] = panes.sizes()
        changes(old, new, old.text, new.text, left=0.0, top=0.0)
