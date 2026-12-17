"""Exposure row for a photo editor: a Neutral button, then a drag field filling the rest.

Lives in meltygui/view/common/exposure_view.py; run stubs.py to publish it as
meltygui.rust.draw_exposure. One row per photo, keyed by the photo:
    changed, photo.exposure = draw_exposure(photo.exposure, key=photo.id)
The caller owns the value, so edits made elsewhere in the app show here.
"""
from meltygui import gui, imgui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_float

NEUTRAL = 0.0     # the exposure the button restores; change for another baseline
SPACING = 5.0     # pixels between the button and the field


@gui(height=None, listen=())
def draw_exposure(input_value: float):
    neutral, _ = draw_button('Neutral', name='neutral', width=None)
    imgui.same_line(spacing=SPACING)
    dragged, exposure = draw_float(input_value, name='exposure', width=1e8)
    if neutral:
        exposure = NEUTRAL
    changed = exposure != input_value
    return changed, exposure
