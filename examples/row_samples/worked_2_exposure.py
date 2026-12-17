"""Exposure row for a photo editor: a wrapped Neutral button, then a drag field that fills the rest.

Call it once per photo with a stable key:
    changed, photo.exposure = draw_exposure(photo.exposure, key=photo.id)
The caller owns the value, so changes made elsewhere in the app show here.
Publish with `.venv/bin/python stubs.py`.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_float

NEUTRAL = 0.0  # the exposure, in stops, that the button restores


@gui(height=None)
def draw_exposure(input_value: float):
    """Edit an exposure in stops. Negative values darken."""
    neutral, _ = draw_button('Neutral', name='neutral', width=None)
    imgui.same_line()
    edited, exposure = draw_float(input_value, name='exposure')
    if neutral:
        return input_value != NEUTRAL, NEUTRAL
    if edited:
        return exposure != input_value, exposure
    return False, input_value
