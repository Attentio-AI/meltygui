"""A booth around the supplied bus: Mute is drawn five points larger.

Use as draw_booth(level). Change BOOTH_MUTE_POINTS to resize the Mute caption.
"""
from meltygui import gui, style
from meltygui.rust import draw_button
from supplied_bus import draw_bus

BOOTH_MUTE_POINTS = 5  # points added to the Mute caption inside the booth

BOOTH = style(inside={draw_button: style(font_size=BOOTH_MUTE_POINTS)})


@BOOTH
@gui
def draw_booth(input_value: float):
    return draw_bus(input_value, name='bus')
