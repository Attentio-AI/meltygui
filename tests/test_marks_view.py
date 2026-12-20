"""draw_marks and events, headless."""
import time

import numpy as np
import pytest
from editor_host import Host

from meltygui.view.common.marks_view import draw_marks, events
from meltygui.view.common.lines_view import place


def noisy(spikes, n=2000, seed=0):
    rng = np.random.default_rng(seed)
    v = np.cumsum(rng.normal(0, 0.01, n))
    for t, h in spikes:
        v[t:] += h
    return tuple(v)


def test_events_find_spikes_and_suppress_neighbours():
    runs = {'a': noisy([(500, 5), (1500, -4)]), 'b': noisy([(900, 3)], seed=1)}
    assert events(runs, count=3) == [500, 900, 1500]
    assert events(runs, count=3, spacing=1) == [500, 900, 1500]
    near = {'a': noisy([(500, 5), (502, 4.9)])}
    assert sum(abs(t - 500) < 50 for t in events(near, count=3, spacing=50)) == 1


def test_events_empty_nan_short():
    assert events({}) == []
    assert events({'a': (1.0,)}) == []
    assert events({'a': ()}) == []
    v = list(noisy([(100, 5)], n=300))
    v[50] = float('nan')
    v[200] = float('inf')
    assert events({'a': tuple(v)}, count=1) == [100]
    assert events({'a': (float('nan'),) * 10}) == []
    assert events({'a': (1.0,) * 10}) == []


def test_events_fast():
    rng = np.random.default_rng(0)
    runs = {i: tuple(rng.normal(size=20000).cumsum()) for i in range(10)}
    start = time.perf_counter()
    events(runs)
    assert time.perf_counter() - start < 0.25


@pytest.fixture
def strip():
    hosts = []

    def make(**arguments):
        host = Host(draw_marks, left=0.0, top=0.0, **arguments)
        hosts.append(host)
        host.frame()
        return host

    yield make
    for host in hosts:
        host.close()


def press(host, x):
    point = (x, 5.0)
    host.frame(point, False)
    result = host.frame(point, True)
    host.frame(point, False)
    return result


def test_press_mark_and_away(strip):
    host = strip(input_value=None, steps=(10, 50, 90), span=(0, 100), width=400.0)
    assert press(host, place(50, (0, 100), 400.0)) == (True, 50)
    assert press(host, place(90, (0, 100), 400.0) + 3) == (True, 90)
    away = press(host, place(10, (0, 100), 400.0) + 60)
    assert away[0] is False
    assert press(host, place(90, (0, 100), 400.0)) == (False, 90)


def test_none_span_and_empty(strip):
    assert strip(input_value=None, steps=(1, 2), span=None, width=200.0).result == (False, None)
    assert strip(input_value=3, steps=(), span=(0, 9), width=200.0).result == (False, 3)
