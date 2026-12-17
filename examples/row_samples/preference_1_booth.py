"""The booth: the supplied bus with its Mute label five points larger.

Use as draw_booth(level). The style reaches only the draw_button that
draw_bus calls, so the field, the button's position and size, and Mute
behaviour stay as draw_bus wrote them. Outside the booth nothing changes.
"""
from meltygui import gui, style
from meltygui.rust import draw_button
from supplied_bus import draw_bus

# Points added to the Mute label in the booth. Change it to resize the label.
MUTE_FONT_SIZE = 5

# Path selector: the button called inside draw_bus, and nothing else.
BOOTH = {(draw_bus, draw_button): style(font_size=MUTE_FONT_SIZE)}


@style(inside=BOOTH)
@gui
def draw_booth(input_value: float):
    return draw_bus(input_value)
