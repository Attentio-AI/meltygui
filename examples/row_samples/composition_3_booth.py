"""Booth: the supplied bus strip with a larger Mute caption.

Use it as draw_booth(Mixer.level) inside any @gui view or @os_window.
The style applies only to the draw_button that draw_bus calls here.
The bus field and every control outside the booth keep their usual size.
"""
from meltygui import gui, style
from meltygui.rust import draw_button
from supplied_bus import draw_bus

# Points added to the Mute caption. Raise it for a larger caption, or set 0 to restore it.
MUTE_FONT_OFFSET = 5

# Matches the button inside draw_bus only. The float field is not matched.
BOOTH = style(inside={(draw_bus, draw_button): style(font_size=MUTE_FONT_OFFSET)})


@gui
def draw_booth(input_value: float):
    with BOOTH:
        return draw_bus(input_value, name='bus')
