"""The booth: draw_bus as supplied, with its Mute caption five points larger.

Run it from a root as `changed, Mixer.level = draw_booth(Mixer.level)`.
The style is scoped to this view, so draw_bus called elsewhere is unchanged.
"""
from meltygui import gui, style
from meltygui.rust import draw_button
from supplied_bus import draw_bus

# Only buttons inside draw_bus grow. The field keeps its font.
# Change 5 to resize the Mute caption.
BOOTH = style(inside={(draw_bus, draw_button): style(font_size=5)})


@gui
def draw_booth(input_value: float):
    with BOOTH:
        return draw_bus(input_value, name='bus')
