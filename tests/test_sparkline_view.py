"""Draw sparklines through the hidden host: odd inputs, bounds, height and idle."""
import pytest
from editor_host import Host

from meltygui.rust import draw_sparkline
from meltygui.view.common.value_view import row

NAN, INF = float('nan'), float('inf')


@pytest.fixture
def show():
    hosts = []

    def open_line(values, **arguments):
        host = Host(draw_sparkline, left=10.0, top=10.0, width=200.0, input_value=values, **arguments)
        hosts.append(host)
        host.frame()
        return host

    yield open_line
    for host in hosts:
        host.close()


@pytest.mark.parametrize('values', [(), (1.0,), (2.0, 2.0, 2.0), (NAN, 1.0, INF, -INF, 3.0), (NAN, INF),
                                    [0.5] * 5000, list(range(10))])
def test_odd_inputs_draw(show, values):
    show(values)


def test_bounds_and_wrap_height(show):
    host = show((1.0, 2.0, 3.0), bounds=(0.0, 10.0))
    graph = host.cache.graph
    heights = {graph.rect(node)[3] for node in host.cache.records}
    assert row() in heights
    host.frame(input_value=(1.0, 2.0, 3.0), bounds=(5.0, 5.0))      # empty range
    host.frame(input_value=(1.0, 20.0), bounds=(0.0, 10.0))          # outside the range


def test_idle_frames_do_not_rerun(show):
    host = show((1.0, 3.0, 2.0))
    runs = host.cache.executor.runs
    host.frame()
    host.frame()
    assert host.cache.executor.runs == runs
