"""A photo's exposure as one compact row: a Neutral button, then a drag field.

Call it once per photo, keyed by the photo, from the photo editor's views:
    changed, photo.exposure = draw_exposure(photo.exposure, key=photo.id)
Exposure is in stops and may be negative. The caller owns the value, so a change
made elsewhere in the app shows in the row on its next run.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_float

NEUTRAL = 0.0    # the exposure the Neutral button sets; change it for another baseline
GAP = 4.0        # pixels between the button and the field; widen for a looser row


@gui(height=None)
def draw_exposure(input_value: float):
    neutral, _ = draw_button('Neutral', name='neutral', width=None)
    imgui.same_line(spacing=GAP)
    edited, dragged = draw_float(input_value, name='exposure')
    if neutral:
        exposure = NEUTRAL
    elif edited:
        exposure = dragged
    else:
        exposure = input_value
    changed = exposure != input_value
    return changed, float(exposure)
