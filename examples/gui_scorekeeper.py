"""A scorekeeper: one `draw_count` row per team, and a pane of corrections that edits the same scores.

    .venv/bin/python examples/gui_scorekeeper.py

Press -1 or +1, drag a score sideways or click it to type one. Scores go below zero. Correct a
score on the right (`draw_any` of the same dict) and its row follows. `Scores` is a `@save`
class: the scores are kept in Scores.pkl beside this file, so try it on a copy in a folder of
its own. The split between the panes is the window's state.
"""
from meltygui import columns, gui, imgui, os_window, save
from meltygui.rust import draw_any, draw_count

LABEL = 72.0        # where every row's count starts, after the team's name


@save
class Scores:
    teams = {'Red': 0, 'Blue': 0, 'Green': 0}


@gui(height=None)
def board(input_value: dict):
    """A row per team: its name, then its count."""
    changed = False
    for team, score in input_value.items():
        imgui.align_text_to_frame_padding()
        imgui.text(team)
        imgui.same_line(LABEL)
        edited, input_value[team] = draw_count(score, key=team)
        if edited:
            changed = True
    return changed, input_value


@os_window(min_width=360, min_height=160)
def scorekeeper(split: list):
    with columns(('board', 'corrections'), sizes=split or None) as panes:
        with panes.cell('board'):
            board(Scores.teams)
        with panes.cell('corrections'):
            draw_any(Scores.teams, name='corrections')
        split[:] = panes.sizes()
