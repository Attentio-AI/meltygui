"""draw_trace (view/common/trace_view.py): press, drag and keys move the step inside the span."""
import pytest
from editor_host import Host

import meltygui.core.windowing.window_constants as glfw
import meltygui.view.common.trace_view as trace_view
from meltygui.rust import draw_lines, draw_trace
from meltygui.view.common.lines_view import place

LEFT = TOP = 10.0
SERIES = {'a': tuple(float(i) for i in range(1000)), 'b': tuple(float(-i) for i in range(1000))}


@pytest.fixture
def show():
    hosts = []

    def make(**arguments):
        hosts.append(Host(draw_trace, left=LEFT, top=TOP, width=800.0, height=400.0, **arguments))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def plot(host):
    body = draw_lines.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return host.cache.graph.rect(node)


def test_press_drag_and_keys_move_the_step(show):
    host = show(input_value=0, series=SERIES, span=(100, 300))
    host.frame()
    x, y, width, height = plot(host)
    assert host.frame((LEFT + x + place(200, (100, 300), width), TOP + 50.0), True) == (True, 200)
    assert host.frame((LEFT + 10_000.0, TOP + 50.0)) == (True, 300)       # dragged past the end
    host.frame(down=False)
    assert host.frame(keys=[(glfw.KEY_LEFT, 0)]) == (True, 299)
    assert host.frame(keys=[(glfw.KEY_LEFT, glfw.MOD_SHIFT)]) == (True, 289)
    assert host.frame(keys=[(glfw.KEY_HOME, 0)]) == (True, 100)
    assert host.frame(keys=[(glfw.KEY_LEFT, 0)]) == (False, 100)          # held at the edge
    assert host.frame(keys=[(glfw.KEY_END, 0)]) == (True, 300)


def test_a_step_outside_the_span_is_brought_in(show):
    assert show(input_value=900, series=SERIES, span=(100, 300)).result == (True, 300)


def test_empty_and_missing(show):
    host = show(input_value=5, series={})
    assert host.result == (False, 5)
    host.frame((LEFT + 50.0, TOP + 50.0), True)
    assert host.frame(series=None, down=False) == (False, 5)


def test_idle_frames_run_nothing(show, monkeypatch):
    host = show(input_value=0, series=SERIES, span=None)
    runs = []
    real = trace_view.whole
    monkeypatch.setattr(trace_view, 'whole', lambda series: runs.append(1) or real(series))
    for _ in range(5):
        host.frame()
    assert not runs
