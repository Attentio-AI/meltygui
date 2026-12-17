"""Exposure row for a photo editor: a Neutral button beside a drag field.

The file lives at meltygui/view/common/exposure_view.py. Run `.venv/bin/python stubs.py`
to publish it, then use it from an app as `meltygui.rust.draw_exposure`.

The caller owns the value, so an edit made elsewhere in the app shows on the next frame.
Key each photo's row, for example `draw_exposure(Photos.exposure[id], key=id)`.
Exposure is in stops and is never clamped, so negative values are kept.
"""
from meltygui import gui, imgui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_float

NEUTRAL = 0.0   # the exposure the button restores; change it to reset to a different value
SPACING = 4.0   # pixels between the button and the field; raise it for a looser row


@gui(height=None, listen=())
def draw_exposure(input_value: float):
    """Edit an exposure in stops. Neutral sets it to 0.0."""
    neutral, _ = draw_button('Neutral', name='neutral', width=None)
    imgui.same_line(spacing=SPACING)
    dragged, exposure = draw_float(input_value, name='exposure', width=1e8)
    if neutral:
        exposure = NEUTRAL
    changed = exposure != input_value
    return changed, exposure
