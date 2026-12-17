"""The booth: draw_bus with its Mute caption five points larger.

Only the Mute button inside this view is matched. The field and every
control outside the booth keep their usual font. Change BOOTH_FONT to
tune the caption.
"""
from meltygui import gui, style
from meltygui.rust import draw_button
from supplied_bus import draw_bus

BOOTH_FONT = 5  # points added to the Mute caption in the booth


@style(inside={(draw_bus, draw_button): style(font_size=BOOTH_FONT)})
@gui
def draw_booth(input_value: float):
    return draw_bus(input_value, name='bus')
