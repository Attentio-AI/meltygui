"""Booth: the supplied bus, with its Mute caption five points larger.

Use inside an @gui app: `changed, Mixer.level = draw_booth(Mixer.level)`.
The style is applied only in this view, so draw_bus and draw_button keep
their usual size elsewhere. The field and the button's position and
behaviour come from draw_bus unchanged.
Change MUTE_FONT_STEP to resize the caption.
"""
from meltygui import gui, style
from meltygui.rust import draw_button
from supplied_bus import draw_bus

MUTE_FONT_STEP = 5  # points added to the Mute caption in the booth; 0 restores it


@style(inside={(draw_bus, draw_button): style(font_size=MUTE_FONT_STEP)})
@gui
def draw_booth(input_value: float):
    return draw_bus(input_value)
