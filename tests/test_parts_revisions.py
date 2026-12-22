"""The pure half of examples/parts_revisions.py: the alignment of two texts as one walk, and the walk
driven by scripted scrolls of two simulated panes. No window and no GL."""
import importlib.util
import random
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('parts_revisions', Path(__file__).parents[1] / 'examples/parts_revisions.py')
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)

OLD, NEW = demo.revisions()
LEGACY = OLD.split('\n').index('legacy_01 = 0.0208')
TOE = NEW.split('\n').index('toe_01 = 0.0137')
HIGH = 24.0                         # a line in pixels
WHEEL = 40.0 / HIGH                 # one notch in lines


class Panes:
    """Two scrolled panes as the editors keep them: whole pixels, no further than their ends."""

    def __init__(self, old=OLD, new=NEW, room=31.0):
        self.walk, self.texts, self.room, self.tops = demo.Walk(), [old, new], room, (0.0, 0.0)
        self.run()

    def run(self):
        self.walk.read(*self.texts)
        goal = self.walk.follow(self.tops, (self.room, self.room))
        if goal is not None:
            self.tops = self.walk.tops = tuple(
                now + round((top - now) * HIGH) / HIGH for now, top in zip(self.tops, goal))

    def wheel(self, side, by):
        tops = list(self.tops)
        tops[side] = min(max(tops[side] + by, 0.0), self.walk.alignment.lines[side] - self.room)
        self.tops = tuple(tops)
        self.run()
        return self.tops


@pytest.fixture
def alignment():
    return demo.Alignment(OLD, NEW)


def test_both_sides_are_monotone_and_continuous_from_start_to_end(alignment):
    steps = [alignment.at(i * 0.25) for i in range(int(alignment.knots[-1][0] * 4) + 1)]
    assert steps[0] == (0.0, 0.0) and steps[-1] == alignment.lines
    for before, after in zip(steps, steps[1:]):
        assert all(0.0 <= b - a <= 0.25 + 1e-9 for a, b in zip(before, after))
        assert max(b - a for a, b in zip(before, after)) == pytest.approx(0.25)     # one side always advances in full
    for u, left, right in alignment.knots:
        for near in (u - 1e-9, u, u + 1e-9):
            assert alignment.at(near) == pytest.approx((left, right), abs=1e-6)


def test_each_side_waits_through_the_lines_only_the_other_has(alignment):
    start = alignment.first(1, TOE)
    seam = alignment.at(start)[0]
    assert [alignment.at(start + i) for i in range(73)] == [(seam, TOE + i) for i in range(73)]
    assert alignment.at(start + 73) == (seam + 1, TOE + 73)
    start = alignment.first(0, LEGACY)
    seam = alignment.at(start)[1]
    assert [alignment.at(start + i) for i in range(48)] == [(LEGACY + i, seam) for i in range(48)]
    assert alignment.at(start + 48) == (LEGACY + 48, seam + 1)


def test_equal_lines_are_level_and_a_replaced_range_advances_both_in_proportion(alignment):
    old, new = OLD.split('\n'), NEW.split('\n')
    for (u, *_), (kind, l0, l1, r0, r1) in zip(alignment.knots, alignment.ranges):
        if kind == 'equal':
            for i in range(l1 - l0):
                left, right = alignment.at(u + i)
                assert old[int(left)] == new[int(right)]
    u = alignment.first(0, 7)                       # one line on the left, two on the right
    assert alignment.at(u + 1.0) == (7.5, 8.0)


def test_nearest_finds_the_place_of_any_pair_the_walk_passes(alignment):
    for i in range(int(alignment.knots[-1][0] * 4) + 1):
        assert alignment.nearest(alignment.at(i * 0.25)) == pytest.approx(i * 0.25)


@pytest.mark.parametrize('room', [20.0, 31.4, 80.0])
def test_a_scroll_that_changes_sides_midway_retraces_itself(room):
    panes = Panes(room=room)
    script = [(1, WHEEL)] * 45 + [(0, WHEEL)] * 12          # into the insertion on the right, on from the left
    trail = [panes.tops]
    for side, by in script:
        trail.append(panes.wheel(side, by))
    inside = [tops for tops in trail if TOE < tops[1] < TOE + 72]
    assert len({left for left, _ in inside}) == 1 and len(inside) > 30
    for (side, by), tops in zip(reversed(script), reversed(trail[:-1])):
        assert panes.wheel(side, -by) == pytest.approx(tops, abs=1e-9)
    assert panes.tops == pytest.approx((0.0, 0.0), abs=1e-9)


def test_no_step_of_a_random_walk_moves_a_pane_further_than_it_was_scrolled():
    chance, panes = random.Random(4), Panes()
    for _ in range(600):
        before, by = panes.tops, chance.choice((-3, -1, 1, 1, 2, 3)) * WHEEL
        after = panes.wheel(chance.randrange(2), by)
        assert all(abs(b - a) <= abs(by) + 1.0 / HIGH for a, b in zip(before, after))
    for _ in range(200):
        panes.wheel(chance.randrange(2), -WHEEL)
    assert panes.tops == pytest.approx((0.0, 0.0), abs=1e-9)


def test_an_edit_moves_no_pane_and_the_scroll_goes_on_from_there():
    panes = Panes()
    for _ in range(70):                             # out of the insertion, among equal lines
        panes.wheel(1, WHEEL)
    tops, lines = panes.tops, panes.texts[1].split('\n')
    lines.insert(int(tops[1]) + 10, 'extra = 1')
    panes.texts[1] = '\n'.join(lines)
    panes.run()
    assert panes.tops == tops
    assert any(kind == 'insert' and r1 - r0 == 1 for kind, _, _, r0, r1 in panes.walk.alignment.ranges)
    panes.wheel(1, WHEEL)
    assert panes.tops == pytest.approx([top + WHEEL for top in tops], abs=1.0 / HIGH)


def test_a_jump_lands_where_it_went_and_the_other_pane_comes_to_it():
    panes = Panes()
    assert panes.wheel(0, 139.0) == pytest.approx((139.0, 165.0), abs=1.0 / HIGH)       # Ctrl+End on the left
    assert panes.wheel(0, -139.0) == (0.0, 0.0)                                         # and Ctrl+Home
    left, right = panes.wheel(1, 60.0)                                                  # into the insertion
    assert (left, right) == (TOE - 1, 60.0)

def test_empty_and_equal_texts_walk_in_step():
    assert demo.Alignment('', '').at(0.5) == (0.5, 0.5)
    assert demo.Alignment(OLD, OLD).at(12.25) == (12.25, 12.25)
    panes = Panes('', '')
    assert panes.wheel(0, WHEEL) == (0.0, 0.0)
