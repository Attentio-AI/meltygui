"""`draw_lines` (view/common/lines_view.py): the pure reduction and span, and the view in the GL test host."""
import numpy as np
import pytest

from editor_host import Host
from meltygui.view.common import lines_view
from meltygui.view.common.lines_view import clamp, draw_lines, reduce, runs


@pytest.fixture
def show():
    hosts = []

    def make(series, **arguments):
        box = dict(width=300.0, height=60.0) | arguments
        hosts.append(Host(draw_lines, input_value=series, left=0.0, top=0.0, **box))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def test_a_single_step_spike_survives_reduction():
    values = np.zeros(200000)
    values[123457] = 9.0
    steps, ys = reduce(values, 1000)
    assert len(ys) == 2000 and ys.max() == 9.0 and ys.min() == 0.0
    assert steps[np.argmax(ys)] == pytest.approx(123457, abs=100)


def test_short_series_is_drawn_directly():
    steps, ys = reduce(np.array([1.0, 2.0, 3.0]), 1000)
    assert list(steps) == [0, 1, 2] and list(ys) == [1.0, 2.0, 3.0]


def test_nan_inside_a_slice_is_ignored_and_runs_break_at_it():
    assert not np.isnan(reduce(np.array([np.nan, 1.0] * 4), 2)[1]).any()
    assert [(int(a), int(b)) for a, b in runs(np.array([True, True, False, True]))] == [(0, 2), (3, 4)]


def test_span_is_clamped():
    assert clamp(10, None) == (0, 9)
    assert clamp(10, (3, 5)) == (3, 5)
    assert clamp(10, (-5, 99)) == (0, 9)


@pytest.mark.parametrize('series', [
    {}, {'a': ()}, {'a': (1.0,)}, {'a': (1.0, float('nan'), 2.0, float('inf'), 3.0, 4.0)},
    {'a': (float('nan'),) * 5}, {'a': (2.0,) * 5},
    {'a': tuple(np.sin(np.arange(200000) / 50.0)), 'b': tuple(np.arange(200000.0))},
])
def test_draws_without_error(show, series):
    show(series).frame()


def test_span_beyond_the_history_and_a_zero_box_draw_nothing_wrong(show, monkeypatch):
    series = {'a': tuple(float(i) for i in range(50))}
    seen = []
    original = lines_view.reduce
    monkeypatch.setattr(lines_view, 'reduce', lambda v, c: seen.append(len(v)) or original(v, c))
    show(series, span=(-10, 500))
    show(series, span=(40, 3))
    show(series, width=0.0, height=0.0)
    assert seen == [50]                                  # clamped to all 50 steps; the others draw nothing


def test_idle_frame_does_not_rerun(show, monkeypatch):
    calls = []
    original = lines_view.reduce
    monkeypatch.setattr(lines_view, 'reduce', lambda *a: calls.append(1) or original(*a))
    host = show({'a': tuple(float(i) for i in range(100))})
    assert calls == [1]
    host.frame()
    assert calls == [1]
