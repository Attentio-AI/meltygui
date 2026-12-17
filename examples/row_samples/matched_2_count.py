"""A team's score in one compact row: wrapped -1 and +1 buttons, then a draggable integer field that fills the rest.

Call it from an app, one row per team, with a key per team:
    changed, Score.teams['red'] = meltygui.rust.draw_count(Score.teams['red'], key='red')
The caller owns the score, so a correction made elsewhere shows on the next run.
Publish with `.venv/bin/python stubs.py`. The parts are the constants below and draw_count.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_int

STEP = 1            # how much each button moves the score: change both captions with it
GAP = 4.0           # pixels between the controls: raise it to loosen the row


@gui(height=None)
def draw_count(input_value: int):
    lowered, _ = draw_button('-1', name='lower', width=None)
    imgui.same_line(spacing=GAP)
    raised, _ = draw_button('+1', name='raise', width=None)
    imgui.same_line(spacing=GAP)
    typed, score = draw_int(input_value, name='score')
    # A press can finish typing in the field: the buttons adjust what the field just committed.
    if not typed:
        score = input_value
    if lowered:
        score = score - STEP
    if raised:
        score = score + STEP
    changed = score != input_value
    return changed, score
