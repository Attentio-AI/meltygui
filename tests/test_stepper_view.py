"""`draw_stepper` (view/common/stepper_view.py): its buttons, the drag and typing of its number, and a
correction passed in by the caller. The app is one stepper at (10, 10), driven through the GL test host.
"""
import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.stepper_view import draw_stepper
from meltygui.view.common.value_view import NOTCH, draw_int

LEFT, TOP = 10.0, 10.0


def app(input_value=0):
    return draw_stepper(input_value, name='stepper', left=LEFT, top=TOP, width=240.0)


@pytest.fixture
def host():
    host = Host(app, input_value=0)
    host.frame()
    yield host
    host.close()


def centers(host, view):
    """The centres, in the window, of the views drawn by `view` in the stepper, left to right."""
    body = view.__gui_definition__[0]
    found = []
    for node, record in host.cache.records.items():
        if record[2] is body:
            x, y, w, h = host.cache.graph.rect(node)
            found.append((LEFT + x + w * 0.5, TOP + y + h * 0.5))
    return sorted(found)


def press(host, x, y):
    host.frame((x, y), True)
    host.frame((x, y), False)
    return host.arguments['input_value']


def test_the_buttons_step_below_zero(host):
    (down, up) = centers(host, draw_button)
    assert press(host, *down) == -1
    assert press(host, *down) == -2
    assert press(host, *up) == -1


def test_a_drag_steps_by_notches(host):
    ((x, y),) = centers(host, draw_int)
    host.frame((x, y), True)
    host.frame((x - 3 * NOTCH - 1.0, y), True)
    host.frame((x - 3 * NOTCH - 1.0, y), False)
    assert host.arguments['input_value'] == -3


def test_a_typed_number_and_a_correction(host):
    ((x, y),) = centers(host, draw_int)
    press(host, x, y)                                   # a click opens the field
    host.frame(keys=[(glfw.KEY_BACKSPACE, 0)], text='-42')
    host.frame(keys=[(glfw.KEY_ENTER, 0)])
    assert host.arguments['input_value'] == -42
    host.frame(input_value=7)                           # another view corrects it
    (down, _) = centers(host, draw_button)
    assert press(host, *down) == 6
