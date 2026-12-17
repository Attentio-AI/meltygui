"""The exposure of one photo as a compact row: a Neutral button, then a drag field.

Publish with `.venv/bin/python stubs.py`, then key one row per photo:
    changed, photo.exposure = meltygui.rust.draw_exposure(photo.exposure, key=photo.id)
The caller owns the value, so exposure changed elsewhere shows here on the next run.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_float

NEUTRAL = 0.0  # what the button sets; change it for another reference exposure


@gui(height=None, listen=())
def draw_exposure(input_value: float):
    neutral, _ = draw_button("Neutral", name="neutral", width=None)
    imgui.same_line()
    edited, exposure = draw_float(input_value, name="exposure")
    if neutral:
        exposure = NEUTRAL
    elif not edited:
        exposure = input_value
    changed = exposure != input_value
    return changed, exposure
