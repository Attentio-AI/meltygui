"""A stepper: a whole number between a -1 and a +1 button, on one row.

    changed, Counter.count = draw_stepper(Counter.count, name='count')

The number is `draw_int` (value_view.py): drag it sideways, click to type it, below zero too. A
press on a button that finishes typing steps from the number just typed. The caller owns the
value, so a correction made by another view shows on the next run.

The levers: `DOWN` / `UP` are the buttons' labels, `STEP` what each adds, `GAP` the room between
the parts. Colours and sizes are those of value_view.py and button_view.py.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import PAD, high
from meltygui.view.common.value_view import draw_int

DOWN = '-1'
UP = '+1'
STEP = 1
GAP = 4.0


@gui(height=None)
def draw_stepper(input_value: int, editable=True, width=0.0, height=0.0, canvas=None):
    """Returns (True, number) in the run it changed. Width fills by default, height wraps; a
    wrapping width is the two buttons and a number as wide as one of them."""
    height = high(height, canvas)
    button = max(imgui.core._box_text(DOWN).x, imgui.core._box_text(UP).x) + 2.0 * PAD
    if canvas.width is None:
        width = min(width, 3.0 * button + 2.0 * GAP)
    left = 0.0
    field = width
    down = up = False
    if editable:
        down, _ = draw_button(DOWN, name='down', left=0.0, top=0.0, width=button, height=height)
        left = button + GAP
        field = max(width - 2.0 * left, 1.0)
    _, value = draw_int(input_value, name='value', editable=editable, left=left, top=0.0, width=field, height=height)
    if editable:
        up, _ = draw_button(UP, name='up', left=width - button, top=0.0, width=button, height=height)
    # A step adjusts the number the field just committed (docs/GUI_VIEW_GUIDE.md, "Controls on one line").
    if down:
        value -= STEP
    if up:
        value += STEP
    return value != input_value, value
