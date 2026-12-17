"""Exposure for one photo: a Neutral button and a drag field on one row.

Use it as meltygui.rust.draw_exposure after running .venv/bin/python stubs.py.
Give each photo its own row with a stable key:
    changed, photo.exposure = draw_exposure(photo.exposure, key=photo.id)
The caller owns the value, so an exposure the app changes elsewhere shows on
the next run. The exposure is in stops and is not clamped, so negative values
are kept.
"""
from meltygui import gui, imgui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_float

NEUTRAL = 0.0                       # what Neutral sets; change it for a different reset
NEUTRAL_LABEL = 'Neutral'           # the button's caption; it wraps to the caption's width
BUTTON_SPACING = 5.0                # gap between the button and the field, in pixels


@gui(height=None, listen=())
def draw_exposure(input_value: float):
    """A wrapped Neutral button, then a drag field that fills the rest of the row."""
    neutral, _ = draw_button(NEUTRAL_LABEL, name='neutral', width=None)
    imgui.same_line(spacing=BUTTON_SPACING)
    edited, dragged = draw_float(input_value, name='exposure')
    exposure = input_value
    if neutral:
        exposure = NEUTRAL          # a press replaces the value, so it wins over a field commit
    elif edited:
        exposure = dragged
    changed = exposure != input_value
    return changed, float(exposure)
