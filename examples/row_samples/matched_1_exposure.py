"""Exposure row for a photo editor: a Neutral button, then a drag field filling the rest.

Call once per photo with a stable key; the caller owns the value:
    changed, photo.exposure = draw_exposure(photo.exposure, key=photo_id)
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_float

NEUTRAL = 0.0  # exposure the Neutral button sets; change for another reset point


@gui(height=None)
def draw_exposure(input_value: float):
    neutral, _ = draw_button("Neutral", name="neutral", width=None)
    imgui.same_line()
    edited, dragged = draw_float(input_value, name="exposure")
    if neutral:
        if input_value != NEUTRAL:
            return True, NEUTRAL
        return False, input_value
    if edited:
        if dragged != input_value:
            return True, dragged
    return False, input_value
