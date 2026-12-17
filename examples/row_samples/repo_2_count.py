"""A count: a whole number on one row, with a button that takes one off and one that adds one.

    changed, Score.red = draw_count(Score.red, key='red')

    draw_count(score, width=None)       # as wide as its buttons and the number

The row is `draw_button` for each step, then `draw_int` in the rest of the row: drag it sideways
or click to type. The buttons come first so they keep their place while the number grows. The
count has no bounds and goes below zero. The caller owns it: a correction made elsewhere shows
on the next run, and typing that a button press ends is taken before the step is added.

Levers: `STEPS` are the buttons and what each adds, `ROOM` the widest number a wrapping row makes
room for before it grows. Colours and sizes are those of the value views (value_view.py).
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.gui_size import FILL
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import PAD, draw_int

STEPS = (('-1', -1), ('+1', 1))     # (label, what a press adds), in the order they are drawn
ROOM = '-000'                       # a wrapping row's field is at least as wide as this text


@gui(listen=(), height=None)
def draw_count(input_value: int, width=0.0, height=0.0, canvas=None):
    """Return (True, count) after a step button, a drag or a typed number. Width fills by default:
    the field takes what the buttons leave. Use width=None to wrap the buttons and the number."""
    tall = None
    if canvas.height is not None:
        tall = height
    step = 0
    for label, by in STEPS:
        pressed, _ = draw_button(label, key=label, width=None, height=tall)
        if pressed:
            step += by
        imgui.same_line()
    field = FILL
    if canvas.width is None:
        field = max(imgui.core._box_text(str(input_value)).x, imgui.core._box_text(ROOM).x) + 2.0 * PAD
    # Only an edit is taken: a field that settles after a step can hand back its last typed number.
    edited, typed = draw_int(input_value, name='field', width=field, height=tall)
    value = input_value
    if edited:
        value = typed
    value += step
    return value != input_value, value
