"""`draw_span` (view/common/span_view.py): its drags, in a 100 px wide strip of 100 steps (one pixel a step)."""
import pytest

from editor_host import Host
from meltygui.view.common.span_view import draw_span

W, Y = 100.0, 10.0


def app(input_value=None, count=100):
    return draw_span(input_value, count=count, name='span', left=0.0, top=0.0, width=W, height=20.0)


@pytest.fixture
def host():
    hosts = []

    def make(span=None, **arguments):
        hosts.append(Host(app, input_value=span, **arguments))
        return hosts[-1]
    yield make
    for item in hosts:
        item.close()


def drag(host, *xs):
    """Press at xs[0], move through the rest, release at the last: the value the host holds after."""
    host.frame((xs[0], Y), True)
    for x in xs[1:]:
        host.frame((x, Y))
    host.frame((xs[-1], Y), False)
    return host.arguments['input_value']


def test_drag_a_new_span(host):
    assert drag(host((10, 20)), 50.5, 70.5) == (50, 70)


def test_new_span_from_none_and_pointer_outside_is_clamped(host):
    assert drag(host(None), 40.5, 250.0) == (40, 99)
    assert drag(host((10, 20)), 50.5, -30.0) == (0, 50)


def test_move_an_edge(host):
    h = host((20, 60))
    assert drag(h, 20.0, 30.5) == (30, 60)
    assert drag(h, 61.0, 80.5) == (30, 80)


def test_move_the_whole_span_clamped(host):
    h = host((20, 40))
    assert drag(h, 30.5, 40.5) == (30, 50)
    assert drag(h, 40.5, 500.0) == (79, 99)
    assert drag(h, 90.5, -500.0) == (0, 20)


def test_crossing_edges_swaps(host):
    h = host((20, 60))
    h.frame((20.0, Y), True)
    h.frame((80.5, Y))
    assert h.arguments['input_value'] == (60, 80)
    h.frame((5.5, Y))
    assert h.arguments['input_value'] == (5, 60)
    h.frame((5.5, Y), False)


def test_reversing_returns_to_the_start(host):
    h = host((20, 60))
    h.frame((40.5, Y), True)
    h.frame((70.5, Y))
    assert h.arguments['input_value'] == (50, 90)
    h.frame((40.5, Y))
    assert h.arguments['input_value'] == (20, 60)
    h.frame((40.5, Y), False)
    assert h.result[0] is False


def test_double_click_resets(host):
    h = host((20, 60))
    h.click(40.5, Y, count=2)
    assert h.arguments['input_value'] == (0, 99)


def test_list_is_edited_in_place_and_unchanged_reports_nothing(host):
    span = [20, 60]
    h = host(span)
    h.frame((20.0, Y), True)
    assert h.frame((30.5, Y)) == (True, span) and span == [30, 60] and h.result[1] is span
    h.frame((30.5, Y), False)
    assert h.frame()[0] is False


def test_count_zero_and_none_draw_nothing(host):
    h = host(None, count=0)
    assert h.frame((10.0, Y), True) == (False, None)
    assert drag(h, 10.0, 50.0) is None
    h2 = host((3, 4), count=0)
    assert h2.frame((10.0, Y), True) == (False, (3, 4))


def test_count_one_and_out_of_range_span(host):
    assert drag(host(None, count=1), 10.0, 90.0) is None
    h = host((50, 200))
    assert h.frame()[0] is False                       # drawing alone is no edit
    assert h.arguments['input_value'] == (50, 200)
    assert drag(h, 10.5, 30.5) == (10, 30)
