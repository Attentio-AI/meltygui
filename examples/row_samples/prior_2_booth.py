"""The booth: a bus strip whose Mute label is five points larger.

Use: changed, level = draw_booth(level). draw_bus comes from supplied_bus unchanged.
Only draw_button calls inside draw_bus are restyled, so the field and every
control outside the booth keep their usual size. The Mute button's explicit
position and its press behaviour stay as draw_bus wrote them.
"""
from meltygui import gui, style
from meltygui.rust import draw_button
from supplied_bus import draw_bus

# Points added to the Mute label inside the booth: change 5 to resize it
MUTE_LABEL = style(font_size=5)

# Path selector: a draw_button called within draw_bus, and nothing else
BOOTH = style(inside={(draw_bus, draw_button): MUTE_LABEL})


@BOOTH
@gui
def draw_booth(input_value: float):
    return draw_bus(input_value, name='bus')
