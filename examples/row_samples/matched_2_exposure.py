"""Exposure row for a photo editor: a Neutral button, then a drag field that fills the rest.

The file is meltygui/view/common/exposure_view.py. Run `.venv/bin/python stubs.py` to publish it as
meltygui.rust.draw_exposure. Give each photo's row its own key, and keep the value in the app:

    changed, photo.exposure = draw_exposure(photo.exposure, key=photo.id)

The caller owns the exposure. A change made elsewhere in the app shows on the next run, because
the row keeps no copy of it. Exposure is unbounded, so negative stops pass through unchanged.
"""
from meltygui import gui, imgui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_float

NEUTRAL = 0.0                                   # exposure the Neutral button sets; change it for another reset point
SPACING = 4.0                                   # pixels between the button and the field; raise it for a looser row


@gui(height=None, listen=())
def draw_exposure(input_value: float):
    neutral, _ = draw_button('Neutral', name='neutral', width=None)
    imgui.same_line(spacing=SPACING)
    edited, exposure = draw_float(input_value, name='exposure')
    # A press on Neutral can also finish typing in the field. Neutral replaces the value, so it wins.
    if neutral:
        exposure = NEUTRAL
    elif not edited:
        exposure = input_value
    changed = exposure != input_value
    return changed, exposure
