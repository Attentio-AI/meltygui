"""A score row: -1 and +1 buttons, then a draggable integer field that fills the rest of the row.

The caller owns the score, so a correction made elsewhere shows on the next run. Scores may go
below zero. Publish with `.venv/bin/python stubs.py`, then give each team its own key:

    changed, Scores.teams[team] = meltygui.rust.draw_count(Scores.teams[team], key=team)
"""
from meltygui import gui, imgui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_int

STEP = 1  # points per button press; change both captions if you change this
SPACING = 4.0  # pixels between the buttons and the field; raise it for a looser row


@gui(height=None, listen=())
def draw_count(input_value: int):
    lowered, _ = draw_button('-1', name='lower', width=None)
    imgui.same_line(spacing=SPACING)
    raised, _ = draw_button('+1', name='raise', width=None)
    imgui.same_line(spacing=SPACING)
    edited, typed = draw_int(input_value, name='score')

    # A press can also finish typing in the field: the buttons take priority.
    step = 0
    if raised:
        step += STEP
    if lowered:
        step -= STEP
    if raised or lowered:
        score = input_value + step
    elif edited:
        score = typed
    else:
        return False, input_value
    if score == input_value:
        return False, input_value
    return True, score
