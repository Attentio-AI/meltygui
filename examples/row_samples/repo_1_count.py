"""`draw_count`: a whole number with -1 and +1 beside it, for a score or a tally.

    changed, Score.red = draw_count(Score.red, name='red')
    for team in Score.teams:
        changed, Score.teams[team] = draw_count(Score.teams[team], key=team)

One line: the two buttons, then the number filling the rest. The buttons are `draw_button`, the
number `draw_int` (drag it sideways, click it to type), so their colours and sizes are the levers
of value_view.py. Nothing bounds the count: it goes below zero. The count is the caller's: a
correction made elsewhere is what the row shows on the next frame it is passed.

A size given to the row is filled by its parts (`height=48.0`: taller buttons); an axis that
wraps wraps them (`width=None`: the field is as wide as its number).
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.gui_size import FILL
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_int

STEP = 1                        # what one press of a button adds or takes away


@gui(listen=(), height=None)
def draw_count(input_value: int, canvas=None):
    """A count and its -1 and +1 buttons. Return (True, count) when a press or the field changed it.
    Width fills by default, `width=None` wraps the number; height is one row unless given."""
    across = None if canvas.width is None else FILL
    tall = None if canvas.height is None else FILL
    less, _ = draw_button('-1', name='less', width=None, height=tall)
    imgui.same_line()
    more, _ = draw_button('+1', name='more', width=None, height=tall)
    imgui.same_line()
    typed, value = draw_int(input_value, name='count', width=across, height=tall)
    # A press that also ends typing in the field steps from the typed number.
    if less:
        value -= STEP
    if more:
        value += STEP
    return value != input_value, value
