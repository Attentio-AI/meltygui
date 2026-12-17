"""An exposure row for a photo editor: a Neutral button, then a drag field in stops.

Publish with `.venv/bin/python stubs.py`, then use it as meltygui.rust.draw_exposure.
Caller, one row per photo, keyed by the photo's id:
    changed, photo.exposure = draw_exposure(photo.exposure, key=photo.id)
The caller owns the value, so an exposure changed elsewhere shows on the next run.
Negative values pass through draw_float unchanged.
"""
from meltygui import gui, imgui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_float

NEUTRAL = 0.0  # stops the Neutral button restores; change it for another reference exposure
GAP = 4.0  # pixels between the button and the field; raise it to loosen the row


@gui(height=None)
def draw_exposure(input_value: float):
    """A photo's exposure in stops: a Neutral button and a drag field that fills the rest of the row."""
    pressed, _ = draw_button('Neutral', name='neutral', width=None)
    imgui.same_line(spacing=GAP)
    _, value = draw_float(input_value, name='exposure')
    if pressed:
        value = NEUTRAL
    changed = value != input_value
    return changed, value
