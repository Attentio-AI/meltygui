"""`draw_sparkline` (view/common/sparkline_view.py): its size, odd input, and that it runs once."""
import math

import pytest

from editor_host import Host
from meltygui.view.common.sparkline_view import buckets, draw_sparkline
from meltygui.view.common.value_view import LEAD

ROW = 13.0 + 2.0 * LEAD          # a wrapped height at the test context's font, as in test_button_view
NAN, INF = math.nan, math.inf


@pytest.fixture
def show():
    hosts = []

    def make(values, **arguments):
        arguments.setdefault('height', None)
        hosts.append(Host(draw_sparkline, input_value=values, key='run', left=10.0, top=10.0, **arguments))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def size(host):
    body = draw_sparkline.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return tuple(host.cache.graph.rect(node)[2:])


def test_a_wrapped_height_is_one_row(show):
    assert size(show((1., 2., 3.), width=80.0))[1] == ROW


def test_a_fixed_size_is_kept(show):
    assert size(show((1., 2., 3.), width=90.0, height=30.0)) == (90.0, 30.0)


@pytest.mark.parametrize('values', [(), [], (1.,), (2., 2., 2.), (NAN, INF, -INF), (1., NAN, 3., INF, 2.),
                                    (NAN,), tuple(math.sin(i / 50) for i in range(10_000))])
def test_odd_input_draws(show, values):
    show(values, width=100.0, height=24.0)


def test_sequences_and_span_and_mark(show):
    np = pytest.importorskip('numpy')
    show(np.linspace(0, 1, 500), width=100.0, height=24.0, span=(0.2, 0.4), mark=250, color=(2.5, .5, 0., .8))
    show([3., 1., 2.], width=100.0, height=24.0, mark=2)
    show((1., 2.), width=100.0, height=24.0, mark=99)       # a mark past the end is ignored


def test_idle_frame_does_not_run_again(show):
    host = show(tuple(range(1000)), width=100.0, height=24.0)
    runs = host.cache.executor.runs
    host.frame()
    host.frame()
    assert host.cache.executor.runs == runs


def test_decimation_bounds_the_points():
    columns = buckets([math.sin(i / 7) for i in range(20_000)], 100)
    assert len(columns) == 100 and columns[0][0] == 0. and columns[-1][0] == 1.
    assert buckets([1., NAN, 3.], 100) == [(0., 1., 1.), None, (1., 3., 3.)]
    assert buckets([1., NAN, 3., 4.] * 50, 10)[0] is not None
