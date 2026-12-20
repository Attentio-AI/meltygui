"""A stepper: -1 and +1 beside a whole number you can drag or type.

    .venv/bin/python examples/stepper.py

    _, Tally.count = draw_stepper(Tally.count)

Drag the number sideways, click it to type (negatives too), or press -1 / +1. The two rows
show the same count, so an edit in one row is a correction the other receives. Reset is a third
view correcting both. The count is kept in Tally.pkl beside this file.
"""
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


@save
class Tally:
    count = 0


if __name__ == '__main__':             # importing draw_stepper opens no window
    @os_window(name='Stepper', app_id='meltygui-stepper', width=300, height=140)
    def app():
        # Reset writes before the steppers read: a press alone runs this body once, not again.
        reset, _ = draw_button('Reset', name='reset', width=None)
        if reset:
            Tally.count = 0
        _, Tally.count = draw_stepper(Tally.count, name='main')
        _, Tally.count = draw_stepper(Tally.count, name='mirror')
