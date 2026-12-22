"""Exercise both sides of each unequal range with actual editor input."""
import pytest

from editor_host import Host
from examples.revision_response import Alignment, Review, review, revisions
from meltygui import gui


@pytest.fixture
def pair():
    book = Review(*revisions())

    @gui(use_cache=False)
    def app():
        review(book, book.read(), book.grid, width=800, height=500)

    host = Host(app, width=800, height=500)
    host.frame()
    yield host, book
    host.close()
    for source in book.docs:
        source.settle()
        source.close()


def test_empty_and_common_rows():
    assert Alignment("", "").project(0) == (0, 0)
    grid = Alignment(*revisions())
    assert (36, 0, 72) in grid.changes and (149, 47, 0) in grid.changes
    assert grid.project(69.5) == (35, 69.5)
    assert grid.project(120) == (47, 120)
    assert grid.project(163) == (90, 149)
    assert grid.project(200) == (127, 153)


@pytest.mark.parametrize("side", [0, 1])
def test_complete_reversal_to_the_first_pixel(pair, side):
    host, book = pair
    sides = (185, 242), (628, 242)
    for index, steps in ((side, 22), (side, 7), (1-side, -7), (side, -22)):
        for _ in range(abs(steps)):
            host.frame(sides[index], wheel=-1 if steps > 0 else 1)
    host.frame()
    assert [v.state.pane.scroll[1] for v in book.views] == [0, 0]


def test_fractional_wheel_steps_on_alternating_sides(pair):
    host, book = pair
    for _ in range(22):
        host.frame((185, 242), wheel=-1)
    host.frame()
    start = tuple(v.state.pane.scroll[1] for v in book.views)
    for direction in (1, -1):
        for i in range(80):
            host.frame((185 if i % 2 else 628, 242), wheel=-direction * .375 / 40)
        host.frame()
        here = tuple(v.state.pane.scroll[1] for v in book.views)
        assert here == pytest.approx((start[0], start[1] + (30 if direction == 1 else 0)), abs=.01)


def test_restored_scroll_in_an_unmatched_range():
    book = Review(*revisions())
    try:
        book.read()
        # The old side is stationary. Both saved offsets disambiguate the exact position.
        for after in (30, 55.5, 102):
            book.sent = None
            at, _ = book.locate(((29*20, 20), (after*20, 20)), 500)
            assert at == after + 6
    finally:
        for doc in book.docs:
            doc.close()


@pytest.mark.parametrize("jump, moving", [(352, 1), (448, 0)])
def test_wheel_side_switch_reversal_and_realignment(pair, jump, moving):
    host, book = pair

    def offsets():
        return [v.state.pane.scroll[1] for v in book.views]

    host.click(jump, 22)
    host.frame()
    pos = offsets()
    assert min(pos) > 10*book.views[0].state.pane.line_height
    left, right = (196, 265), (590, 265)
    for point, steps in ((left, 8), (right, 4), (left, -5), (right, -7)):
        for _ in range(abs(steps)):
            host.frame(point, wheel=-1 if steps > 0 else 1)
        host.frame()
        assert offsets()[1-moving] == pos[1-moving]
    assert offsets() == pos
    n = 72 if moving else 47
    lh = book.views[0].state.pane.line_height
    for _ in range(int((n+4)*lh/40)):
        host.frame((left, right)[1-moving], wheel=-1)
    host.frame()
    assert offsets()[moving] > pos[moving] + n*lh
    assert offsets()[1-moving] > pos[1-moving]
    assert offsets()[1]-offsets()[0] == (73 if moving else 26)*lh


def test_edit_refreshes_changes_without_scrolling_the_other_side(pair):
    host, book = pair
    grid = book.grid
    host.click(605, 154)
    host.frame(text="7")
    host.frame()
    assert book.docs[0].text == revisions()[0]
    assert book.docs[1].text != revisions()[1]
    assert book.grid is not grid
    assert book.at == 0.
    assert len(book.grid.changes) == len(grid.changes) + 1
