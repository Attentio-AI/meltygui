"""A scoreboard: one `draw_count` row per team, and the same scores in a corrections pane.

    .venv/bin/python examples/gui_scoreboard.py

`Score` is the app's state, a `@save` class kept in Score.pkl beside this file (try it on a copy
in a folder of its own). A team's row steps its score with -1 and +1; drag the number sideways
or click it to type one. The right pane is `draw_any` of the same dict: a correction made there
shows in the team's row at once, and a press in a row shows there. The divider is kept with the
session.
"""
from meltygui import columns, gui, imgui, os_window, save
from meltygui.rust import draw_any, draw_count

GAP = 12.0          # space between the widest team name and the buttons


@save
class Score:
    """The score of each team, in the order the rows are drawn."""
    teams = {'Red': 0, 'Blue': 0, 'Green': 0}


@gui(listen=())
def teams(input_value: dict):
    """One row per team: its name, then its count."""
    names = max((imgui.calc_text_size(team).x for team in input_value), default=0.0) + GAP
    changed = False
    for team in input_value:
        imgui.align_text_to_frame_padding()     # the name on the line of the numbers
        imgui.text(team)
        imgui.same_line(names)
        edited, input_value[team] = draw_count(input_value[team], key=team)
        if edited:
            changed = True
    return changed, input_value


@os_window
def scoreboard(split: list):
    with columns(('teams', 'corrections'), sizes=split or None) as panes:
        with panes.cell('teams'):
            teams(Score.teams, name='teams')
        with panes.cell('corrections'):
            draw_any(Score.teams, name='corrections')
        split[:] = panes.sizes()
