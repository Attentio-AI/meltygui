"""A scorekeeper's count: two step buttons and a draggable integer field on one compact row.

Run it from a team's row in your app, keyed by the team so each row keeps its own identity:

    for team in Scores.teams:
        changed, Scores.teams[team] = draw_count(Scores.teams[team], key=team)

The caller owns the score. A correction made elsewhere shows here on the next run.
Publish it as meltygui.rust.draw_count by placing this file at
meltygui/view/common/count_view.py and running stubs.py.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_int

STEP = 1  # how far each button moves the score; raise it to step by more
GAP = 4.0  # pixels between the controls on the row; change to loosen or tighten it


@gui(height=None)
def draw_count(input_value: int):
    """Edit a score: -1 and +1 step it, the field takes typed or dragged values. Scores may go below zero."""
    # Wrapped buttons first, so the field fills exactly the width that remains
    lowered, _ = draw_button('-1', name='minus', width=None)
    imgui.same_line(spacing=GAP)
    raised, _ = draw_button('+1', name='plus', width=None)
    imgui.same_line(spacing=GAP)
    edited, score = draw_int(input_value, name='score')

    # A button press can finish typing in the field: the step adjusts the committed value
    if not edited:
        score = input_value
    if lowered:
        score = score - STEP
    if raised:
        score = score + STEP

    changed = score != input_value
    return changed, score
