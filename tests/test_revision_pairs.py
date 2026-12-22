"""Two real editors share one place through an insertion, a deletion, a change of sides and an edit."""
import numpy as np
import pytest

from examples.revision_pairs import RATE, compare, revisions, route, study
from meltygui import Source

LEFT, RIGHT, MIDDLE = (200., 300.), (900., 300.), (550., 300.)


@pytest.mark.parametrize("view", (120., 560., 1400.))
def test_route_reaches_both_ends_and_never_stalls_or_leaps(view):
    texts = revisions()
    changes = [(kind, *(n * 18. for n in lines)) for kind, *lines in compare(*texts)]
    reach = [int(len(text.split("\n")) * 18 - view) for text in texts]
    path = route(changes, view, reach)
    steps = np.diff(path)
    assert path[:, 0].tolist() == [0, 0] and path[:, -1].tolist() == reach
    assert (steps > 0).all()
    assert (steps.max(axis=0) / steps.min(axis=0)).max() < RATE * 1.05


def test_route_of_empty_different_and_short_texts():
    assert route([("equal", 0., 18., 0., 18.)], 500., [0, 0]).tolist() == [[0, 0], [0, 0]]
    assert route([("insert", 0., 0., 0., 900.)], 500., [0, 400]).tolist() == [[0, 0], [0, 400]]
    path = route([("replace", 0., 900., 0., 3000.)], 500., [400, 2500])
    assert (np.diff(path) > 0).all() and path[:, -1].tolist() == [400, 2500]


class Study:
    def __init__(self):
        from editor_host import Host
        self.old, self.new = (Source(text, f"trial_{i}.py") for i, text in enumerate(revisions()))
        self.host = Host(study, input_value=self.old, other=self.new, width=1100., height=600.)
        self.cache = self.host.cache
        self.settle()

    def node(self, name, index=0):
        return sorted(n for n, rec in self.cache.records.items() if rec[2].__name__ == name)[index]

    def state(self, source):
        return next(self.cache.states[n].state for n, rec in self.cache.records.items()
                    if rec[2].__name__ == "revision" and self.cache.invocations[n][0] is source)

    @property
    def tops(self):
        return tuple(self.state(source).pane.scroll[1] for source in (self.old, self.new))

    def runs(self):
        return {n: self.cache.graph.info(n)["executions"] for n in self.cache.records}

    def settle(self):
        for _ in range(8):
            self.host.frame()

    def wheel(self, at, steps):
        """Every frame's offsets: both panes must be in place in the frame of the wheel itself."""
        seen = []
        for _ in range(abs(steps)):
            before = self.runs()
            self.host.frame(at, wheel=-1. if steps > 0 else 1.)
            seen.append(self.tops)
            after = self.runs()
            assert max(after[n] - before[n] for n in before if n in after) <= 1, "one run a frame"
        return seen


@pytest.fixture
def pair():
    study = Study()
    yield study
    study.host.close()
    study.old.close()
    study.new.close()


def test_either_side_travels_the_changes_and_reverses_exactly(pair):
    steps_down = 30  # same wheel distance from either pane and the gutter, past the deletion
    for at in (LEFT, RIGHT, MIDDLE):
        start = pair.tops
        down = pair.wheel(at, steps_down)
        steps = np.diff([start, *down], axis=0)
        assert (steps >= 0).all() and steps.max() <= 40 * RATE * 1.1 + 1
        assert (np.array(down[-1]) - start > 500).all(), "both panes travel"
        assert (down[-1][0] + 300) / pair.state(pair.old).pane.line_height > 123
        up = pair.wheel(at, -steps_down)
        assert up == [*down[-2::-1], start]


@pytest.mark.parametrize("start,reverse", [((160., 250.), (640., 250.)), ((640., 250.), (160., 250.))])
def test_opposite_pane_retraces_every_step(pair, start, reverse):
    pair.host.frame(width=800., height=480., resizing=True)
    pair.settle()
    pair.wheel(start, 22)
    marker = pair.tops
    forward = pair.wheel(start, 7)
    back = pair.wheel(reverse, -7)
    assert back[-1] == marker
    assert back == [*forward[-2::-1], marker]
    pair.wheel(reverse, -22)
    assert pair.tops == (0., 0.)


def test_change_sides_inside_the_insertion_and_reverse(pair):
    pair.wheel(LEFT, 8)
    middle = pair.tops
    lh = pair.state(pair.new).pane.line_height
    line = (middle[1] + 300) / lh
    assert 36 < line < 108, f"the middle of the new pane is in the 72 inserted lines, not {line}"
    right = pair.wheel(RIGHT, 4)
    left = pair.wheel(LEFT, 3)
    pair.wheel(LEFT, -3)
    assert pair.tops == right[-1] != left[-1]
    pair.wheel(RIGHT, -4)
    assert pair.tops == middle
    pair.wheel(LEFT, -8)
    assert pair.tops == (0, 0)


def test_typing_keeps_the_edited_pane_still_and_idles(pair):
    pair.wheel(RIGHT, 20)
    before = pair.tops
    pair.host.click(*RIGHT)
    pair.host.frame(text="z")
    pair.settle()
    assert "z" in pair.new.text.replace(revisions()[1], "") and pair.old.text == revisions()[0]
    assert pair.tops[1] == before[1] and abs(pair.tops[0] - before[0]) <= 40
    runs = pair.runs()
    pair.settle()
    assert pair.runs() == runs and not pair.cache.graph.settle()


def test_fold_and_resize_keep_the_place(pair):
    pair.wheel(LEFT, 8)
    top = pair.tops[0]
    ed = pair.state(pair.new).editor
    ed.toggle(6)
    ed.later()
    pair.settle()
    assert ed.rows.count < ed.doc.lines and abs(pair.tops[0] - top) <= 80
    for height in (420., 600.):
        before = pair.runs()
        pair.host.frame(height=height, resizing=True)
        after = pair.runs()
        assert max(after[n] - before[n] for n in before if n in after) <= 1
        pair.settle()
    start = pair.tops
    assert pair.wheel(RIGHT, 6) and pair.wheel(RIGHT, -6)[-1] == start


def test_keyboard_scroll_also_leads(pair):
    import meltygui.core.windowing.window_constants as glfw
    pair.host.click(*LEFT)
    for _ in range(3):
        pair.host.frame(keys=[(glfw.KEY_PAGE_DOWN, 0)])
    pair.settle()
    assert min(pair.tops) > 300
