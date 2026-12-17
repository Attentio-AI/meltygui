"""A booth around the supplied bus. Only its Mute caption is five points larger.

Run inside an @os_window, for example: changed, Mixer.level = draw_booth(Mixer.level)
"""
from meltygui import gui, style
from meltygui.rust import draw_button
from supplied_bus import draw_bus

# Change the 5 to set how many points larger the Mute caption is in the booth
MUTE_LARGER = {(draw_bus, draw_button): style(font_size=5)}

# Keep any surrounding table rows and add the Mute row for this booth only
BOOTH = style(inside=lambda parent: parent | MUTE_LARGER)


@gui
def draw_booth(input_value: float):
    with BOOTH:
        return draw_bus(input_value, name='bus')
