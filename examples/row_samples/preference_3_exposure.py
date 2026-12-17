"""Exposure row for a photo editor: a Neutral button, then a drag field filling the rest.

Public view `meltygui/view/common/exposure_view.py`; run `.venv/bin/python stubs.py` to publish it.
Per photo: `changed, photo.exposure = draw_exposure(photo.exposure, key=photo_id)`.
The caller owns the value, so exposure changed elsewhere in the app shows on the next run.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_float

NEUTRAL = 0.0   # exposure the Neutral button sets, in stops; negative values stay allowed
GAP = 5.0       # pixels between the button and the field; raise to loosen the row


@gui(height=None, listen=())
def draw_exposure(input_value: float):
    reset, _ = draw_button('Neutral', name='neutral', width=None)
    imgui.same_line(spacing=GAP)
    dragged, value = draw_float(input_value, name='value', width=1e8)
    if reset:
        value = NEUTRAL
    changed = value != input_value
    return changed, value
