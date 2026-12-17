"""A stepper: an integer with -1 and +1 buttons on one row.

    changed, Counter.count = draw_stepper(Counter.count, name='count')

Drag the number sideways or click it to type one (`draw_int`, value_view.py); the buttons step it
by `STEP`. Any integer is fine, negatives too. The caller owns the value: whatever it passes is
what the row shows, so another view can correct it between frames.

A press on a button can finish typing in the field: the step then applies to the number just typed.
The levers are `STEP` and `GAP` below; the sizes and colours are value_view.py's.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_int

STEP = 1                        # what one press of a button adds or takes away
GAP = 4.0                       # pixels between the controls of the row


@gui(listen=(), height=None)
def draw_stepper(input_value: int = 0, width=0.0, height=0.0):
    """Return (changed, value): the number after this run's drag, typing or press."""
    down, _ = draw_button(f'-{STEP}', name='down', width=None)
    imgui.same_line(spacing=GAP)
    up, _ = draw_button(f'+{STEP}', name='up', width=None)
    imgui.same_line(spacing=GAP)
    edited, value = draw_int(input_value, name='value')
    if down:
        value -= STEP
    if up:
        value += STEP
    return value != input_value, value
