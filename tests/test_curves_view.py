"""`draw_curves` (view/common/curves_view.py): step picking, keys, spans, sizes and the line cache.

The view sits at (10, 10) in the GL test host.
"""
import math

import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.view.common.curves_view import INSET, WRAP_HEIGHT, WRAP_WIDTH, Plot, draw_curves

LEFT, TOP, W, H = 10.0, 10.0, 200.0, 80.0
RAMP = {'a': tuple(float(i) for i in range(101)), 'b': tuple(math.sin(i / 9) for i in range(101))}


@pytest.fixture
def show():
    hosts = []

    def make(**arguments):
        arguments.setdefault('series', RAMP)
        arguments.setdefault('input_value', 50)
        hosts.append(Host(draw_curves, left=LEFT, top=TOP, **arguments))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def size(host):
    body = draw_curves.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return tuple(host.cache.graph.rect(node)[2:])


def at(host, x, down=True):
    return host.frame((LEFT + x, TOP + H / 2), down)


def test_sizes_wrap_and_fixed(show):
    assert size(show(width=W, height=H)) == (W, H)
    assert size(show(width=None, height=None)) == (WRAP_WIDTH, WRAP_HEIGHT)


@pytest.mark.parametrize('x, step', [(INSET, 0), (W / 2, 50), (W - INSET, 100)])
def test_press_maps_x_to_step(show, x, step):
    host = show(width=W, height=H, input_value=7)
    assert at(host, x) == (True, step)


def test_drag_outside_the_box_clamps(show):
    host = show(width=W, height=H)
    assert at(host, W / 2) == (False, 50)
    assert at(host, W + 300) == (True, 100)
    assert at(host, -300) == (True, 0)
    at(host, -300, False)


def test_span_maps_to_its_interval(show):
    host = show(width=W, height=H, span=(20, 30))
    assert at(host, INSET)[1] == 20
    assert at(host, W - INSET)[1] == 30
    assert at(host, W / 2)[1] == 25


def test_reversed_and_oversized_span(show):
    host = show(width=W, height=H, span=(500, -4))
    assert at(host, INSET)[1] == 0
    assert at(host, W - INSET)[1] == 100


def test_single_step_span(show):
    host = show(width=W, height=H, span=(30, 30), input_value=30)
    assert at(host, 5) == (False, 30)
    assert at(host, W - 5) == (False, 30)


def test_arrow_keys_after_a_press(show):
    host = show(width=W, height=H)
    at(host, W / 2)
    at(host, W / 2, False)
    assert host.frame(keys=[(glfw.KEY_RIGHT, 0)]) == (True, 51)
    assert host.frame(keys=[(glfw.KEY_LEFT, 0)]) == (True, 50)
    assert host.frame(keys=[(glfw.KEY_RIGHT, glfw.MOD_SHIFT)]) == (True, 60)
    assert host.frame(keys=[(glfw.KEY_RIGHT, glfw.MOD_SHIFT)] * 9)[1] == 100


def test_arrows_stay_in_the_span(show):
    host = show(width=W, height=H, span=(40, 45), input_value=44)
    at(host, W / 2)
    at(host, W / 2, False)
    assert host.frame(keys=[(glfw.KEY_RIGHT, glfw.MOD_SHIFT)])[1] == 45
    assert host.frame(keys=[(glfw.KEY_LEFT, glfw.MOD_SHIFT)])[1] == 40


def test_step_outside_the_span_is_returned_unchanged(show):
    host = show(width=W, height=H, span=(10, 20), input_value=70)
    assert host.frame() == (False, 70)


@pytest.mark.parametrize('series', [None, {}, {'a': ()}])
def test_empty_series(show, series):
    host = show(width=W, height=H, series=series, input_value=3)
    assert host.frame() == (False, 3)
    assert at(host, W / 2)[0] in (True, False)
    at(host, W / 2, False)


def test_nan_and_inf_data(show):
    bad = {'a': (1.0, math.nan, 3.0, math.inf, -math.inf, 6.0, 2.0), 'b': (math.nan,) * 7}
    host = show(width=W, height=H, series=bad, input_value=1)
    assert host.frame() == (False, 1)
    assert at(host, W - INSET) == (True, 6)


def test_span_none_covers_the_longest_series(show):
    host = show(width=W, height=H, series={'a': (1.0, 2.0), 'b': (1.0,) * 11})
    assert at(host, W - INSET)[1] == 10


def spy(monkeypatch):
    """The Plot objects that laid out a series, one entry per layout."""
    made = []
    build = Plot.lines

    def lines(self, *arguments):
        made.append(self)
        return build(self, *arguments)
    monkeypatch.setattr(Plot, 'lines', lines)
    return made


def test_scrub_keeps_the_cached_lines(show, monkeypatch):
    made = spy(monkeypatch)
    host = show(width=W, height=H)
    assert len(made) == 2 and len({id(m) for m in made}) == 1
    for x in (20, 60, 150, 190):
        at(host, x)
    at(host, 190, False)
    host.frame(keys=[(glfw.KEY_LEFT, 0)])
    assert len(made) == 2
    host.frame(series=dict(RAMP))                 # an equal dict of the same tuples keeps them
    assert len(made) == 2
    host.frame(span=(10, 90))                     # a new span lays out again
    assert len(made) == 4
    host.frame(series={'a': tuple(list(RAMP['a'])), 'b': RAMP['b']})   # a new tuple for 'a'; y range unchanged
    assert len(made) == 5


def test_dense_series_are_reduced_to_columns(show, monkeypatch):
    lines = []
    build = Plot.lines
    monkeypatch.setattr(Plot, 'lines', lambda self, *a: lines.append(build(self, *a)) or lines[-1])
    big = {'a': tuple(math.sin(i / 50) + (5.0 if i == 60000 else 0.0) for i in range(100000))}
    host = show(width=W, height=H, series=big, input_value=0)
    (line,) = lines[0]
    assert len(line) <= 2 * (W - 2 * INSET + 1)
    assert min(y for _, y in line) == pytest.approx(INSET + (H - 2 * INSET) * .06 / 1.12, abs=.5)  # the spike
    assert at(host, W / 2)[1] in (49999, 50000)
