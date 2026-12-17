"""A scorekeeper row: -1 and +1 buttons, then a draggable score field.

Use one row per team and keep each team's identity stable:
changed, Score.teams[team] = draw_count(Score.teams[team], key=team)
Corrections made elsewhere show on the next draw, because the caller owns the score.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_int


@gui(height=None)
def draw_count(input_value: int):
    subtract, _ = draw_button('-1', name='subtract', width=None)
    imgui.same_line()
    add, _ = draw_button('+1', name='add', width=None)
    imgui.same_line()
    edited, score = draw_int(input_value, name='score')
    # A press adjusts the value the field just committed.
    if subtract:
        score = score - 1
    if add:
        score = score + 1
    changed = score != input_value
    return changed, score
