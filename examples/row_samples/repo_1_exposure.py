"""Exposure in stops: a Neutral button and a field to drag sideways, on one compact row.

    changed, photo.exposure = draw_exposure(photo.exposure, key=photo.id)

- Neutral sets the exposure to 0.0. A press on it while a number is being typed ends the typing,
  and Neutral wins.
- The field is `draw_float` (value_view.py): drag sideways to change the exposure, click to type
  it. Any float goes, below zero too.
- The row shows what its caller passes, so a change the app makes elsewhere shows at once. Give
  each photo's row its own `key=`.
- The row fills its width and is as high as its text. `width=None` makes it as wide as the button
  and a field of `FIELD`.

Levers: the constants below. Colours and sizes of the button and the field are value_view.py's.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.gui_size import FILL
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_float

LABEL = 'Neutral'               # the button's text
NEUTRAL = 0.0                   # the exposure the button sets
FIELD = 80.0                    # width of the field in a row that wraps its width


@gui(listen=(), height=None)
def draw_exposure(input_value: float, width=0.0, height=0.0, canvas=None):
    """Returns (True, exposure) in the run Neutral or the field changed it."""
    tall = None if canvas.height is None else height
    field = FIELD if canvas.width is None else FILL
    neutral, _ = draw_button(LABEL, name='neutral', width=None, height=tall)
    imgui.same_line()
    edited, typed = draw_float(input_value, name='value', width=field, height=tall)
    # Only an edit is taken from the field: what it returns without one can be older than
    # what the caller passes now (a value the app changed while the field still had the keyboard).
    value = input_value
    if neutral:
        value = NEUTRAL
    elif edited:
        value = typed
    return value != input_value, value
