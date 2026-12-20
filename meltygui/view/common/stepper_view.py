from meltygui import gui, imgui, os_window, save

from meltygui.rust import draw_button, draw_int

@gui(height=None)
def draw_stepper(input_value: int = 0):
    """Return (changed, value). The buttons wrap their captions and the number fills the rest."""
    down, _ = draw_button('-1', name='down', width=None)
    imgui.same_line()
    up, _ = draw_button('+1', name='up', width=None)
    imgui.same_line()
    edited, value = draw_int(input_value, name='value')
    # A press can finish typing in the same frame: step from what was just typed.
    if not edited:
        value = input_value
    value += up - down
    return value != input_value, value
