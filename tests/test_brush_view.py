"""`draw_brush` (view/common/brush_view.py): a sweep over the overview narrows the span, a double-click
returns the whole, and an untouched brush stays idle."""
import pytest
from editor_host import Host

from meltygui.rust import draw_brush
from meltygui.view.common.brush_view import SHALLOW

LEFT, TOP, WIDTH, HEIGHT = 10.0, 10.0, 400.0, 60.0
SERIES = {'loss': tuple(float(i % 7) for i in range(1000)), 'grad': tuple(float(i) for i in range(1000))}


@pytest.fixture
def show():
    hosts = []

    def make(**arguments):
        hosts.append(Host(draw_brush, left=LEFT, top=TOP, width=WIDTH, height=HEIGHT, **arguments))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def drag(host, start, end):
    y = TOP + HEIGHT / 2
    host.frame((LEFT + start, y), True)
    for x in (start + (end - start) * 0.5, end):
        host.frame((LEFT + x, y), True)
    return host.frame((LEFT + end, y), False)


def test_a_sweep_narrows_and_a_double_click_returns_the_whole(show):
    host = show(input_value=None, series=SERIES)
    drag(host, 100.0, 200.0)
    lo, hi = host.arguments['input_value']
    assert (type(lo), type(hi)) == (int, int)
    assert 240 <= lo <= 260 and 490 <= hi <= 510
    host.click(LEFT + 300.0, TOP + 30.0, count=2)
    assert host.arguments['input_value'] == (0, 999)


@pytest.mark.parametrize('series', [None, {}, {'empty': ()}])
def test_nothing_to_brush_draws_and_reports_nothing(show, series):
    host = show(input_value=None, series=series)
    assert drag(host, 100.0, 200.0) == (False, None)


def test_a_wrapping_height_is_shallow():
    host = Host(draw_brush, input_value=None, series=SERIES, left=LEFT, top=TOP, width=WIDTH, height=None)
    try:
        body = draw_brush.__gui_definition__[0]
        (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
        assert tuple(host.cache.graph.rect(node)[2:]) == (WIDTH, SHALLOW)
    finally:
        host.close()


def test_an_untouched_brush_is_idle(show):
    host = show(input_value=(10, 20), series=SERIES)
    executor = host.cache.executor
    executor.end_frame()
    host.frame()
    assert not executor.end_frame()
