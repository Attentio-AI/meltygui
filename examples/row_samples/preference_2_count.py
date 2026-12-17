"""A score row: -1 and +1 buttons, then a draggable integer field filling the rest of the row.

Publish with `.venv/bin/python stubs.py`, then call it as meltygui.rust.draw_count.
Give each team its own key. Keep the score in the app's @save class so corrections
made elsewhere show up here on the next run:
    changed, Scores.teams[team] = draw_count(Scores.teams[team], key=team)
Scores are plain ints and may go below zero.
"""
from meltygui import gui, imgui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_int

GAP = 4.0  # pixels between the buttons and the field; raise it to spread the row
STEP = 1  # how much one button press changes the score


@gui(height=None, listen=())
def draw_count(input_value: int):
    lowered, _ = draw_button('-1', name='lower', width=None)
    imgui.same_line(spacing=GAP)
    raised, _ = draw_button('+1', name='raise', width=None)
    imgui.same_line(spacing=GAP)
    _, score = draw_int(input_value, name='score', width=1e8)
    if lowered:
        score = score - STEP
    if raised:
        score = score + STEP
    changed = score != input_value
    return changed, score
