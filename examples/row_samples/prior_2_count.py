"""A scorekeeper row: -1, a draggable score, +1.

Call it once per team, keyed by the team:
    changed, Scores.teams[team] = draw_count(Scores.teams[team], key=team)
The caller owns the score. A correction made elsewhere shows on the next run.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_int

FIELD_WIDTH = 80.0  # width of the score field; raise it for longer scores
GAP = 4.0  # space between the field and each button


@gui(height=None, listen=())
def draw_count(input_value: int):
    score = input_value
    lowered, _ = draw_button('-1', name='minus', width=None)
    if lowered:
        score = score - 1
    imgui.same_line(spacing=GAP)
    _, score = draw_int(score, name='score', width=FIELD_WIDTH)
    imgui.same_line(spacing=GAP)
    raised, _ = draw_button('+1', name='plus', width=None)
    if raised:
        score = score + 1
    changed = score != input_value
    return changed, score
