"""Drive draw_lines through the headless host: ranges, geometry, decimation, gaps, smoke."""
import math
import time

import numpy as np
import pytest
from editor_host import Host

from meltygui.view.common.lines_view import INSET, _points, draw_lines, fit, y_of

NAN = float('nan')


@pytest.fixture
def show():
    hosts = []

    def open_view(**arguments):
        host = Host(draw_lines, left=0.0, top=0.0, **arguments)
        hosts.append(host)
        return host

    yield open_view
    for host in hosts:
        host.close()


def test_fit_pads_and_ignores_nonfinite_and_outside():
    low, high = fit({'a': (0.0, 1.0, NAN, math.inf, 100.0)}, (0, 1))
    assert low < 0.0 and 1.0 < high < 1.5
    assert fit({'a': (0.0, 1.0), 'b': (-2.0, 3.0)}, None)[0] < -2.0


def test_fit_is_never_empty():
    for series, span in [({}, None), ({'a': ()}, None), ({'a': (NAN, NAN)}, (0, 1)), ({'a': (2.0, 2.0)}, (0, 1)), ({'a': (0.0,)}, (5, 9))]:
        low, high = fit(series, span)
        assert low < high


def test_y_of_is_inset_and_inverted():
    assert y_of(1.0, (0.0, 1.0), 100.0) == INSET
    assert y_of(0.0, (0.0, 1.0), 100.0) == 100.0 - INSET


def test_decimation_keeps_about_two_points_per_pixel_and_spikes():
    a = np.zeros(20000)
    a[12345] = 9.0
    x, values, ok = _points(a, (0, 19999), 400.0)
    assert len(x) == pytest.approx(2 * 388, abs=2)
    assert values.max() == 9.0 and ok.all()
    assert x[0] >= INSET and x[-1] <= 400.0 - INSET
    few, _, _ = _points(a[:100], (0, 99), 400.0)
    assert len(few) == 100


def test_nonfinite_values_are_gaps():
    a = np.array([1.0, 2.0, NAN, 3.0, math.inf])
    _, _, ok = _points(a, (0, 4), 400.0)
    assert ok.tolist() == [True, True, False, True, False]
    _, values, ok = _points(np.where(np.arange(5000) < 2500, NAN, 1.0), (0, 4999), 200.0)
    assert not ok[:100].any() and ok[-100:].all()


def test_smoke_empty_and_missing_input(show):
    host = show(input_value={}, width=200.0, height=100.0)
    for arguments in [dict(input_value={'a': ()}), dict(input_value={'a': (1.0, 2.0)}, span=None, step=1),
                      dict(input_value={'a': (1.0,)}, span=(0, 0), step=0), dict(span=(5, 9), step=7),
                      dict(input_value={'a': (NAN, NAN)}, span=(0, 1), step=0), dict(span=(3, 1))]:
        host.frame(**arguments)


def test_frame_with_step_draws(show):
    series = {'loss': tuple(math.sin(i / 20) for i in range(300)), 'acc': tuple(i / 300 for i in range(300))}
    host = show(input_value=series, span=(10, 250), step=100, width=300.0, height=120.0)
    assert host.frame(step=None) is not None
    host.frame(step=999)
    host.frame(step=10)


def test_draw_time_ten_series_20k(show):
    series = {f'run{k}': tuple(math.sin(i / 50 + k) for i in range(20000)) for k in range(10)}
    host = show(input_value=series, step=5000, width=800.0, height=300.0)
    start = time.perf_counter()
    for i in range(5):
        host.frame(step=5000 + i)                       # a new step runs the body again
    ms = (time.perf_counter() - start) * 200
    print(f'draw_lines 10x20k: {ms:.1f} ms')
    assert ms < 60
