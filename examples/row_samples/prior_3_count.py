"""A score with a draggable integer field and buttons labelled -1 and +1, in one compact row.

The caller owns the score. Each team's row is its own view:

    for team in Match.scores:
        changed, Match.scores[team] = draw_count(Match.scores[team], key=team)

Scores may go below zero. A correction made elsewhere, for example
`Match.scores['Red'] -= 2`, shows on the next run because the row draws
the value it is passed.

To publish this view, put this file at meltygui/view/common/count_view.py and run
`.venv/bin/python stubs.py`. Then use it as `meltygui.rust.draw_count`.
To adjust the row, edit the constants below.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_int

FIELD_WIDTH = 64.0  # width of the draggable score field; raise it for long scores
GAP = 4.0           # space between the field and each button
STEP = 1            # amount each button adds or subtracts


@gui(width=None, height=None, listen=())
def draw_count(input_value: int):
    """Edit an integer score by dragging it or by pressing -1 and +1."""
    score = input_value
    dragged, dragged_score = draw_int(score, name='score', width=FIELD_WIDTH)
    if dragged:
        score = dragged_score
    imgui.same_line(spacing=GAP)
    lowered, _ = draw_button('-1', name='minus', width=None)
    if lowered:
        score = score - STEP
    imgui.same_line(spacing=GAP)
    raised, _ = draw_button('+1', name='plus', width=None)
    if raised:
        score = score + STEP
    changed = score != input_value
    return changed, score
