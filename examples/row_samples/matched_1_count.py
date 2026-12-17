"""draw_count: a team's score on one compact line, with -1 and +1 buttons and a draggable field.

The caller owns the score. Key one row per team, and keep the result:

    changed, Scores.teams[team] = draw_count(Scores.teams[team], key=team)

A correction made elsewhere to Scores.teams[team] shows on the row's next run.
Scores may go below zero; nothing clamps them.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_int

SPACING = 4.0  # pixels between the buttons and the field; raise it for a looser row
STEP = 1  # how much each button adds or takes away; change the labels with it


@gui(height=None)
def draw_count(input_value: int):
    lowered, _ = draw_button("-1", name="lower", width=None)
    imgui.same_line(spacing=SPACING)
    raised, _ = draw_button("+1", name="raise", width=None)
    imgui.same_line(spacing=SPACING)
    edited, typed = draw_int(input_value, name="score")

    # A press can finish a drag or typing in the field. The buttons adjust
    # the value the field just committed instead of discarding it.
    score = input_value
    if edited:
        score = typed
    if lowered:
        score = score - STEP
    if raised:
        score = score + STEP

    changed = score != input_value
    return changed, score
