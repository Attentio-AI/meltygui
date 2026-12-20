"""Click a job to pick it: the pick gets its look from outside `draw_progress`, by key.

    .venv/bin/python examples/progress_pick.py

The style table is keyed by the picked job, so a click restyles one bar and the one before it.
The title buttons are called in the board, not in the row: a `Batch.pick` write from inside a
row did not rerun the board that reads it.
The top bar is the batch: the mean of the rows.
"""
from functools import cache

from meltygui import gui, imgui, os_window, save, style
from meltygui.rust import draw_button, draw_float

from progress_view import draw_progress

LIFT = (0.18, 0.0, 0.12)         # what the pick adds to the track and the bar


@save
class Batch:
    shares = {'fetch': 1.0, 'train': 0.42, 'render': 0.08, 'export': 0.0, 'upload': 0.65}
    pick = 'render'


@cache
def picked(key):
    """One table per key: the same one each run keeps the rows idle."""
    return {(key, draw_progress): style(background=LIFT)}


def table(parent):
    """A rule, not a table: it is asked again as frames arrive, so a pick made below it in the
    same run restyles on the next frame."""
    return picked(Batch.pick)


@gui(height=None)
def job(input_value: float = 0.0):
    """The share as a number and as a bar."""
    _, value = draw_float(input_value, width=70)
    imgui.same_line()
    draw_progress(value)
    return value != input_value, value


@gui(scroll=True)
def board():
    shares = Batch.shares
    draw_progress(sum(shares.values()) / len(shares) if shares else None, name='batch')
    with style(inside=table):
        for key, share in shares.items():
            # The title is the board's own child: its press reruns the board, which owns the pick.
            chosen, _ = draw_button(key, key=key, width=110)
            if chosen:
                Batch.pick = key
            imgui.same_line()
            changed, value = job(share, key=key)
            if changed:
                Batch.shares = {**shares, key: value}


@os_window
def progress_pick():
    board()
