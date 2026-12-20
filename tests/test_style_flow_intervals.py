"""Visible intervals: what a row shows, what takes its press and what its list scrolls through agree.

    .venv/bin/python -m pytest -q tests/test_style_flow_intervals.py

The painter is examples/overlap_rows.py, unchanged: an ImGui child of ten rows, each painted and
hit over its full written height, run as an ordinary @gui view and as a gui_module guest. A list
of stops gives every row a bottom margin. A negative one overlaps the rows, and a later row is
painted over the one before it: that one is what the eye sees there, so it is the one the pointer
has. Each check reads the fills from the vertices and the hover and press from the painter.
"""
import importlib.util
from pathlib import Path

import pytest
from editor_host import Host
from test_layout_styles import fills

from meltygui import gui, gui_module, style

PAINTER = Path(__file__).resolve().parents[1] / 'examples' / 'overlap_rows.py'
_spec = importlib.util.spec_from_file_location('overlap_rows', PAINTER)
cards = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cards)

ALL = tuple(range(len(cards.NAMES)))
VIEW, X = 184, 75       # the height of the painter's child, and the column the pointer moves in


class Lane:
    """One list under `style(margin=[0, (0, 0, 0, gap)])`, and what its painter saw in each run."""

    def __init__(self, view):
        self.view, self.order, self.sizes, self.gap = view, ALL, (48, 48), 0
        self.seen, rows = [], []

        def observe(index, y, hot, clicked):
            if index is None:
                self.seen.append({'rows': tuple(rows), 'advance': y, 'most': hot, 'scroll': clicked})
                del rows[:]
            else:
                rows.append((index, y, hot, clicked))

        def app(model, gap):
            with style(margin=[0, (0, 0, 0, gap)]):
                return view(model, observe=observe, left=0, top=0, width=240, height=VIEW)

        self.host = Host(app, model=(ALL, None, 48, 48), gap=0)
        self.host.adopt = False
        self.model = None
        self.node, = [node for node, (_, _, fn) in self.host.cache.records.items() if fn is view.__gui_definition__[0]]

    def frame(self, **pointer):
        """One frame with the list as it is now. No body runs twice in it."""
        before = len(self.seen)
        model = self.order, None, *self.sizes
        if model != self.model:
            self.model = model      # (an equal list is the same object: a new one would run the body)
        self.host.frame(model=self.model, gap=self.gap, **pointer)
        assert len(self.seen) - before <= 1
        return self.seen[before:]

    def settle(self):
        for _ in range(3):
            self.frame()
        runs = self.host.cache.executor.runs
        self.frame()
        assert self.host.cache.executor.runs == runs       # idle: nothing runs with no input
        return self.seen[-1]

    def fresh(self, y=5):
        """What the painter sees in a run after the list settled: ImGui tells it the extent of the run before."""
        self.hovered(y)
        return self.seen[-1]

    def hovered(self, y):
        """The rows that say they are hovered with the pointer at `y`."""
        ran = self.frame(position=(X, y)) or self.frame(position=(X + 1, y))
        assert ran, 'the list did not run for the pointer'
        return [index for index, _, hot, _ in ran[-1]['rows'] if hot]

    def pressed(self, y):
        """The rows that say they were pressed by a click at `y`, and the row the view returned."""
        ran = self.frame(position=(X, y), down=True)
        picked = self.host.result[1][1] if self.host.result[0] else None
        ran += self.frame()
        ran += self.frame(down=False)
        picked = self.host.result[1][1] if self.host.result[0] else picked
        return [index for shot in ran for index, _, _, clicked in shot['rows'] if clicked], picked

    def owner(self, y):
        """The row painted last over the pointer at `y`: what is seen there. None: no row is."""
        top = None
        for index in self.order:
            for left, a, right, b in fills(self.host.cache.captures[self.node], cards.FACES[index]):
                if left <= X < right and a <= y < b:
                    top = index
        return top

    def tops(self):
        return {index: y for index, y, _, _ in self.seen[-1]['rows']}

    def advance(self):
        """What the rows take up in all: each its height and the gap after it, never less than nothing."""
        return sum(max(0, (self.sizes[1] if index == 9 else self.sizes[0]) + self.gap) for index in self.order)


@pytest.fixture(params=['ordinary', 'hosted'])
def lane(request):
    view = gui(cards.paint) if request.param == 'ordinary' else gui_module(str(PAINTER), background=False, live=False)
    made = Lane(view)
    try:
        yield made
    finally:
        made.host.close()


@pytest.mark.parametrize('gap', [0, 8, -4, -20, -47])
def test_the_row_seen_at_a_point_is_the_one_hovered_and_pressed(lane, gap):
    """At every height of the list, under every gap: one row is painted on top, and that row
    alone is hovered. A press goes to it and the view returns it."""
    lane.gap = gap
    lane.settle()
    assert lane.fresh()['advance'] == lane.advance()
    for y in range(VIEW):
        seen = lane.owner(y)
        assert lane.hovered(y) == ([] if seen is None else [seen]), y
    pitch = 48 + gap
    for y in (pitch - 2, pitch, pitch + 1, 2 * pitch - 1, 2 * pitch, 47, 48):
        seen = lane.owner(y)
        assert lane.pressed(y) == (([], None) if seen is None else ([seen], seen)), y


def test_the_gap_dragged_through_overlap_and_back_keeps_one_row_per_point(lane):
    """One gesture: open the gap, close it, overlap the rows, bury them, and come back. At every
    stop the rows are `48 + gap` apart (never less than nothing), the list scrolls through what
    they take up, and the rows at a few heights are the ones seen there. The last stop is the first."""
    first = None
    for gap in (0, 8, 3, 0, -4, -20, -47, -60, -47, -4, 0):
        lane.gap = gap
        lane.settle()
        shot = lane.fresh()
        tops = lane.tops()
        pitch = max(0, 48 + gap)
        assert [tops[index] for index in ALL] == [index * pitch for index in ALL], gap
        assert shot['advance'] == lane.advance(), gap
        assert shot['most'] == max(0, shot['advance'] - VIEW), gap
        for y in (5, 43, 44, 47, 48, 91, 139, 183):
            seen = lane.owner(y)
            assert lane.hovered(y) == ([] if seen is None else [seen]), (gap, y)
        first = first or (shot['rows'], shot['advance'], shot['most'])
    assert (shot['rows'], shot['advance'], shot['most']) == first


def test_a_list_edited_under_a_still_pointer_gives_the_press_to_what_is_painted(lane):
    """The caller removes a row, reverses the list and changes a height, each in the frame the
    press arrives in: nothing kept from the frame before names the row. The pointer stays in the
    strip two rows share."""
    lane.gap = -4
    lane.settle()
    y = 91
    assert lane.pressed(y) == ([2], 2)
    lane.order = tuple(index for index in ALL if index != 2)
    assert lane.pressed(y) == ([3], 3)
    assert lane.owner(y) == 3
    lane.order = lane.order[::-1]
    assert lane.pressed(y) == ([7], 7)
    assert lane.owner(y) == 7
    # The first row is row 9, with a height of its own: 46 is in the strip it shares with row 8.
    assert lane.pressed(46) == ([8], 8)
    lane.sizes = (58, 48)
    picked, _ = lane.pressed(106)
    assert picked == [lane.owner(106)]
    lane.sizes = (48, 48)
    assert lane.pressed(106) == ([7], 7)
    lane.order = ()
    assert lane.pressed(y) == ([], None)
    lane.order = ALL
    assert lane.pressed(y) == ([2], 2)
    lane.settle()


@pytest.mark.parametrize('gap', [8, -4, -20])
def test_the_list_scrolls_through_what_its_rows_take_up(lane, gap):
    """Scrolled to its end the list shows its last row, every point down to its bottom edge is
    that of the row seen there, and scrolling back is where it began."""
    lane.gap = gap
    lane.settle()
    start = lane.fresh(91)
    lane.frame(wheel=-40.0)
    lane.settle()
    shot = lane.fresh(91)
    assert shot['most'] == shot['advance'] - VIEW == lane.advance() - VIEW
    assert shot['scroll'] == shot['most']
    for y in range(VIEW - 110, VIEW):
        seen = lane.owner(y)
        assert lane.hovered(y) == ([] if seen is None else [seen]), y
    assert lane.owner(VIEW - 1 - max(gap, 0)) == 9
    assert lane.pressed(VIEW - 1 - max(gap, 0)) == ([9], 9)
    lane.frame(wheel=40.0)
    lane.settle()
    back = lane.fresh(91)
    assert (back['scroll'], back['advance'], back['most']) == (0, start['advance'], start['most'])
