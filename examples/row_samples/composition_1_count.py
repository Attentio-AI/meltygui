"""A score for one team: -1 and +1 buttons, then a draggable integer field.

Use it from an app as `meltygui.rust.draw_count(score, key=team)`. Run
`.venv/bin/python stubs.py` after changing the signature.

The caller owns the score. It can apply corrections from elsewhere, and the
row shows whatever it passes on the next run.
"""

from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_int

# Pixels between the buttons and the field. Raise it for a looser row.
SPACING = 4.0

# The amount one press adds or subtracts. Change it for scores kept in larger steps.
STEP = 1


@gui(height=None, listen=())
def draw_count(input_value: int):
    """Edit a score by dragging, typing, or pressing -1 or +1. Negative scores are allowed."""
    # Wrapped buttons come first, so the field fills the space that remains.
    lowered, _ = draw_button("-1", name="lower", width=None)
    imgui.same_line(spacing=SPACING)
    raised, _ = draw_button("+1", name="raise", width=None)
    imgui.same_line(spacing=SPACING)
    edited, typed = draw_int(input_value, name="score")

    # A press can finish typing in the field. In that case the step adjusts the committed value.
    score = input_value
    if edited:
        score = typed
    if lowered:
        score = score - STEP
    if raised:
        score = score + STEP

    changed = score != input_value
    return changed, score
