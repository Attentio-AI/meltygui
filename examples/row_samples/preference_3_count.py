"""A score row: -1 and +1 buttons, then a draggable integer field filling the rest.

Caller: changed, Score.teams['red'] = meltygui.rust.draw_count(Score.teams['red'], key='red')
The caller owns the score, so corrections made elsewhere show on the next run.
Home: meltygui/view/common/count_view.py. Publish with .venv/bin/python stubs.py.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_int

STEP = 1          # points per button press; change for bigger steps
SPACING = 4.0     # pixels between the controls on the row


@gui(height=None)
def draw_count(input_value: int):
    lowered, _ = draw_button('-1', name='minus', width=None)
    imgui.same_line(spacing=SPACING)
    raised, _ = draw_button('+1', name='plus', width=None)
    imgui.same_line(spacing=SPACING)
    _, score = draw_int(input_value, name='score', width=1e8)
    if lowered:
        score = score - STEP
    if raised:
        score = score + STEP
    changed = score != input_value
    return changed, score
