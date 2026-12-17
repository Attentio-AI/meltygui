"""The booth: draw_bus with its Mute label five points larger.

Only calls to draw_button inside the booth are styled. The field, the layout and
Mute's behaviour stay exactly as supplied_bus draws them.
"""
from meltygui import gui, style
from meltygui.rust import draw_button

from supplied_bus import draw_bus

# Change the 5 to grow or shrink the Mute label (signed points over the written font)
LOUD_MUTE = style(inside={(draw_bus, draw_button): style(font_size=5)})


@LOUD_MUTE
@gui
def draw_booth(input_value: float):
    return draw_bus(input_value, name='bus')
