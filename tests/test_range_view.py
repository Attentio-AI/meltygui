"""Drive draw_range through the native input path: gestures, normalization, idle."""
import pytest
from editor_host import Host

from meltygui.view.common.range_view import draw_range, fit, zoom

W, N = 1000., 101           # a 1000 px box over steps 0..100: 10 px a step
LIMITS = (0, 100)
LEFT, TOP = 10., 10.


@pytest.fixture
def show():
    hosts = []

    def open_range(span=(20, 40), **arguments):
        arguments.setdefault('limits', LIMITS)
        host = Host(draw_range, left=LEFT, top=TOP, width=W, height=40., input_value=span, **arguments)
        hosts.append(host)
        host.frame()
        return host

    yield open_range
    for host in hosts:
        host.close()


def at(step):
    return (LEFT + step * W / 100, TOP + 20.)


def drag(host, a, b, release=True):
    """Press at step `a` (or a pixel x), move to `b` in two frames, release."""
    p = a if isinstance(a, tuple) else at(a)
    q = b if isinstance(b, tuple) else at(b)
    host.frame(p, True)
    host.frame(((p[0] + q[0]) / 2, p[1]), True)
    host.frame(q, True)
    if release:
        return host.frame(q, False)
    return host.result


def span(host):
    return host.arguments['input_value']


def test_move_keeps_length(show):
    host = show()
    drag(host, 30, 50)
    assert host.result == (False, (40, 60))
    assert span(host) == (40, 60)


def test_move_is_clamped(show):
    host = show()
    drag(host, 30, 100, release=False)
    assert span(host) == (80, 100)
    host.frame(at(30), True)
    assert span(host) == (20, 40)


def test_edge_drag_and_crossing(show):
    host = show()
    drag(host, (at(20)[0] + 3, at(0)[1]), 10)
    assert span(host) == (10, 40)
    host = show()
    drag(host, 40, 5)
    assert span(host) == (5, 20)


def test_sweep_a_new_span(show):
    host = show()
    drag(host, 60, 80)
    assert span(host) == (60, 80)
    drag(host, 90, 70)
    assert span(host) == (70, 90)


def test_a_drag_over_the_whole_sweeps(show):
    host = show(span=None)
    drag(host, 30, 60)
    assert span(host) == (30, 60)


def test_a_drag_right_after_a_click_still_sweeps(show):
    host = show(span=None)
    host.click(*at(30))                    # the drag's press is the second of a double click
    drag(host, 30, 60)
    assert span(host) == (30, 60)


def test_a_click_changes_nothing(show):
    host = show()
    host.click(*at(70))
    assert span(host) == (20, 40)


def test_double_click_is_the_whole(show):
    host = show()
    host.click(*at(30), count=2)
    assert span(host) == LIMITS            # on the release: a drag from that press would sweep instead
    assert host.frame() == (False, LIMITS)


def test_past_the_limit_and_back_restores(show):
    host = show()
    p = at(30)
    host.frame(p, True)
    host.frame((LEFT + W + 400, p[1]), True)
    assert span(host) == (80, 100)
    host.frame(at(40), True)
    assert span(host) == (30, 50)
    host.frame((LEFT - 400, p[1]), True)
    assert span(host) == (0, 20)
    host.frame(p, True)
    assert span(host) == (20, 40)
    assert host.frame(p, False) == (False, (20, 40))


def test_wheel_zooms_around_the_pointer(show):
    host = show(span=(0, 100))
    host.frame(at(50))
    host.frame(at(50), wheel=1.)
    lo, hi = span(host)
    assert (hi - lo) < 100 and lo < 50 < hi
    narrow = show(span=(50, 50))
    narrow.frame(at(50), wheel=1.)
    assert span(narrow) == (50, 50)
    narrow.frame(at(50), wheel=-1.)
    assert span(narrow)[1] > span(narrow)[0]


def test_wheel_follows_the_pointer_after_a_press_elsewhere(show):
    host = show(span=(20, 80))
    host.click(*at(25))                     # the last press was at 25
    host.frame(at(70))                      # the pointer moved on, no button held
    host.frame(at(70), wheel=1.)
    assert span(host) == zoom((20, 80), LIMITS, 1., 70)


def test_bad_input_is_normalized(show):
    assert fit(None, LIMITS) == LIMITS
    assert fit((40, 20), LIMITS) == (20, 40)
    assert fit((-5, 400), LIMITS) == LIMITS
    assert fit((1.4, 9.6), LIMITS) == (1, 10)
    assert fit('x', LIMITS) == LIMITS
    host = show(span=None)
    assert host.result == (False, LIMITS)
    host.frame(input_value=(90, 10))
    assert host.result == (False, (10, 90))


def test_one_step_history(show):
    host = show(span=None, limits=(0, 0))
    host.frame(at(0), True)
    host.frame(at(5), True)
    host.frame(at(5), False)
    assert host.result == (False, (0, 0))
    host.frame(wheel=1.)
    assert host.result[1] == (0, 0)


def test_no_idle_runs(show):
    host = show()
    drag(host, 30, 50)
    host.frame()
    executor = host.cache.executor
    before = executor.runs
    host.frame()
    assert executor.runs == before
