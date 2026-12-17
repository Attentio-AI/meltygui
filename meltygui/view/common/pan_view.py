"""`draw_pan`: a mixer channel's pan, a drag field with a Center button to its right.

    changed, channel['pan'] = draw_pan(channel['pan'], key=name)

The field is `draw_float`: drag sideways to move the pan (left goes negative), click to type one.
Nothing clamps it. Center sets it to 0.0. The view keeps no copy of the pan: it shows what its caller
passes on each run, so automation that writes a channel's pan elsewhere shows in its row as soon as
the caller passes the new value, and the next drag starts from there.

Each channel's row is its own view: call it with `key=` the channel. Levers: the constants below.
The row fills across and is as high as a value view unless the call gives a size; `width=None` is
FIELD wide and the button.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import PAD, draw_float

CENTER = 'Center'               # the button's label
GAP = 4.0                       # space between the field and the button
FIELD = 96.0                    # the field's width when the row wraps (`width=None`)


@gui(listen=(), height=None)
def draw_pan(input_value: float, width=0.0, height=0.0, canvas=None):
    """Returns (True, pan) in the run the field or Center changed it."""
    # The button wraps its label; it is measured here, one view in, so the field can fill up to it.
    button = imgui.core._box_text(CENTER, 2).x + 2.0 * PAD
    field = FIELD
    if canvas.width is not None:
        field = max(width - GAP - button, 1.0)
    tall = None
    if canvas.height is not None:
        tall = height
    # An int pan (0) would drag in whole steps: the field is always given a float.
    _, pan = draw_float(float(input_value), name='pan', width=field, height=tall)
    imgui.same_line(spacing=GAP)
    centered, _ = draw_button(CENTER, name='center', width=None, height=tall)
    if centered:
        pan = 0.0
    return pan != input_value, pan
