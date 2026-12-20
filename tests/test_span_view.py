"""`draw_span` (view/common/span_view.py): the brush gestures, driven through the hidden test host."""
import pytest
from editor_host import Host

from meltygui.view.common.span_view import draw_span
from strict_views import failures  # noqa: F401

pytestmark = pytest.mark.usefixtures('failures')

L, T, W, H = 10.0, 10.0, 200.0, 40.0        # extent (0, 100): two pixels a step


@pytest.fixture
def show():
    hosts = []

    def make(span=(20, 60), extent=(0, 100), **more):
        hosts.append(Host(draw_span, input_value=span, extent=extent, left=L, top=T, width=W, height=H, **more))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def drag(host, start, stop, release=True):
    """Press at local x `start`, move to `stop` in a few frames; returns the last result."""
    y = T + H / 2
    host.frame((L + start, y), True)
    result = None
    for i in range(1, 5):
        result = host.frame((L + start + (stop - start) * i / 4, y), True)
    if release:
        host.frame((L + stop, y), False)
    return result


def test_edge_moves_and_returns_ints(show):
    host = show()
    changed, span = drag(host, 40.0, 60.0)              # lo edge at x 40
    assert changed and span == (30, 60)
    assert type(span) is tuple and all(type(s) is int for s in span)


def test_hi_edge_moves(show):
    assert drag(show(), 120.0, 160.0)[1] == (20, 80)


def test_press_near_edge_within_six_pixels(show):
    assert drag(show(), 45.0, 65.0)[1] == (30, 60)


def test_crossing_swaps_never_lo_above_hi(show):
    host = show()
    _, span = drag(host, 40.0, 160.0)                   # lo edge dragged past hi (x 120) to step 80
    assert span == (60, 80)


def test_inside_moves_whole_keeping_length(show):
    assert drag(show(), 80.0, 100.0)[1] == (30, 70)


def test_move_clamps_then_reverses_in_one_drag(show):
    host = show()
    y = T + H / 2
    host.frame((L + 80.0, y), True)
    assert host.frame((L + 190.0, y), True)[1] == (60, 100)        # past the end: clamped, length kept
    assert host.frame((L + 90.0, y), True)[1] == (25, 65)           # back: from the press, not from the limit
    assert host.frame((L + 80.0, y), True)[1] == (20, 60)
    host.frame((L + 80.0, y), False)


def test_edge_clamps_then_reverses(show):
    host = show()
    y = T + H / 2
    host.frame((L + 40.0, y), True)
    assert host.frame((L - 5.0, y), True)[1] == (0, 60)
    assert host.frame((L + 50.0, y), True)[1] == (25, 60)
    host.frame((L + 50.0, y), False)


def test_outside_brushes_a_new_span_either_way(show):
    assert drag(show(), 150.0, 180.0)[1] == (75, 90)
    assert drag(show(), 30.0, 10.0)[1] == (5, 15)               # right to left


def test_a_press_without_a_drag_changes_nothing(show):
    host = show()
    host.click(L + 160.0, T + H / 2)
    assert host.result == (False, (20, 60))


def test_unchanged_drag_reports_no_change(show):
    host = show()
    y = T + H / 2
    host.frame((L + 80.0, y), True)
    assert host.frame((L + 80.0, y), True) == (False, (20, 60))


def test_double_click_selects_the_whole_extent(show):
    host = show()
    host.click(L + 80.0, T + H / 2, count=2)
    assert host.arguments['input_value'] == (0, 100)


def test_extent_start_not_zero(show):
    host = show(span=(10, 20), extent=(10, 30))
    assert drag(host, 150.0, 190.0)[1] == (25, 29)              # 10 pixels a step


def test_span_outside_extent_is_clamped_only_by_a_gesture(show):
    host = show(span=(-5, 500))
    host.frame()
    assert host.result == (False, (-5, 500))
    assert drag(host, 100.0, 120.0)[1] == (50, 60)              # it covers everything: a drag brushes inside the extent


def test_missing_span_is_the_whole_extent(show):
    host = show(span=None)
    host.frame()
    assert host.result == (False, (0, 100))


def test_list_input_is_returned_as_a_tuple_of_ints(show):
    host = show(span=[20, 60])
    host.frame()
    assert host.result == (False, (20, 60))


def test_zero_extent(show):
    host = show(span=(0, 0), extent=(0, 0))
    host.frame()
    assert host.result == (False, (0, 0))
    assert drag(host, 50.0, 150.0)[1] == (0, 0)


def test_a_drag_over_the_whole_extent_brushes_a_new_span(show):
    assert drag(show(span=(0, 100)), 60.0, 100.0)[1] == (30, 50)
