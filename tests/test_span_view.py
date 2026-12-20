"""`draw_span` (view/common/span_view.py): draw, slide, move an edge past the other, reset."""
import pytest
from editor_host import Host

from meltygui.view.common.span_view import draw_span, edges

LEFT, TOP, WIDE, HIGH = 10.0, 10.0, 300.0, 40.0
EXTENT = (0, 99)                 # 3 px per step


@pytest.fixture
def show():
    hosts = []

    def make(span):
        host = Host(draw_span, input_value=span, extent=EXTENT, left=LEFT, top=TOP, width=WIDE, height=HIGH)
        hosts.append(host)
        return host
    yield make
    for host in hosts:
        host.close()


def gesture(host, x1, x2):
    """Press at x1, drag to x2, release; the caller adopts each edit. Returns the last edit."""
    y, seen = TOP + HIGH / 2, None
    for x, down in ((x1, True), ((x1 + x2) / 2, True), (x2, True), (x2, False)):
        changed, span = host.frame((LEFT + x, y), down)
        if changed:
            host.arguments['input_value'] = seen = span
    return seen


def test_drag_outside_draws_a_new_span(show):
    host = show((40, 60))
    assert gesture(host, 15.0, 90.0) == (5, 30)
    assert gesture(host, 280.0, 250.0) == (83, 93)            # drawn leftwards it is still lo <= hi


def test_drag_inside_slides_and_stops_at_the_end(show):
    host = show((40, 60))
    assert gesture(host, 150.0, 180.0) == (50, 70)
    assert gesture(host, 160.0, 299.0) == (79, 99)


def test_an_edge_passes_the_other(show):
    host = show((40, 60))
    left, right = edges((40, 60), EXTENT, WIDE)
    assert gesture(host, left + 1.0, right + 30.0) == (60, 71)


def test_unchanged_span_keeps_its_identity_and_none_waits(show):
    span = (40, 60)
    host = show(span)
    assert host.result == (False, span) and host.result[1] is span
    assert show(None).result == (False, None)
    empty = Host(draw_span, input_value=(1, 2), extent=(5, 1), width=WIDE, height=HIGH)
    assert empty.result == (False, (1, 2))
    empty.close()


def test_double_click_shows_the_whole_extent(show):
    host = show((40, 60))
    gesture(host, 150.0, 150.0)
    assert gesture(host, 150.0, 150.0) == EXTENT


def test_a_whole_span_is_redrawn_from_anywhere(show):
    host = show(EXTENT)
    assert gesture(host, 150.0, 210.0) == (50, 70)
