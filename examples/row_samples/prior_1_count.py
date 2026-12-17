"""A score for one team: a draggable integer field, then -1 and +1 buttons.

Lives in meltygui/view/common/count_view.py. Run .venv/bin/python stubs.py to
publish it as meltygui.rust.draw_count.

The caller owns the score, so a correction made elsewhere shows on the next run:

    for team in Scores.teams:
        changed, Scores.teams[team] = draw_count(Scores.teams[team], key=team)

Scores may go below zero, so the value is never clamped.
"""
from meltygui import gui, imgui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_int

STEP = 1            # what one press adds or subtracts; change it for larger corrections
GAP = 4.0           # pixels between the field and each button; raise it to loosen the row
FIELD_WIDTH = 80.0  # width of the draggable field; widen it for scores with many digits


@gui(width=None, height=None, listen=())
def draw_count(input_value: int):
    """One team's score: drag the field, or press -1 or +1."""
    _, score = draw_int(input_value, name='score', width=FIELD_WIDTH)
    imgui.same_line(spacing=GAP)
    lowered, _ = draw_button('-1', name='down', width=None)
    imgui.same_line(spacing=GAP)
    raised, _ = draw_button('+1', name='up', width=None)
    if lowered:
        score = score - STEP
    if raised:
        score = score + STEP
    changed = score != input_value
    return changed, score
