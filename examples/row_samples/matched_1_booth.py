"""Booth: the supplied bus with a larger Mute caption.

Run inside an @os_window root as draw_booth(value). The style table below
reaches only the Mute button that draw_bus calls. The float field and any
controls outside the booth keep their usual size.
"""
from meltygui import gui, style
from meltygui.rust import draw_button
from supplied_bus import draw_bus

# Points added to the Mute caption in the booth. Change it to resize the caption.
MUTE_FONT_SIZE = 5


@style(inside={(draw_bus, draw_button): style(font_size=MUTE_FONT_SIZE)})
@gui
def draw_booth(input_value: float):
    return draw_bus(input_value, name='bus')
