"""What I wished for after keeping score with `draw_count`: other steps than one, and taking a tap back.

    .venv/bin/python examples/gui_scorekeeper_steps.py

`tally` is `draw_count` (view/common/count_view.py) with its steps as a parameter: a basketball
board scores +1, +2 and +3, and -1 takes a point off. Every change on the board goes into
`Game.log`; Undo takes the newest one back. `Game` is kept in Game.pkl beside this file. Compare
with gui_scorekeeper.py, which uses the public `draw_count` as it is.
"""
from meltygui import FILL, gui, imgui, os_window, save
from meltygui.rust import draw_button, draw_int
from meltygui.view.common.value_view import PAD

STEPS = (-1, 1, 2, 3)       # one module tuple: a tuple built in the call would run every row again
LABEL = 64.0                # where every row's tally starts, after the team's name
ROOM = '-000'               # a wrapping row's field is at least as wide as this text


@save
class Game:
    teams = {'Home': 0, 'Away': 0}
    log = []                # (team, what the change added), newest last


@gui(listen=(), height=None)
def tally(input_value: int, steps=(-1, 1), width=0.0, height=0.0, canvas=None):
    """`draw_count` with a button per step, labelled with its number."""
    tall = None
    if canvas.height is not None:
        tall = height
    step = 0
    for by in steps:
        pressed, _ = draw_button(f'{by:+d}', key=by, width=None, height=tall)
        if pressed:
            step += by
        imgui.same_line()
    field = FILL
    if canvas.width is None:
        field = max(imgui.core._box_text(str(input_value)).x, imgui.core._box_text(ROOM).x) + 2.0 * PAD
    edited, typed = draw_int(input_value, name='field', width=field, height=tall)
    value = input_value
    if edited:
        value = typed
    value += step
    return value != input_value, value


@os_window(min_width=360, min_height=120, use_cache=False)
def basketball():
    undo, _ = draw_button('Undo', name='undo', width=None)
    if undo and Game.log:
        team, added = Game.log.pop()
        Game.teams[team] -= added
    if Game.log:
        imgui.same_line()
        team, added = Game.log[-1]
        imgui.text(f'{team} {added:+d}')
    for team, score in Game.teams.items():
        imgui.align_text_to_frame_padding()
        imgui.text(team)
        imgui.same_line(LABEL)
        edited, Game.teams[team] = tally(score, key=team, steps=STEPS)
        if edited:
            Game.log.append((team, Game.teams[team] - score))
