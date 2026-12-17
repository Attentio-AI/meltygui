"""A score row: a -1 and a +1 button, then a draggable integer field across the rest of the row.

The caller owns the score. A correction made elsewhere shows on the next run.
Give each team a stable key so that each row keeps its own identity:

    for team in Scores.teams:
        changed, Scores.teams[team] = draw_count(Scores.teams[team], key=team)

Scores have no lower bound. To count in other increments, change STEP.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_int

STEP = 1          # how far one press moves the score; the button labels follow it
GAP = 4.0         # pixels between the controls on the row
LOWER = f'-{STEP}'
RAISE = f'+{STEP}'


@gui(height=None, listen=())
def draw_count(input_value: int):
    lowered, _ = draw_button(LOWER, name='lower', width=None)
    imgui.same_line(spacing=GAP)
    raised, _ = draw_button(RAISE, name='raise', width=None)
    imgui.same_line(spacing=GAP)
    dragged, score = draw_int(input_value, name='score', width=1e8)
    if lowered:
        score = score - STEP
    if raised:
        score = score + STEP
    changed = score != input_value
    return changed, score
