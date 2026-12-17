"""A booth around the supplied bus strip: its Mute label is five points larger.

Run from an app: `changed, Mix.level = draw_booth(Mix.level)`.
The bus is drawn by `supplied_bus.draw_bus`, unchanged. Only its Mute button is selected.
Its field and every control outside the booth keep their usual size.
"""
from meltygui import gui, style
from meltygui.rust import draw_button
from supplied_bus import draw_bus

# Points added to the Mute label inside the booth. Raise or lower this to change it.
MUTE_FONT_SIZE = 5

# The path matches only buttons that draw_bus calls inside the booth, so the field is unaffected.
BOOTH = style(inside={(draw_bus, draw_button): style(font_size=MUTE_FONT_SIZE)})


@BOOTH
@gui
def draw_booth(input_value: float):
    return draw_bus(input_value, name='bus')
