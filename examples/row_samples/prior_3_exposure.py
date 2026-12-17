"""Exposure row for a photo editor: a Neutral button, then a drag field.

Publish with `.venv/bin/python stubs.py`, then call it once per photo:
    changed, photo.exposure = draw_exposure(photo.exposure, key=photo_id)
The caller owns the value, so an exposure set elsewhere shows on the next run.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_float

NEUTRAL = 0.0  # the exposure Neutral restores; change it for another reset point
GAP = 4.0  # pixels between the button and the field; raise it to loosen the row


@gui(width=1e8, height=None, listen=())
def draw_exposure(input_value: float):
    pressed, _ = draw_button('Neutral', name='neutral', width=None)
    imgui.same_line(spacing=GAP)
    edited, value = draw_float(input_value, name='value')
    if pressed:
        value = NEUTRAL
    changed = value != input_value
    return changed, float(value)
