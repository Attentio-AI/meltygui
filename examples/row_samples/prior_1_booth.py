"""The booth: one supplied bus, with the Mute label five points larger.

Call draw_booth(level) where you would call draw_bus(level).
The style below selects only the draw_button calls made inside draw_bus inside this booth.
The float field and every control outside the booth keep their usual size.
The button's position, size and Mute behaviour come from draw_bus unchanged.
"""
from meltygui import gui, style
from meltygui.rust import draw_button
from supplied_bus import draw_bus


# Points added to the Mute label in the booth. Change 5 to make it larger or smaller.
MUTE_FONT_STEP = 5

# Adds one row to the surrounding style table instead of replacing it.
# The path (draw_bus, draw_button) leaves draw_float and other buttons alone.
LOUDER_MUTE = style(inside=lambda parent: parent | {(draw_bus, draw_button): style(font_size=MUTE_FONT_STEP)})


@gui
def draw_booth(input_value: float):
    with LOUDER_MUTE:
        return draw_bus(input_value, name='bus')
