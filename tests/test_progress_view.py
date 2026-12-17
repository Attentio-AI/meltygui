"""`draw_progress` (view/common/progress_view.py): the bar's share, its size, and many jobs in any order.

The apps run through the GL test host.
"""
import math

import pytest

from editor_host import Host
from meltygui.view.common import progress_view
from meltygui.view.common.progress_view import draw_progress, share
from meltygui.view.common.value_view import LEAD

ROW = 13.0 + 2.0 * LEAD             # a row at the test context's font (13)


@pytest.fixture
def show():
    hosts = []

    def make(app, **arguments):
        hosts.append(Host(app, **arguments))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


@pytest.fixture
def runs(monkeypatch):
    """The values the bodies drew, in order: `share` is called once per run."""
    seen = []

    def counted(value):
        seen.append(value)
        return share(value)
    monkeypatch.setattr(progress_view, 'share', counted)
    return seen


def rects(host):
    body = draw_progress.__gui_definition__[0]
    return [tuple(host.cache.graph.rect(node)) for node, record in host.cache.records.items() if record[2] is body]


def jobs(input_value=None):
    # A row pitch, as a list gives: a bar that wraps its height runs again when it moves.
    for at, (key, done) in enumerate(input_value):
        draw_progress(done, key=key, left=0.0, top=at * 30.0, width=200.0, height=ROW)


def test_share_holds_the_bar_inside_the_track():
    assert [share(v) for v in (-0.5, 0.0, 0.25, 1.0, 3.0)] == [0.0, 0.0, 0.25, 1.0, 1.0]
    assert share(math.nan) == 0.0


def test_sizes(show):
    host = show(lambda: draw_progress(0.5, name='bar', left=0.0, top=0.0, width=120.0))
    assert rects(host)[0][2:] == (120.0, ROW)
    host = show(lambda: draw_progress(0.5, name='bar', left=0.0, top=0.0, width=None))
    assert 20.0 < rects(host)[0][2] < 120.0


def test_no_value_and_odd_values_draw(show):
    for value in (None, -1.0, 2.5, math.nan, 1):
        host = show(lambda value=value: draw_progress(value, name='bar', left=0.0, top=0.0, width=100.0)
                    if value is not None else draw_progress(name='bar', left=0.0, top=0.0, width=100.0))
        assert host.result[0] is False


def test_idle_runs_nothing_and_a_reorder_runs_no_bar(show, runs):
    order = [('a', 0.1), ('b', 0.6), ('c', 1.0)]
    host = show(jobs, input_value=order)
    assert sorted(runs) == [0.1, 0.6, 1.0]
    runs.clear()
    host.frame()
    host.frame((50.0, 40.0), True)              # a press and release over a bar: no input of its own
    host.frame((50.0, 40.0), False)
    assert runs == []
    host.frame(input_value=list(reversed(order)))
    assert runs == []                           # moved, each bar keeps its drawing
    assert sorted(r[1] for r in rects(host)) == [0.0, 30.0, 60.0]
    host.frame(input_value=[('c', 1.0), ('b', 0.7), ('a', 0.1)])
    assert runs == [0.7]                        # only the job that moved on
