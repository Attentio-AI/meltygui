"""A scoreboard that keeps a log of every change, newest first, and takes the last one back.

    .venv/bin/python examples/gui_scoreboard_log.py

The next step after gui_scoreboard.py: a press on the wrong team is one Undo away, and every
correction leaves a line. The rows are the same `draw_count` rows. The root compares the scores
with what it saw last and logs the difference, so a press, a drag and a typed number are all
seen alike. Changes to one team within MERGE seconds are one line: a burst of presses or a drag
is undone at once. Undo is itself a correction made outside the rows, which they show at once.
`Game` (scores and log) is kept in Game.pkl beside this file.
"""
import time

from meltygui import columns, gui, imgui, os_window, rows, save
from meltygui.rust import draw_button, draw_count

GAP = 12.0          # space between the widest team name and the buttons
MERGE = 1.5         # seconds within which changes to one team are one line of the log
SHOWN = 40          # lines of the log drawn, newest first
TOOLS = 30.0        # height of the row that holds Undo


@save
class Game:
    """The score of each team, and the log: [team, before, after, time], oldest first."""
    teams = {'Red': 0, 'Blue': 0, 'Green': 0}
    log = []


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


@gui(listen=())
def history(input_value: list):
    """The newest SHOWN lines of the log."""
    for team, before, after, _ in reversed(input_value[-SHOWN:]):
        imgui.text(f'{team}   {after - before:+d}   ({before} to {after})')


def note(log, seen, scores):
    """Log what changed in `scores` since `seen`. A team changed again within MERGE seconds of its
    line extends that line, when it is the newest."""
    now = time.time()
    for team, after in scores.items():
        before = seen.get(team, after)
        if after == before:
            continue
        last = log[-1] if log else None
        if last is not None and last[0] == team and now - last[3] < MERGE:
            last[2] = after
            last[3] = now
        else:
            log.append([team, before, after, now])
    seen.clear()
    seen.update(scores)


@os_window(no_save=('seen',))
def scoreboard_log(split: list, seen: dict, cache=None):
    if not seen:
        seen.update(Game.teams)
    with columns(('teams', 'log'), sizes=split or None) as panes:
        with panes.cell('teams'):
            changed, _ = teams(Game.teams, name='teams')
            if changed:
                note(Game.log, seen, Game.teams)
                cache.invalidate(Game.log)
        with panes.cell('log'), rows(('tools', 'lines'), fixed=(TOOLS, None), padding=0) as log:
            with log.cell('tools'):
                undo, _ = draw_button('Undo', name='undo', width=None)
            if undo and Game.log:
                team, before, _, _ = Game.log.pop()
                Game.teams[team] = before
                seen[team] = before
                cache.invalidate(Game.teams)
                cache.invalidate(Game.log)
            with log.cell('lines'):
                history(Game.log, name='history')
        split[:] = panes.sizes()
