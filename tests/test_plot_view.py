"""`draw_plot` (view/common/plot_view.py): empty and non-finite data, sizes, decimation, the mark and the cache."""
import math
import time

import numpy as np
import pytest

from editor_host import Host
from meltygui.view.common import plot_view
from meltygui.view.common.plot_view import (EMPTY, HUES, MARGIN, WRAPPED, Plot, colors, compute, dots, draw_plot)
from meltygui.view.common.scrub_view import column

NAN = float('nan')


def app(input_value=None, **arguments):
    return draw_plot(input_value, name='plot', left=10.0, top=10.0, **arguments)


@pytest.fixture
def show():
    hosts = []

    def make(series, **arguments):
        hosts.append(Host(app, input_value=series, **arguments))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def size(host):
    body = draw_plot.__gui_definition__[0]
    (node,) = [n for n, record in host.cache.records.items() if record[2] is body]
    return tuple(host.cache.graph.rect(node)[2:])



def test_empty_data_draws_nothing_and_does_not_raise(show):
    for series in ({}, {'a': ()}, {'a': (), 'b': ()}, None):
        show(series, width=200.0, height=100.0).frame()
    assert compute({}, None, 200.0, 100.0) is EMPTY
    assert compute({'a': (1.0, 2.0)}, (5, 2), 200.0, 100.0).lines == ()
    assert compute({'a': (1.0, 2.0)}, (5, 9), 200.0, 100.0).lines == ()


def test_non_finite_values_break_the_line(show):
    series = {'a': (1.0, NAN, 3.0, 4.0, math.inf, 6.0)}
    show(series, width=200.0, height=100.0, mark=1).frame()
    runs = compute(series, None, 200.0, 100.0).lines[0][1]
    assert [len(run) for run in runs] == [1, 2, 1]
    assert compute({'a': (NAN, NAN)}, None, 200.0, 100.0).lines == []


def test_sizes(show):
    assert size(show({'a': (1.0, 2.0)}, width=120.0, height=80.0)) == (120.0, 80.0)
    assert size(show({'a': (1.0, 2.0)}, width=120.0, height=None)) == (120.0, WRAPPED)
    assert size(show({'a': (1.0, 2.0)}, width=None, height=50.0))[1] == 50.0
    assert size(show({}, width=1e8, height=1e8))[0] > 120.0


def test_a_span_is_clamped_and_flat_data_is_centred():
    found = compute({'a': (2.0,) * 5}, (-3, 99), 100.0, 60.0)
    assert (found.lo, found.hi) == (0, 4)
    assert {y for _, y in found.lines[0][1][0]} == {30.0}
    assert compute({'a': (0.0, 1.0)}, None, 100.0, 60.0).lines[0][1][0][0][1] == 60.0 - MARGIN


def test_decimation_keeps_a_single_spike():
    values = [0.0] * 100_000
    values[54_321] = 7.0
    found = compute({'a': tuple(values)}, None, 800.0, 300.0)
    name, runs, bars = found.lines[0]
    assert runs == [] and len(bars) == 800
    assert found.top == 7.0
    spike_x = column(54_321, 0, 99_999, 800.0)
    (spike,) = [bar for bar in bars if bar[1] == MARGIN]     # the spike reaches the top
    assert spike[0] <= spike_x <= spike[2]
    assert all(b[1] <= a[3] and a[1] <= b[3] for a, b in zip(bars, bars[1:]))   # neighbours touch


def test_mark_dot_is_where_the_scrubber_puts_the_step():
    series = {'a': (0.0, 1.0, 2.0, 3.0), 'b': (3.0, NAN, 1.0, 0.0)}
    found = compute(series, (1, 3), 90.0, 50.0)
    got = dots(found, series, 2, 90.0, 50.0)
    assert [(n, x) for n, x, _ in got] == [('a', column(2, 1, 3, 90.0)), ('b', column(2, 1, 3, 90.0))]
    assert [n for n, *_ in dots(found, series, 1, 90.0, 50.0)] == ['a']         # b is nan there
    assert dots(found, series, 0, 90.0, 50.0) == dots(found, series, None, 90.0, 50.0) == []


def test_colors_are_stable_distinct_and_wide_gamut():
    names = [f'run {i}' for i in range(HUES)]
    tints = colors(names)
    assert len(set(tints.values())) == HUES                          # shown together, all differ
    assert colors(['run 3'])['run 3'] == colors(['run 3', 'x'])['run 3']   # a name keeps its hue
    assert any(min(tint) < 0.0 for tint in tints.values())           # some lie outside sRGB


def test_only_the_mark_changing_reuses_the_points(show, monkeypatch):
    runs = []
    original = plot_view.compute
    monkeypatch.setattr(plot_view, 'compute', lambda *a: runs.append(a) or original(*a))
    series = {'a': tuple(float(i) for i in range(50)), 'b': tuple(float(-i) for i in range(50))}
    host = show(series, width=200.0, height=100.0, mark=1)
    host.frame()
    assert len(runs) == 1
    host.frame(mark=7)
    host.frame(mark=None)
    assert len(runs) == 1
    host.frame(span=(5, 20))
    assert len(runs) == 2
    host.frame(input_value={'a': series['a'], 'b': tuple(list(series['b']))}, span=(5, 20))
    assert len(runs) == 3


def test_plot_cache_object_is_kept():
    plot, series = Plot(), {'a': (1.0, 2.0)}
    first = plot.get(series, None, 100.0, 50.0)
    assert plot.get(series, None, 100.0, 50.0) is first and plot.computes == 1
    assert plot.held == (series['a'],)


def test_timings(show, capsys):
    rng = np.random.default_rng(0)
    series = {f's{i}': tuple(rng.standard_normal(100_000).tolist()) for i in range(8)}
    t = time.perf_counter()
    found = compute(series, None, 800.0, 300.0)
    first = time.perf_counter() - t
    plot = Plot()
    plot.get(series, None, 800.0, 300.0)
    t = time.perf_counter()
    for _ in range(100):
        plot.get(series, None, 800.0, 300.0)
        dots(found, series, 500, 800.0, 300.0)
    mark_only = (time.perf_counter() - t) / 100
    with capsys.disabled():
        print(f'\nplot compute first {first * 1e3:.1f} ms, mark-only (cache hit + dots) {mark_only * 1e3:.3f} ms')
    assert mark_only < 1e-3
    host = show(series, width=800.0, height=300.0, mark=1)
    host.frame()
    t = time.perf_counter()
    for i in range(20):
        host.frame(mark=i + 2)
    frame = (time.perf_counter() - t) / 20
    with capsys.disabled():
        print(f'whole host frame, mark-only: {frame * 1e3:.2f} ms')
