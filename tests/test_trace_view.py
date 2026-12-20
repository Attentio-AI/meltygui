"""`draw_trace` (view/common/trace_view.py): scrub to a step, the keys after a press, the readout's highlight."""
import pytest
from editor_host import Host
from explorer_support import clean, nodes, where

import meltygui.core.windowing.window_constants as glfw
from meltygui.rust import draw_readout, draw_trace
from meltygui.view.common.trace_view import scrub

RUNS = {'a': tuple(float(i) for i in range(101)), 'b': tuple(100. - i for i in range(101)), 'short': (1., 2.)}


@pytest.fixture
def show():
    hosts = []

    def make(step=0, series=RUNS, span=None):
        host = Host(draw_trace, input_value=step, series=series, span=span, left=0., top=0., width=900., height=400.)
        hosts.append(host)
        clean(host)
        return host
    yield make
    for host in hosts:
        clean(host)
        host.close()


def plot(host):
    (node,) = nodes(host, scrub)
    return where(host, node)


def test_a_press_and_a_drag_scrub(show):
    host = show()
    x, y, w, h = plot(host)
    host.frame((x + w * .5, y + h * .5), True)
    assert host.result == (True, 50)
    host.frame((x + w * .25, y + h * .5), True)
    assert host.result == (True, 25)
    host.frame((x + w * 2, y + h * .5), True)       # past the edge: the last step
    assert host.result == (True, 100)
    host.frame((x + w * 2, y + h * .5), False)


def test_keys_after_a_press(show):
    host = show(span=(10, 20))
    x, y, w, h = plot(host)
    host.click(x + w * .5, y + h * .5)
    assert host.arguments['input_value'] == 15
    host.frame(keys=[(glfw.KEY_RIGHT, 0)])
    assert host.arguments['input_value'] == 16
    host.frame(keys=[(glfw.KEY_END, 0), (glfw.KEY_RIGHT, 0)])
    assert host.arguments['input_value'] == 20
    host.frame(keys=[(glfw.KEY_HOME, 0), (glfw.KEY_LEFT, 0)])
    assert host.arguments['input_value'] == 10


def test_hovering_a_run_draws_it_bold(show, monkeypatch):
    from meltygui.view.common import trace_view
    bold = []
    real = trace_view.draw_lines
    monkeypatch.setattr(trace_view, 'draw_lines', lambda *a, **k: bold.append(k['bold']) or real(*a, **k))
    host = show(step=5)
    (node,) = nodes(host, draw_readout)
    x, y, w, h = where(host, node)
    line = h / (len(RUNS) + 1)
    host.frame((x + 20., y + 2.5 * line))
    host.frame()
    assert bold[-1] == 'b'
    host.frame((-50., -50.))
    host.frame()
    assert bold[-1] is None
    assert host.result == (False, 5)


def test_empty_and_odd_input(show):
    assert show(series={}).result == (False, 0)
    assert show(series=None, span=(5, 2)).result == (False, 0)
    assert show(step=500, span=(90, 10)).result == (False, 500)   # beyond the span: kept, not drawn


def test_no_idle_runs(show):
    host = show()
    host.frame()
    executor = host.cache.executor
    before = executor.runs
    host.frame()
    assert executor.runs == before
