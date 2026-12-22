"""Scroll or edit either revision. The other follows through every change, and reversing retraces it."""

if __name__ == "__main__":
    import os
    from pathlib import Path

    for kind in ("CACHE", "CONFIG", "DATA", "STATE"):
        home = Path(__file__).resolve().parents[1] / ".essential" / "revision_pairs" / kind
        os.environ.setdefault(f"XDG_{kind}_HOME", str(home))

from difflib import SequenceMatcher

import numpy as np

from meltygui import Source, columns, gui, imgui, os_window
from meltygui.rust import draw_editor
from meltygui.state.editor_state import EditorState

try:
    from .color_pairs import subjects
except ImportError:
    from color_pairs import subjects

RATE = 4.       # the following pane moves at most this many times faster, while shared lines last
WHEEL = 40.     # pixels a wheel step over the gutter travels, as over a pane
INKS = {"insert": (.05, .42, .16), "delete": (.62, .07, .05), "replace": (.55, .33, .04)}


def points(name, n):
    return [f'{name}_{i+1:02} = {(i + 1) / (n + 1):.4f}' for i in range(n)]


def revisions():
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


def compare(old, new):
    """[(kind, first, last, first, last)] of the lines, equal runs included."""
    return SequenceMatcher(None, old.split('\n'), new.split('\n'), autojunk=False).get_opcodes()


def route(changes, view, reach):
    """Matching scroll offsets of both panes, each strictly rising: a change's extra length is spread
    over the shared lines around it. `changes` and `view` are in pixels, `reach` the last offsets."""
    if min(reach) <= 0:
        return np.array([[0., max(r, 0.)] for r in reach])
    corners, spare = [(0., 0.)], [abs((b - a) - (d - c)) / (2 * (RATE - 1)) if kind != "equal" else 0.
                                  for kind, a, b, c, d in changes]
    for i, (kind, a, b, c, d) in enumerate(changes):
        if kind == "equal":
            before, after = (spare[j] if 0 <= j < len(spare) else 0. for j in (i - 1, i + 1))
            fit = min(1., (b - a) / max(before + after, 1.))
            corners += [(a + before * fit, c + before * fit), (b - after * fit, d - after * fit)]
    corners.append((changes[-1][2], changes[-1][4]))
    corners = np.array(corners).T
    along = np.concatenate(([0.], np.cumsum(np.diff(corners).max(axis=0))))
    fine = np.arange(0., along[-1], 8.)
    found = np.array([np.interp(fine, along, side) for side in corners]) - view / 2
    # Both panes start and end together. Keep the matches they can reach from there within RATE.
    end = np.array(reach, float)[:, None]
    keep = np.logical_and.reduce([(gap > 0).all(axis=0) & (gap.max(axis=0) <= RATE * gap.min(axis=0))
                                  for gap in (found, end - found)])
    return np.concatenate((np.zeros((2, 1)), found[:, keep], end), axis=1)


class Travel:
    """One wheel distance. Each stretch fits the shorter run so neither pane clips a step early."""

    def __init__(self):
        self.tops, self.side, self.distance = None, 0, 0.
        self.versions = self.shape = self.route = self.axis = None
        self.changes = []

    def fit(self, shape, tops):
        if shape != self.shape:
            self.shape, self.route = shape, route(*shape)
            runs = np.diff(self.route)
            lengths = runs.min(axis=0) if min(shape[2]) > 0 else runs.max(axis=0)
            self.axis = np.r_[0., np.cumsum(lengths)]
        elif self.tops == tops:
            return
        if self.tops is not None:
            moved = [abs(a - b) for a, b in zip(tops, self.tops)]
            if any(moved):
                self.side = int(moved[1] > moved[0])
        # Anchor a jump, edit or resize to the active pane.
        self.distance = float(np.interp(tops[self.side], self.route[self.side], self.axis))
        self.tops = tops

    def advance(self, delta):
        self.distance = min(max(0., self.distance + delta), self.axis[-1])

    def top(self, side):
        return int(np.interp(self.distance, self.axis, self.route[side]) + .001)


# draw_editor's own body under a local @gui, because no sibling hears it scroll. It announces every run
# except the one the gutter asked for.
@gui
def revision(input_value: Source, travel: Travel, side=0, state: EditorState = None, width=0., height=0.,
             canvas=None, cache=None, event=None, view_events=None):
    # The native viewport took the wheel. Translate its delta before laying out the text.
    scrolled = event.scrolled()
    if scrolled and travel.tops is not None:
        travel.side = side
        travel.advance(state.pane.scroll[1] - travel.tops[side])
        travel.tops[side] = travel.top(side)
        state.editor.pane.scroll_offset = (0., travel.tops[side])
    result = draw_editor.__wrapped__(input_value, state, width=width, height=height, canvas=canvas, cache=cache,
                                     event=event)
    if scrolled or result[0] or (view_events or {}).get("top") != state.pane.scroll[1]:
        cache.invalidate(state)
    return result


def scroll(cache, node, state, top):
    """Move an editor now. It runs once more to declare the rows that came into sight."""
    state.editor.pane.scroll_offset = (0., top)
    cache.events.setdefault(node, {})["top"] = top
    if cache.executor.ran_since(node, cache.since):
        cache.wake_next(node)
    else:
        cache.invalidate_id(node)


@gui(no_save=("travel",))
def gutter(input_value: Source, other: Source, travel: Travel, width=0., height=0., event=None, cache=None):
    wheel = event.mouse_wheel()
    sources = input_value, other
    nodes = [next(subjects(source, cache), None) for source in sources]
    if None in nodes:
        return
    states = [cache.states[node].state for node in nodes]
    for state in states:
        cache.associate(state)
    if any(state.editor is None or state.editor.pane is None for state in states):
        return
    panes = [state.pane for state in states]

    versions = [pane.version for pane in panes]
    if versions != travel.versions:
        if travel.versions and versions[travel.side] == travel.versions[travel.side]:
            travel.side = 1 - travel.side       # the edited pane holds still
        travel.versions, travel.changes = versions, compare(*(source.text for source in sources))
    heights = [cache.graph.rect(node)[3] for node in nodes]
    reach = [int(max(pane.rows * pane.line_height - h, 0.)) for pane, h in zip(panes, heights)]

    def y(side, line):
        pane = panes[side]
        row = pane.row(line + 1)
        return (pane.rows if row is None else row) * pane.line_height

    spans = [(kind, y(0, a), y(0, b), y(1, c), y(1, d)) for kind, a, b, c, d in travel.changes]
    tops = [int(pane.scroll[1]) for pane in panes]
    travel.fit((spans, min(heights), reach), tops)
    if wheel:
        travel.advance(-wheel * WHEEL)
    travel.tops = [travel.top(0), travel.top(1)]
    for node, state, top, now in zip(nodes, states, travel.tops, tops):
        if top != now:
            scroll(cache, node, state, top)

    draw = imgui.get_window_draw_list()
    offsets = [cache.position(node, relative_to=cache.current)[1] - top for node, top in zip(nodes, travel.tops)]
    for kind, a, b, c, d in spans:
        if kind == "equal":
            continue
        a, b, c, d = a + offsets[0], b + offsets[0], c + offsets[1], d + offsets[1]
        if max(b, d) < 0 or min(a, c) > height:
            continue
        ribbon(draw, width, (a, max(b, a + 2.)), (c, max(d, c + 2.)), INKS[kind])


def ribbon(draw, width, start, end, ink, steps=16):
    def edges(x):
        t = x * x * (3 - 2 * x)
        return [p + (q - p) * t for p, q in zip(start, end)]

    top, bottom = start
    for n in range(steps):
        u, v = n / steps, (n + 1) / steps
        above, below = edges(v)
        x = max(0., width * u - 1.)     # one pixel under the last piece hides the seam
        draw.add_quad_filled(x, top, width * v, above, width * v, below, x, bottom, ink)
        top, bottom = above, below


OLD, NEW = (Source(text, f"camera_{name}.py") for name, text in zip(("old", "new"), revisions()))


@gui(no_save=("travel",))
def study(input_value: Source, other: Source, split: list, travel: Travel):
    with columns(("old", "gutter", "new"), sizes=split or (6, 1, 6), mins=(180, 56, 180), padding=0) as panes:
        with panes.cell("old"):
            revision(input_value, travel, side=0, name="old")
        with panes.cell("new"):
            revision(other, travel, side=1, name="new")
        with panes.cell("gutter"):
            gutter(input_value, other, travel)
        split[:] = panes.sizes()


if __name__ == "__main__":
    @os_window(name="Revision pairs", app_id="meltygui-relate-revisions", width=1100, height=640)
    def revision_pairs():
        study(OLD, NEW)
