"""The booth: the supplied bus with a Mute caption five points larger.

Call draw_booth(Mixer.gain) from a view or an @os_window root, for example
`changed, Mixer.gain = draw_booth(Mixer.gain)`. draw_bus is used unchanged.
The style reaches only its draw_button call, so the float field keeps its size.
The style is a decorator on draw_booth, so controls outside the booth keep
their usual size. Change MUTE_FONT_STEP to resize the caption.
"""
from meltygui import gui, style
from meltygui.rust import draw_button
from supplied_bus import draw_bus

MUTE_FONT_STEP = 5  # points added to the Mute caption in the booth; 0 restores it

MUTE_LARGER = {draw_button: style(font_size=MUTE_FONT_STEP)}


@style(inside=lambda parent: parent | MUTE_LARGER)  # keeps rows from surrounding styles
@gui
def draw_booth(input_value: float):
    return draw_bus(input_value)  # passes the bus's (changed, value) through, Mute included
