"""A score with -1 and +1 buttons beside a draggable field: draw_count, a public @gui view.

Put this in meltygui/view/common/count_view.py and publish it with .venv/bin/python stubs.py.
Call it once per team with that team's key and keep what it returns:
    changed, Scores.teams[team] = meltygui.rust.draw_count(Scores.teams[team], key=team)
The caller owns the score, so a correction made elsewhere shows on the next run.
Scores are not clamped and can go below zero.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_int


@gui(height=None, listen=())
def draw_count(input_value: int):
    # Wrapped buttons come first. The field fills the rest of the row.
    lowered, _ = draw_button('-1', name='lower', width=None)
    imgui.same_line()
    raised, _ = draw_button('+1', name='raise', width=None)
    imgui.same_line()
    edited, value = draw_int(input_value, name='score')
    # A press that also ends typing applies the step to the typed value.
    if lowered:
        value = value - 1
    if raised:
        value = value + 1
    changed = value != input_value
    return changed, value
