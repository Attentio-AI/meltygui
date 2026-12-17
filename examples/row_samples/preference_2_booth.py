"""The booth: the supplied bus with a larger Mute label.

Run inside an @os_window root as draw_booth(value). The bus view is used as
supplied. The style below reaches only the buttons drawn inside the booth, so
the field and any controls outside the booth keep their usual size.
"""
from meltygui import gui, style
from meltygui.rust import draw_button

from supplied_bus import draw_bus

# Points added to the Mute label in the booth. Raise or lower to change it.
MUTE_FONT_STEP = 5

# Matches the draw_button calls inside the booth only. A number is a signed
# offset, so the label is five points larger than written.
BOOTH = {draw_button: style(font_size=MUTE_FONT_STEP)}


@style(inside=BOOTH)
@gui
def draw_booth(input_value: float):
    return draw_bus(input_value, name='bus')
