"""A scorekeeper's count: one team's integer score on a compact row.

`draw_count(score)` draws a -1 button, a +1 button and a draggable integer
field that fills the rest of the row. Scores may go below zero.

The caller owns the score, so a correction made elsewhere shows on the next
run. Give each team's row its own key:

    for team in Scores.teams:
        changed, Scores.teams[team] = draw_count(Scores.teams[team], key=team)

Home: meltygui/view/common/count_view.py. Publish with
`.venv/bin/python stubs.py`, then use it as `meltygui.rust.draw_count`.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_int

STEP = 1          # how far one press of -1 or +1 moves the score
SPACING = 4.0     # pixels between the buttons and the field; raise for a looser row


@gui(height=None, listen=())
def draw_count(input_value: int):
    # Wrapped buttons come first. The field then fills the width that remains.
    lowered, _ = draw_button('-1', name='lower', width=None)
    imgui.same_line(spacing=SPACING)
    raised, _ = draw_button('+1', name='raise', width=None)
    imgui.same_line(spacing=SPACING)
    edited, typed = draw_int(input_value, name='score')

    # A press can finish typing in the field. The buttons adjust the value the
    # field just committed. When the field reports no edit, keep the caller's value.
    score = input_value
    if edited:
        score = typed
    if lowered:
        score = score - STEP
    if raised:
        score = score + STEP

    changed = score != input_value
    return changed, score
