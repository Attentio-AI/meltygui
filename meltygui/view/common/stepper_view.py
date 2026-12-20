from meltygui import gui, imgui, os_window, save

from meltygui.rust import draw_bool, draw_button, draw_int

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
