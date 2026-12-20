"""`draw_brush` (view/common/brush_view.py): narrow the interval from the whole history and get back to it."""
import pytest
from editor_host import Host
from explorer_support import clean, nodes, where

from meltygui.rust import draw_brush, draw_range

RUNS = {'a': tuple(float(i % 17) for i in range(1001)), 'b': (1., float('nan'), 3.)}


@pytest.fixture
def show():
    hosts = []

    def make(span=None, series=RUNS):
        host = Host(draw_brush, input_value=span, series=series, left=0., top=0., width=1000., height=120.)
        hosts.append(host)
        clean(host)
        return host
    yield make
    for host in hosts:
        clean(host)
        host.close()


def box(host):
    (node,) = nodes(host, draw_range)
    return where(host, node)


def test_sweep_from_the_whole_then_double_click_back(show):
    host = show()
    x, y, w, h = box(host)
    for at in (.2, .3, .4):
        host.frame((x + w * at, y + h * .5), True)
    host.frame((x + w * .4, y + h * .5), False)
    assert host.arguments['input_value'] == (200, 400)
    host.click(x + w * .3, y + h * .5, count=2)
    assert host.arguments['input_value'] == (0, 1000)


def test_an_unedited_span_comes_back_as_given(show):
    assert show(series={}, span=(10, 20)).result == (False, (10, 20))   # no history yet: the caller keeps its span
    assert show(span=(900, 5000)).result == (False, (900, 5000))
    assert show().result == (False, None)


def test_no_idle_runs(show):
    host = show((100, 200))
    host.frame()
    executor = host.cache.executor
    before = executor.runs
    host.frame()
    assert executor.runs == before
