"""`draw_trace_span` (view/common/trace_span_view.py): pan, edge drags, wheel zoom and reset over a 101 step series.

The strip sits at (10, 10), 210 wide: with INSET 5 every two pixels are one step.
"""
import pytest
from editor_host import Host

from meltygui.view.common.curves_view import INSET
from meltygui.view.common.trace_span_view import STRIP, draw_trace_span

LEFT, TOP, W = 10., 10., 200. + 2 * INSET
RAMP = {'a': tuple(float(i) for i in range(101))}
MID = TOP + STRIP / 2


def x(step):
    return LEFT + INSET + 2. * step


@pytest.fixture
def show():
    hosts = []

    def make(span=(20, 40), series=RAMP):
        hosts.append(Host(draw_trace_span, input_value=span, series=series, left=LEFT, top=TOP, width=W))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def drag(host, a, b):
    host.frame((a, MID), True)
    result = host.frame((b, MID), True)
    host.frame((b, MID), False)
    return result


def test_omitted_span_is_every_step_unchanged(show):
    assert show(span=None).result == (False, (0, 100))


def test_drag_inside_pans_and_keeps_the_width(show):
    host = show()
    assert drag(host, x(30), x(40)) == (True, (30, 50))
    assert drag(host, x(40), x(400)) == (True, (80, 100))          # stops at the end, width kept


def test_edges_move_one_end(show):
    host = show()
    assert drag(host, x(20), x(5)) == (True, (5, 40))
    assert drag(host, x(40), x(60)) == (True, (5, 60))
    assert drag(host, x(5), x(90)) == (True, (59, 60))             # an end never passes the other


def test_press_outside_moves_the_window_there(show):
    host = show()
    assert host.frame((x(80), MID), True) == (True, (70, 90))


def test_wheel_zooms_around_the_pointer_and_double_click_resets(show):
    host = show(span=(0, 100))
    host.frame((x(50), MID))
    changed, (lo, hi) = host.frame((x(50), MID), wheel=1.)
    assert changed and hi - lo == 80 and lo == 10
    host.click(x(50), MID, count=2)
    assert host.arguments['input_value'] == (0, 100)


@pytest.mark.xfail(strict=True, reason='gui_imgui_input.deliver adds wheel_y but leaves event.x stale')
def test_a_wheel_event_says_where_the_pointer_is():
    from meltygui import gui

    @gui
    def wheel(width=0., height=0., event=None):
        if event.mouse_wheel():
            return True, event.x

    host = Host(wheel, left=0., top=0., width=200., height=50.)
    try:
        host.frame((150., 25.))
        assert host.frame((150., 25.), wheel=1.) == (True, 150.)
    finally:
        host.close()


@pytest.mark.parametrize('series', [None, {}, {'one': (1.,)}])
def test_empty_and_single_step_series(show, series):
    host = show(span=None, series=series)
    assert host.result == (False, (0, 0))
    drag(host, x(10), x(50))
