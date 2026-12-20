"""`draw_trace` (view/common/trace_view.py): scrubbing returns an int step inside the span, the keys
move it, and a caller that rebuilds its dict and span tuple every frame redraws only the cursor."""
import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.view.common import curves_view, trace_view
from meltygui.view.common.curves_view import INSET
from meltygui.view.common.trace_view import SIDE, draw_trace

LEFT, TOP, WIDE, TALL = 10., 10., 600., 300.
RUNS = {'a': tuple(float(i) for i in range(101)), 'b': tuple(100. - i for i in range(101))}
PLOT = WIDE - SIDE                       # the curves column


def app(input_value=0, picked=('a', 'b'), lo=0, hi=100):
    chosen = {name: RUNS[name] for name in picked}                # a fresh dict and tuple each frame
    return draw_trace(input_value, series=chosen, span=(lo, hi), name='trace',
                      left=LEFT, top=TOP, width=WIDE, height=TALL)


@pytest.fixture
def host():
    made = Host(app, input_value=0)
    made.frame()
    yield made
    made.close()


def at(step, lo=0, hi=100):
    """The window x of `step` in the curves column."""
    return LEFT + INSET + (step - lo) / (hi - lo) * (PLOT - 2. * INSET)


def test_a_press_picks_the_nearest_step(host):
    host.frame((at(40), TOP + 100.), True)
    host.frame((at(40), TOP + 100.), False)
    assert host.arguments['input_value'] == 40
    assert type(host.arguments['input_value']) is int


def test_a_drag_scrubs_and_stays_in_the_span(host):
    host.frame((at(10), TOP + 100.), True)
    host.frame((at(60), TOP + 100.))
    assert host.arguments['input_value'] == 60
    host.frame((LEFT + PLOT + 200., TOP + 100.))                    # past the end, into the values
    assert host.arguments['input_value'] == 100
    host.frame((LEFT - 50., TOP + 100.))                            # reversed past the start
    assert host.arguments['input_value'] == 0
    host.frame((at(30), TOP + 100.))
    host.frame((at(30), TOP + 100.), False)
    assert host.arguments['input_value'] == 30


def test_keys_step_jump_and_go_to_the_ends(host):
    host.click(at(50), TOP + 100.)
    host.frame(keys=[(glfw.KEY_RIGHT, 0)])
    assert host.arguments['input_value'] == 51
    host.frame(keys=[(glfw.KEY_LEFT, glfw.MOD_SHIFT)])
    assert host.arguments['input_value'] == 41
    host.frame(keys=[(glfw.KEY_END, 0)])
    assert host.arguments['input_value'] == 100
    host.frame(keys=[(glfw.KEY_RIGHT, 0)])
    assert host.arguments['input_value'] == 100
    host.frame(keys=[(glfw.KEY_HOME, 0)])
    assert host.arguments['input_value'] == 0


def test_a_narrow_span_maps_the_whole_width(host):
    host.frame(lo=20, hi=30)
    host.click(at(25, 20, 30), TOP + 100.)
    assert host.arguments['input_value'] == 25


def test_scrubbing_and_fresh_arguments_leave_the_curves_alone(host, monkeypatch):
    runs = []
    body = curves_view.extent
    monkeypatch.setattr(trace_view, 'extent', lambda *a: runs.append(a) or body(*a))
    curves = []
    line = curves_view._line
    monkeypatch.setattr(curves_view, '_line', lambda *a: curves.append(a) or line(*a))
    for _ in range(3):
        host.frame()
    host.frame((at(20), TOP + 100.), True)
    host.frame((at(70), TOP + 100.))
    host.frame((at(70), TOP + 100.), False)
    assert host.arguments['input_value'] == 70
    assert runs == [] and curves == []
    host.frame(picked=('a',))
    assert len(runs) == 1 and len(curves) == 1                     # one series left, drawn once


@pytest.mark.parametrize('arguments', [dict(picked=()), dict(lo=80, hi=20), dict(lo=-5, hi=500), dict(lo=7, hi=7)])
def test_empty_reversed_and_out_of_range_spans_draw(host, arguments):
    host.frame(**arguments)
    host.click(at(50), TOP + 100.)
    step = host.arguments['input_value']
    assert type(step) is int
    if arguments.get('picked') == ():
        assert step == 0
    else:
        lo, hi = curves_view.bounds(RUNS, (arguments['lo'], arguments['hi']))
        assert lo <= step <= hi


def shown_against(monkeypatch):
    """The `against` step each readout row was drawn with."""
    from meltygui.view.common import readout_view
    seen = []
    change = readout_view.change
    monkeypatch.setattr(readout_view, 'change', lambda values, step, against: seen.append((step, against))
                        or change(values, step, against))
    return seen


def test_shift_press_places_a_reference_the_values_follow(host, monkeypatch):
    seen = shown_against(monkeypatch)
    host.click(at(60), TOP + 100.)
    host.io.key_shift = True
    host.frame((at(20), TOP + 100.), True)
    host.frame((at(25), TOP + 100.))
    host.frame((at(25), TOP + 100.), False)
    host.io.key_shift = False
    host.frame()
    assert host.arguments['input_value'] == 60                     # the step stays
    assert seen[-1] == (60, 25)
    from meltygui.view.common.readout_view import change
    assert change(RUNS['a'], 60, 25) == '+35'
    host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
    host.frame()
    seen.clear()
    host.frame(input_value=61)
    assert seen == []                                              # no reference: no change column


def test_shift_click_on_the_reference_removes_it(host, monkeypatch):
    seen = shown_against(monkeypatch)
    host.io.key_shift = True
    host.click(at(30), TOP + 100.)
    host.frame()
    assert seen and seen[-1][1] == 30
    host.click(at(30), TOP + 100.)
    host.io.key_shift = False
    seen.clear()
    host.frame(input_value=5)
    assert seen == []


def test_a_press_by_the_divider_leaves_the_step(host):
    host.frame((LEFT + PLOT - 2., TOP + 100.), True)
    host.frame((LEFT + PLOT - 60., TOP + 100.))
    host.frame((LEFT + PLOT - 60., TOP + 100.), False)
    assert host.arguments['input_value'] == 0


def test_a_supplied_reference_is_shown_and_kept(monkeypatch):
    seen = shown_against(monkeypatch)
    made = Host(lambda input_value=0: draw_trace(input_value, series=RUNS, span=None, pin=10, name='trace',
                                                  left=LEFT, top=TOP, width=WIDE, height=TALL), input_value=40)
    try:
        made.io.key_shift = True
        made.click(at(70), TOP + 100.)
        made.io.key_shift = False
        made.frame()
        assert seen[-1] == (40, 10)
    finally:
        made.close()
