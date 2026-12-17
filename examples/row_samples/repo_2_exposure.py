"""Exposure in stops: a Neutral button and a field to drag, on one row.

    changed, photo['exposure'] = draw_exposure(photo['exposure'], key=name)

Neutral sets NEUTRAL. The field is `draw_float` (value_view.py): drag sideways, click to type, below
zero as freely as above. The value is the caller's, so a change made elsewhere shows on the next
frame; key each photo's row so their drags and typing stay apart. A whole number or None comes back
as a float. In a narrow row Neutral narrows first, so the field keeps FIELD.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_float

NEUTRAL = 0.0                   # what the button sets
LABEL = 'Neutral'               # the button's caption: it is as wide as this
FIELD = 64.0                    # room kept right of Neutral for the field: in a narrower row Neutral gives way


@gui(listen=(), height=None)
def draw_exposure(input_value: float, width=0.0):
    """Exposure in stops: a Neutral button, then a field to drag that fills the rest. Returns
    (True, stops) when either changed it. Width fills by default, height wraps."""
    neutral, _ = draw_button(LABEL, name='neutral', width=None, max_width=max(width - FIELD, 0.0))
    imgui.same_line()
    # A whole number becomes a float, so a drag from `0` moves in hundredths, not whole stops. None (never
    # set) is neutral, returned as an edit so the caller keeps a number.
    _, stops = draw_float(float(input_value or NEUTRAL), name='stops')
    if neutral:
        stops = NEUTRAL
    return stops != input_value, stops
