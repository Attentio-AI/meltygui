"""`draw_sparkline` (view/common/sparkline_view.py): its size when it wraps, is fixed or fills, and the inputs it survives."""
import math
import time

import pytest

from editor_host import Host
from test_button_view import ROW
from meltygui.view.common.sparkline_view import BUCKETS, INSET, draw_sparkline, runs, shape


def app(input_value=(), **size):
    return draw_sparkline(input_value, name='spark', left=10.0, top=10.0, **size)


@pytest.fixture
def show():
    hosts = []

    def make(values, **size):
        hosts.append(Host(app, input_value=values, **size))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def size(host):
    body = draw_sparkline.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return tuple(host.cache.graph.rect(node)[2:])


def test_wrapping_height_is_a_row(show):
    assert size(show((1.0, 2.0, 3.0), width=100.0, height=None)) == (100.0, ROW)


def test_fixed_size_is_kept(show):
    assert size(show((1.0, 2.0, 3.0), width=80.0, height=40.0)) == (80.0, 40.0)


def test_empty_keeps_its_size(show):
    assert size(show((), width=80.0, height=None)) == (80.0, ROW)


def test_fills_width_by_default(show):
    width, _ = size(show((1.0, 2.0), width=1e8, height=30.0))
    assert width > 100.0


@pytest.mark.parametrize('values', [(5.0,), (2.0, 2.0, 2.0), (1.0, math.nan, 3.0, math.inf, -math.inf, 2.0),
                                    (math.nan,), (math.inf, math.inf), [1.0, 2.0]])
def test_odd_inputs_do_not_raise(show, values):
    assert size(show(values, width=60.0, height=30.0)) == (60.0, 30.0)


@pytest.mark.parametrize('width', [0.0, 1.0, 2.5])
def test_tiny_widths_do_not_raise(show, width):
    show((1.0, 3.0, 2.0), width=width, height=30.0)


def test_span_is_accepted_and_clips(show):
    show((-50.0, 0.5, 50.0), span=(0.0, 1.0), width=60.0, height=30.0)
    (shown,) = shape((-50.0, 0.5, 50.0), 0.0, 1.0, 30.0)
    assert shown == [(0.0, 28.0), (0.5, 15.0), (1.0, 2.0)]


def test_flat_series_is_centered():
    assert {y for _, y in shape((3.0, 3.0), 3.0, 3.0, 30.0)[0]} == {15.0}


def test_nan_breaks_the_line():
    assert runs((1.0, math.nan, 2.0, 3.0)) == [(0, [1.0]), (2, [2.0, 3.0])]


def test_long_series_keeps_spikes_and_is_fast(show):
    values = [0.0] * 20000
    values[12345] = 9.0
    (shown,) = shape(values, 0.0, 9.0, 30.0)
    assert len(shown) <= 2 * BUCKETS and min(y for _, y in shown) == INSET
    host = show(values, width=100.0, height=20.0)
    start = time.perf_counter()
    for at in range(100):                           # a new width each frame: the shape is reused
        host.frame(width=100.0 + at)
    assert time.perf_counter() - start < 1.0
