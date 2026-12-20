"""`draw_brush` (view/common/brush_view.py): sweep, move, resize, centre and the whole and back,
driven through the GL test host. 100 steps over 400 px: step i is x in [4 i, 4 i + 4)."""
import pytest
from editor_host import Host

from meltygui.view.common.brush_view import draw_brush

LEFT, TOP, WIDTH, HEIGHT = 10.0, 10.0, 400.0, 80.0
SERIES = {'loss': tuple(float(i % 7) for i in range(100)), 'lr': tuple(range(100))}


def once(host, *frame):
    """One frame in which no view ran twice."""
    host.frame(*frame)
    assert not host.cache.executor.end_frame()


def app(input_value=None, series=SERIES):
    return draw_brush(input_value, series=series, name='brush', left=LEFT, top=TOP, width=WIDTH, height=HEIGHT)


@pytest.fixture
def show():
    hosts = []

    def make(span=None, **arguments):
        hosts.append(Host(app, input_value=span, **arguments))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def at(step):
    return LEFT + 4.0 * step + 2.0


def drag(host, start, end, y=TOP + 20.0):
    host.cache.executor.end_frame()
    once(host, (start, y), True)
    for x in (start + (end - start) * k / 4 for k in range(1, 5)):
        once(host, (x, y), True)
    once(host, (end, y), False)
    once(host)
    return host.arguments['input_value']


def click(host, x, count=1):
    host.cache.executor.end_frame()
    for _ in range(count):
        once(host, (x, TOP + 20.0), True)
        once(host, (x, TOP + 20.0), False)
    once(host)
    return host.arguments['input_value']


def test_omitted_span_is_the_whole_without_an_edit(show):
    host = show()
    assert host.result == (False, (0, 99))


def test_a_drag_sweeps_an_inclusive_interval_either_way(show):
    host = show()
    assert drag(host, at(20), at(30)) == (20, 30)
    assert drag(host, at(70), at(60)) == (60, 70)


def test_dragging_the_band_moves_it_and_stops_at_the_end(show):
    host = show((20, 30))
    assert drag(host, at(25), at(35)) == (30, 40)
    assert drag(host, at(35), at(99) + 40.0) == (89, 99)


def test_an_edge_resizes_and_never_passes_the_other(show):
    host = show((20, 30))
    assert drag(host, LEFT + 4.0 * 20, at(10)) == (10, 30)
    assert drag(host, LEFT + 4.0 * 31, at(0)) == (10, 10)
    assert drag(host, LEFT + 4.0 * 11, at(50)) == (10, 50)


def test_a_click_centres_the_band(show):
    host = show((20, 30))
    assert click(host, at(80)) == (75, 85)


def test_a_double_click_goes_to_the_whole_and_back(show):
    host = show((20, 30))
    assert click(host, at(80), count=2) == (0, 99)
    assert click(host, at(50), count=2) == (20, 30)


def test_a_list_span_is_edited_in_place(show):
    span = [20, 30]
    host = show(span)
    drag(host, at(25), at(35))
    assert span == [30, 40] and host.arguments['input_value'] is span


def test_out_of_range_and_reversed_spans_show_clamped_without_an_edit(show):
    host = show((150, -5))
    assert host.result == (False, (150, -5))


@pytest.mark.parametrize('series', [{}, None, {'empty': ()}])
def test_no_data_draws_and_keeps_the_span(show, series):
    host = show((3, 4), series=series)
    assert host.result == (False, (3, 4))
    drag(host, at(1), at(5))
    assert host.arguments['input_value'] == (3, 4)


def test_nothing_runs_when_idle(show):
    host = show((20, 30))
    drag(host, at(25), at(35))
    executor = host.cache.executor
    before = executor.runs
    host.frame((at(50), TOP + 20.0))
    host.frame()
    assert executor.runs == before
