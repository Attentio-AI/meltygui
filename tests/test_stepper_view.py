"""`draw_stepper` (view/common/stepper_view.py): its buttons, a drag on its number, typing below
zero, and a value corrected by its caller.

The app is one stepper at (10, 10), 200 wide, driven through the GL test host.
"""
import pytest

import meltygui_imgui as imgui
import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.view.common.stepper_view import DOWN, GAP, UP, draw_stepper
from meltygui.view.common.value_view import NOTCH, PAD

LEFT, TOP, WIDTH = 10.0, 10.0, 200.0
Y = TOP + 8.0


def app(input_value=None, **arguments):
    return draw_stepper(input_value, name='stepper', left=LEFT, top=TOP, width=WIDTH, **arguments)


@pytest.fixture
def show():
    hosts = []

    def make(value):
        hosts.append(Host(app, input_value=value))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def button():
    return max(imgui.calc_text_size(DOWN).x, imgui.calc_text_size(UP).x) + 2.0 * PAD


def press(host, x):
    """The result of the frame the left button goes down at `x`, then its release."""
    result = host.frame((x, Y), True)
    host.frame((x, Y), False)
    return result


def test_the_buttons_step_down_past_zero_and_back_up(show):
    host = show(0)
    minus = LEFT + button() * 0.5
    plus = LEFT + WIDTH - button() * 0.5
    assert press(host, minus) == (True, -1)
    assert press(host, minus) == (True, -2)
    assert press(host, plus) == (True, -1)


def test_a_sideways_drag_on_the_number_changes_it_both_ways(show):
    host = show(3)
    x = LEFT + button() + GAP + 20.0
    host.frame((x, Y), True)
    host.frame((x + 8.0 * NOTCH, Y), True)
    assert host.arguments['input_value'] == 11
    host.frame((x - 10.0 * NOTCH, Y), True)          # reversed mid gesture, past zero
    host.frame((x - 10.0 * NOTCH, Y), False)
    assert host.arguments['input_value'] == -7


def test_a_typed_negative_number_is_taken_on_enter(show):
    host = show(5)
    x = LEFT + button() + GAP + 20.0
    host.click(x, Y)
    host.frame(text='-42')
    host.frame(keys=[(glfw.KEY_ENTER, 0)])
    assert host.arguments['input_value'] == -42


def test_a_value_corrected_by_another_view_is_shown_and_stepped_from(show):
    host = show(1)
    host.frame(input_value=100)
    assert press(host, LEFT + WIDTH - button() * 0.5) == (True, 101)
