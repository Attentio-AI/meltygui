"""Exposure row for a photo editor: a Neutral button, then a drag field that fills the rest of the row.

This module lives in the photo editor app. Move it to meltygui/view/common/exposure_view.py
when a second app needs it.

One row per photo. Key each row by the photo and keep the returned value:

    changed, photo.exposure = draw_exposure(photo.exposure, key=photo.id)

The caller owns the value, so changes made elsewhere in the app show up on the next run.
Exposure is in stops and can be negative.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_float

NEUTRAL = 0.0                      # exposure that the Neutral button restores, in stops
NEUTRAL_LABEL = 'Neutral'          # caption of the reset button; the button wraps it
SPACING = 6.0                      # pixels between the button and the field; raise for a looser row


@gui(height=None, listen=())
def draw_exposure(input_value: float):
    neutral, _ = draw_button(NEUTRAL_LABEL, name='neutral', width=None)
    imgui.same_line(spacing=SPACING)
    edited, dragged = draw_float(input_value, name='exposure')
    exposure = input_value
    if neutral:
        exposure = NEUTRAL
    elif edited:
        exposure = dragged
    changed = exposure != input_value
    return changed, exposure
