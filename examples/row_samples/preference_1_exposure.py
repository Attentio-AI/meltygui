"""Exposure row for a photo editor: a Neutral button, then a drag field.

Lives in meltygui/view/common/exposure_view.py. Publish it with
`.venv/bin/python stubs.py`, then call it as `meltygui.rust.draw_exposure`.
Give each photo's row its own key and keep the returned value:
`changed, photo.exposure = draw_exposure(photo.exposure, key=photo.id)`.
"""
from meltygui import gui, imgui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_float

NEUTRAL = 0.0    # exposure in stops that the button restores
SPACING = 5.0    # gap in pixels between the button and the field


@gui(height=None)
def draw_exposure(input_value: float):
    """Edit exposure in stops. Negative values darken the photo."""
    reset, _ = draw_button('Neutral', name='neutral', width=None)
    imgui.same_line(spacing=SPACING)
    _, value = draw_float(input_value, name='stops', width=1e8)
    if reset:
        value = NEUTRAL
    changed = value != input_value
    return changed, value
