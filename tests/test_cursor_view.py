"""`draw_cursor` (view/common/cursor_view.py): scrub by press and drag, step with the keys.

One cursor over a 100 wide, 40 high plot at (10, 10) with the span (0, 100): a step is a pixel.
"""
import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.view.common.cursor_view import draw_cursor
from strict_views import failures  # noqa: F401

pytestmark = pytest.mark.usefixtures('failures')

LEFT, TOP, WIDTH, HEIGHT = 10.0, 10.0, 100.0, 40.0
Y = TOP + 20.0


def app(input_value=0, **arguments):
    return draw_cursor(input_value, name='cursor', left=LEFT, top=TOP, width=WIDTH, height=HEIGHT, **arguments)


@pytest.fixture
def show():
    hosts = []

    def make(step=0, span=(0, 100)):
        hosts.append(Host(app, input_value=step, span=span))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def at(step):
    return (LEFT + step, Y)


def test_a_press_sets_the_step_as_an_int(show):
    host = show()
    assert host.frame(at(40.0), True) == (True, 40)
    assert type(host.result[1]) is int
    assert host.frame(at(40.0), False) == (False, 40)


def test_a_drag_follows_and_clamps_past_both_ends(show):
    host = show()
    host.frame(at(30.0), True)
    assert host.frame(at(55.0), True) == (True, 55)
    assert host.frame((LEFT + 250.0, Y), True) == (True, 100)
    assert host.frame((LEFT - 80.0, Y), True) == (True, 0)
    host.frame((LEFT - 80.0, Y), False)
    assert host.frame(at(70.0), False)[0] is False         # released: no more following


def test_keys_move_after_a_press(show):
    host = show()
    host.click(*at(50.0))
    assert host.result[1] == 50
    for key, mods, expected in [(glfw.KEY_RIGHT, 0, 51), (glfw.KEY_LEFT, 0, 50),
                                (glfw.KEY_RIGHT, glfw.MOD_SHIFT, 60), (glfw.KEY_LEFT, glfw.MOD_SHIFT, 50),
                                (glfw.KEY_HOME, 0, 0), (glfw.KEY_LEFT, 0, 0),
                                (glfw.KEY_END, 0, 100), (glfw.KEY_RIGHT, glfw.MOD_SHIFT, 100)]:
        host.frame(keys=[(key, mods)])
        assert host.arguments['input_value'] == expected
        assert type(host.arguments['input_value']) is int


def test_keys_do_nothing_before_a_press(show):
    host = show(7)
    assert host.frame(keys=[(glfw.KEY_RIGHT, 0)]) == (False, 7)


def test_a_step_outside_the_span_is_untouched_until_a_press(show):
    host = show(500)
    assert host.frame() == (False, 500)
    assert host.frame(at(20.0), False) == (False, 500)      # hover only
    assert host.frame(at(20.0), True) == (True, 20)


def test_a_single_step_span_gives_lo_for_every_press(show):
    host = show(0, span=(4, 4))
    assert host.frame(at(5.0), True) == (True, 4)
    host.frame(at(5.0), False)
    assert host.frame(at(90.0), True) == (False, 4)
    host.frame(keys=[(glfw.KEY_END, 0)])
    assert host.arguments['input_value'] == 4


def test_a_list_span_and_float_step_are_accepted(show):
    host = show(1.0, span=[0, 10])
    assert host.frame(at(50.0), True) == (True, 5)
