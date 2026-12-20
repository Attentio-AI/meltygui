"""`draw_trace` (view/common/trace_view.py): the plot and the readout share one step, and the
step goes back to the caller.

The app is one trace at (10, 10), 600 by 300, driven through the GL test host.
"""
import pytest
from editor_host import Host

from meltygui.view.common.curves_view import INSET, Plot, draw_curves
from meltygui.view.common.readout_view import draw_readout
from meltygui.view.common.trace_view import draw_trace
from meltygui.view.common.value_view import draw_int, row
from meltygui.core.windowing.window_constants import KEY_A, KEY_ENTER, MOD_CONTROL as CTRL

LEFT, TOP = 10., 10.
RUNS = {'a': tuple(float(i) for i in range(101)), 'b': tuple(100. - i for i in range(101))}


@pytest.fixture
def host():
    made = Host(draw_trace, input_value=20, series=RUNS, span=(0, 100), left=LEFT, top=TOP, width=600., height=300.)
    made.frame()
    yield made
    made.close()


def plot_point(host, share):
    """A point in the plot at `share` of the way from its first step to its last."""
    x, y, width, height = origin(host, draw_curves)
    return x + INSET + share * (width - 2 * INSET), y + height / 2


def origin(host, view):
    """The view's box in window coordinates: its rect offset by every parent's."""
    body = view.__gui_definition__[0]
    cache = host.cache
    (node,) = [node for node, record in cache.records.items() if record[2] is body]
    x, y = cache.position(node)
    return (x, y, *cache.graph.rect(node)[2:])


def test_a_press_in_the_plot_returns_the_step(host):
    point = plot_point(host, .5)
    result = host.frame(point, True)
    host.frame(point, False)
    assert result == (True, 50)
    assert host.arguments['input_value'] == 50


def test_the_values_sit_below_the_step_field_beside_the_plot(host):
    assert host.result == (False, 20)
    px, _, pw, _ = origin(host, draw_curves)
    fx, fy, _, fh = origin(host, draw_int)
    rx, ry, _, rh = origin(host, draw_readout)
    assert fx >= px + pw and rx == fx
    assert ry >= fy + fh and rh == pytest.approx(2 * row(), abs=1.)


def test_a_typed_step_reaches_the_caller(host):
    fx, fy, fw, fh = origin(host, draw_int)
    host.click(fx + fw / 2, fy + fh / 2)
    result = host.frame(None, None, keys=[(KEY_A, CTRL)], text='')
    host.frame(None, None, text='73')
    result = host.frame(None, None, keys=[(KEY_ENTER, 0)])
    for _ in range(2):
        if result[0]:
            break
        result = host.frame()
    assert result == (True, 73)


def test_the_first_callers_case_draws_lines_and_stacks_the_values(monkeypatch):
    """draw_trace(107, three 241 point runs, span=(0, 240)) in an 816 by 480 pane, through meltygui.rust."""
    import math
    from meltygui.rust import draw_trace as public
    runs = {f'run{k}': tuple(math.exp(-k * i / 240.) for i in range(241)) for k in (1, 2, 3)}
    fits = []
    real = Plot.fit
    monkeypatch.setattr(Plot, 'fit', lambda plot, *a: (fits.append(plot), real(plot, *a)))
    made = Host(public, input_value=107, series=runs, span=(0, 240), left=0., top=0., width=816., height=480.)
    try:
        made.frame()
        assert made.result == (False, 107)
        assert fits and sum(len(row.lines) for row in fits[-1].rows.values()) == 3
        fx, fy, _, fh = origin(made, draw_int)
        _, ry, _, rh = origin(made, draw_readout)
        assert ry >= fy + fh and rh == pytest.approx(3 * row(), abs=1.)
    finally:
        made.close()


def test_the_stub_lists_series_and_span():
    import ast
    from pathlib import Path
    stub = ast.parse(Path(__file__).parents[1].joinpath('meltygui/rust.pyi').read_text())
    for name in ('draw_trace', 'draw_curves', 'draw_readout', 'draw_trace_span'):
        (view,) = [node for node in stub.body if isinstance(node, ast.FunctionDef) and node.name == name]
        want = {'series', 'span'} if name in ('draw_trace', 'draw_curves') else {'series'}
        assert want <= {a.arg for a in view.args.args}, name
