"""`draw_curves` (view/common/curves_view.py): empty and odd inputs, no rerun on the same arguments,
and the per column min/max of `decimate`."""
import numpy as np
import pytest

from editor_host import Host
from meltygui.view.common import curves_view
from meltygui.view.common.curves_view import Arrays, decimate, draw_curves

RUNS = {'a': (0., 1., 2., 3.), 'b': [3., 2., 1., 0.]}


def app(input_value=None, **arguments):
    return draw_curves(input_value, name='curves', left=10., top=10., width=200., height=100., **arguments)


@pytest.fixture
def show():
    hosts = []

    def make(**arguments):
        hosts.append(Host(app, **arguments))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


@pytest.mark.parametrize('runs, span', [
    (None, None), ({}, None), ({'a': (1.,)}, None), ({'a': (1., 2.)}, (1, 1)),
    ({'a': (1., float('nan'), 3., float('inf'), 5.)}, None), ({'a': (float('nan'),) * 3}, None),
    ({'a': (1., 2., 3.), 'b': (4.,)}, None), (RUNS, (-5, 99)), (RUNS, (3, 1)), (RUNS, (9, 12)),
    ({'a': np.arange(5000.)}, None)])
def test_renders(show, runs, span):
    show(input_value=runs, span=span).frame()


@pytest.fixture
def lines(monkeypatch):
    """Calls of the line drawer: one per series per body run."""
    calls, real = [], curves_view._line
    monkeypatch.setattr(curves_view, '_line', lambda *a: (calls.append(a), real(*a))[1])
    return calls


def test_each_series_is_drawn(show, lines):
    show(input_value=RUNS, span=(0, 3))
    assert len(lines) == 2


def test_same_arguments_do_not_rerun(show, lines):
    runs, span = dict(RUNS), (0, 3)
    host = show(input_value=runs, span=span)
    ran = len(lines)
    host.frame()
    host.frame(input_value=runs, span=span)
    assert len(lines) == ran
    host.frame(span=(0, 2))
    assert len(lines) == 2 * ran


def test_arrays_cached_by_identity_and_pruned():
    cache, a, b = Arrays(), (1., 2.), [3., 4.]
    first = cache.get({'a': a, 'b': b})
    assert cache.get({'a': a, 'b': b})['a'] is first['a']
    cache.get({'a': a})
    assert len(cache.kept) == 1


def test_decimate_min_max_per_column():
    values = np.array([1., 5., 2., 2., 9., -1., 3., 4.])
    low, high = decimate(values, 0, 7, 4)
    assert low.tolist() == [1., 2., -1., 3.] and high.tolist() == [5., 2., 9., 4.]
    low, high = decimate(values, 1, 7, 3)              # 7 steps over 3 columns: 3, 2, 2 steps
    assert low.tolist() == [2., -1., 3.] and high.tolist() == [5., 9., 4.]


def test_decimate_gaps_and_short_series():
    values = np.array([np.nan, np.nan, 1., 2., np.inf, 4.])
    low, high = decimate(values, 0, 5, 3)
    assert np.isnan(low[0]) and low[1:].tolist() == [1., 4.] and high[1:].tolist() == [2., 4.]
    low, high = decimate(np.array([1., 2., 3.]), 0, 7, 4)       # series ends inside the span
    assert low[:2].tolist() == [1., 3.] and np.isnan(low[2:]).all()
