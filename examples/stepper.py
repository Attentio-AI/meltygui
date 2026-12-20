"""A stepper: drag the number sideways, click it to type, press -1 or +1.

    .venv/bin/python examples/stepper.py

The second row corrects the same value from outside the stepper: Reset and the
clamp write `Count.value`, and the stepper shows it on the next frame.
Another app reuses the view with `from stepper import draw_stepper`.
"""
from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_bool, draw_button, draw_int

LOW, HIGH = 0, 9                # the clamp's range


@gui(height=None)
def draw_stepper(input_value: int):
    """A whole number after -1 and +1: drag it, click to type it, any sign."""
    down, _ = draw_button("-1", width=None)
    imgui.same_line()
    up, _ = draw_button("+1", width=None)
    imgui.same_line()
    edited, value = draw_int(input_value)
    # A press can finish typing: step from what was just committed.
    if not edited:
        value = input_value
    value += up - down
    return value != input_value, value


if __name__ == "__main__":
    @save
    class Count:
        value = 0
        clamp = False

    @os_window
    def stepper():
        _, Count.value = draw_stepper(Count.value)
        reset, _ = draw_button("Reset", width=None)
        imgui.same_line()
        imgui.text(f"Clamp {LOW} to {HIGH}")
        imgui.same_line()
        _, Count.clamp = draw_bool(Count.clamp)
        if reset:
            Count.value = 0
        if Count.clamp:
            Count.value = min(max(Count.value, LOW), HIGH)
