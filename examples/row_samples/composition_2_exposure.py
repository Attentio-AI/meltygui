"""Exposure row for a photo editor: a wrapped Neutral button, then a drag field that fills the rest.

Call it once per photo, keyed by the photo's id:
    changed, photo.exposure = draw_exposure(photo.exposure, key=photo.id)

Exposure is in stops. It can be negative (darker) or positive (brighter).
The caller owns the value. An edit made elsewhere in the app shows on the next
run, because a float argument compares by value.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_float

NEUTRAL = 0.0  # the exposure the Neutral button sets; change it for a different reference point


@gui(height=None, listen=())
def draw_exposure(input_value: float):
    neutral, _ = draw_button('Neutral', name='neutral', width=None)
    imgui.same_line()
    edited, dragged = draw_float(input_value, name='exposure')
    # Neutral replaces the value, so it wins over a drag or typing it finished in the same run
    if neutral:
        value = NEUTRAL
    elif edited:
        value = float(dragged)
    else:
        value = input_value
    changed = value != input_value
    return changed, value
