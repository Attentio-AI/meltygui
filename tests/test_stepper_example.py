"""`draw_stepper` (examples/stepper.py): -1 and +1, a drag, typing, and a caller's correction.

The row is at (10, 10): -1, +1, then the number filling the rest.
"""
import importlib.util
from pathlib import Path

import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host

spec = importlib.util.spec_from_file_location('stepper', Path(__file__).parents[1] / 'examples/stepper.py')
stepper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stepper)

Y = 16.0
DOWN, UP, FIELD = 20.0, 56.0, 200.0         # x inside -1 (10..36), +1 (44..70) and the number


def app(input_value=0):
    return stepper.draw_stepper(input_value, left=10.0, top=10.0, width=300.0)


@pytest.fixture
def host():
    made = Host(app, input_value=0)
    yield made
    made.close()


def press(host, x):
    result = host.frame((x, Y), True)
    host.frame((x, Y), False)
    return result


def test_buttons_step_below_zero(host):
    assert press(host, DOWN) == (True, -1)
    assert press(host, DOWN) == (True, -2)
    assert press(host, UP) == (True, -1)


def test_drag_changes_the_number(host):
    host.frame((FIELD, Y), True)
    for x in range(4, 41, 4):
        host.frame((FIELD - x, Y), True)
    host.frame((FIELD - 40, Y), False)
    assert host.arguments['input_value'] == -10


def test_typing_then_plus_steps_from_the_typed_value(host):
    host.click(FIELD, Y)
    host.frame(keys=[(glfw.KEY_A, glfw.MOD_CONTROL)])
    host.frame(text='-41')
    assert press(host, UP) == (True, -40)


def test_typed_value_and_enter(host):
    host.click(FIELD, Y)
    host.frame(keys=[(glfw.KEY_A, glfw.MOD_CONTROL)])
    host.frame(text='-7')
    assert host.frame(keys=[(glfw.KEY_ENTER, 0)]) == (True, -7)


def test_a_correction_from_the_caller_shows_and_steps(host):
    press(host, UP)
    host.frame(input_value=9)                  # another view wrote the value
    assert press(host, UP) == (True, 10)
    host.adopt = False                         # a clamp keeps passing 9
    assert host.frame(input_value=9) == (False, 9)
    assert press(host, UP) == (True, 10)
    assert host.frame() == (False, 9)
    assert press(host, DOWN) == (True, 8)


def test_omitted_value_starts_at_zero():
    made = Host(lambda: stepper.draw_stepper(left=10.0, top=10.0, width=300.0))
    try:
        assert press(made, DOWN) == (True, -1)
        assert press(made, DOWN) == (True, -2)
    finally:
        made.close()
