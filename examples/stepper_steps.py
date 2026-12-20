"""What next: step by 10 as well as 1. `draw_steps` puts a pair of buttons
per step before the number. The original `draw_stepper` sits above it on the same value.

    .venv/bin/python examples/stepper_steps.py
"""
from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_button, draw_int
from stepper import draw_stepper

STEPS = (100, 10, 1)            # the buttons, outermost first


@gui(height=None)
def draw_steps(input_value: int, steps=(10, 1)):
    """A whole number after a -step button per step, then a +step button per step."""
    moved = 0
    for step in steps:
        down, _ = draw_button(f"-{step}", width=None, key=-step)
        moved -= step * down
        imgui.same_line()
    for step in reversed(steps):
        up, _ = draw_button(f"+{step}", width=None, key=step)
        moved += step * up
        imgui.same_line()
    edited, value = draw_int(input_value)
    if not edited:
        value = input_value
    value += moved
    return value != input_value, value


if __name__ == "__main__":
    @save
    class Steps:
        value = 0

    @os_window
    def steps():
        _, Steps.value = draw_stepper(Steps.value)
        _, Steps.value = draw_steps(Steps.value, STEPS)
