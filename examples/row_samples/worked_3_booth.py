"""A booth around the supplied bus: draw_bus unchanged, with its Mute caption five points larger.

The style starts inside draw_booth, so the bus's field and controls elsewhere keep their usual size.
To change the size, edit MUTE_POINTS.
"""
from meltygui import gui, style
from meltygui.rust import draw_button
from supplied_bus import draw_bus

MUTE_POINTS = 5    # points added to the Mute caption inside the booth


@style(inside={(draw_bus, draw_button): style(font_size=MUTE_POINTS)})
@gui
def draw_booth(input_value: float):
    return draw_bus(input_value)
