"""Exposure row for a photo editor: a wrapped Neutral button, then a drag field filling the rest.

One row per photo, keyed by the photo so each row keeps its own state:
    changed, photo.exposure = draw_exposure(photo.exposure, key=photo.id)
The caller owns the value, so an exposure changed elsewhere in the app shows on the next run.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_float

NEUTRAL = 0.0  # what Neutral sets; change it for another reference exposure


@gui(height=None)
def draw_exposure(input_value: float):
    reset, _ = draw_button('Neutral', name='neutral', width=None)
    imgui.same_line()
    edited, exposure = draw_float(input_value, name='exposure')  # unbounded: negative stops stay
    if reset:
        exposure = NEUTRAL  # replacing the value wins over a field edit finished by the press
    elif not edited:
        exposure = input_value
    changed = exposure != input_value
    return changed, float(exposure)
