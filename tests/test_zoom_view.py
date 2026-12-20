"""`draw_zoom` (view/common/zoom_view.py): the wheel around the pointer, a drag pans, a double click is
the whole, driven through the GL test host. 1000 steps; the view is 400 px wide."""
import pytest
from editor_host import Host

from meltygui.view.common.zoom_view import draw_zoom, zoom

LEFT, TOP, WIDTH, HEIGHT = 10.0, 10.0, 400.0, 120.0
SERIES = {'loss': tuple(float(i % 13) for i in range(1000))}


def app(input_value=None, series=SERIES):
    return draw_zoom(input_value, series=series, name='zoom', left=LEFT, top=TOP, width=WIDTH, height=HEIGHT)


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


def once(host, *frame, **wheel):
    host.frame(*frame, **wheel)
    assert not host.cache.executor.end_frame()


def turn(host, x, turns):
    host.cache.executor.end_frame()
    once(host, (x, TOP + 40.0))
    once(host, wheel=turns)
    once(host)
    return host.arguments['input_value']


def test_zoom_keeps_the_step_under_the_pointer():
    assert zoom((0, 999), 1000, 250.0, 1) == (50, 849)
    first, last = zoom((100, 199), 1000, 150.0, -1)
    assert last - first + 1 == 125 and abs((150 - first) / 125 - 0.5) < 0.01


def test_zoom_reaches_one_step_and_all_of_them():
    span = (0, 999)
    for _ in range(60):
        span = zoom(span, 1000, 400.5, 1)
    assert span == (400, 400)
    for _ in range(60):
        span = zoom(span, 1000, 400.5, -1)
    assert span == (0, 999)


def test_the_wheel_narrows_around_the_pointer_and_back(show):
    host = show()
    quarter = LEFT + WIDTH / 4
    narrowed = turn(host, quarter, 1.0)
    assert narrowed == (50, 849)
    assert turn(host, quarter, -1.0) == (0, 999)


def test_a_drag_pans_and_stops_at_the_end(show):
    host = show((100, 199))                       # 4 px a step
    host.cache.executor.end_frame()
    once(host, (LEFT + 200.0, TOP + 40.0), True)
    once(host, (LEFT + 160.0, TOP + 40.0), True)
    once(host, (LEFT + 160.0, TOP + 40.0), False)
    assert host.arguments['input_value'] == (110, 209)
    once(host, (LEFT + 200.0, TOP + 40.0), True)
    once(host, (LEFT + 399.0, TOP + 40.0), True)
    once(host, (LEFT + 399.0, TOP + 40.0), False)
    assert host.arguments['input_value'] == (60, 159)


def test_a_double_click_is_the_whole(show):
    host = show((100, 199))
    host.click(LEFT + 50.0, TOP + 40.0, count=2)
    host.frame()
    assert host.arguments['input_value'] == (0, 999)


@pytest.mark.parametrize('series', [{}, None, {'empty': ()}])
def test_no_data_keeps_the_span(show, series):
    host = show((3, 4), series=series)
    assert host.result == (False, (3, 4))
    assert turn(host, LEFT + 50.0, 1.0) == (3, 4)


def test_nothing_runs_when_idle(show):
    host = show((100, 199))
    turn(host, LEFT + 50.0, 1.0)
    executor = host.cache.executor
    before = executor.runs
    host.frame()
    host.frame()
    assert executor.runs == before
