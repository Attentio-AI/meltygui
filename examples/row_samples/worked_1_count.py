"""A scorekeeper's row: a -1 and a +1 button, then a draggable field with the score.

Call it once per team with a stable key. The caller owns each score, so a
correction made elsewhere appears on the next run:

    for team in Scores.teams:
        changed, Scores.teams[team] = draw_count(Scores.teams[team], key=team)

Scores may go below zero; nothing clamps them.
Levers: STEP (what a button adds or takes away), GAP (pixels between controls).
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_int

STEP = 1  # change to score in larger steps; the button labels follow it
GAP = 4.0  # pixels between the buttons and the field; raise for a looser row


@gui(height=None, listen=())
def draw_count(input_value: int):
    lowered, _ = draw_button(f'-{STEP}', name='minus', width=None)
    imgui.same_line(spacing=GAP)
    raised, _ = draw_button(f'+{STEP}', name='plus', width=None)
    imgui.same_line(spacing=GAP)
    edited, score = draw_int(input_value, name='score')
    # A button press can also finish a drag or typed edit; the button wins.
    if lowered:
        return True, input_value - STEP
    if raised:
        return True, input_value + STEP
    return edited, score
