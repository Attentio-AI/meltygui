"""Many jobs, one `draw_progress` each, in the order you pick and styled from outside the view.

    .venv/bin/python examples/progress.py

Drag a number sideways (or click and type) to move its bar, pick an order and the rows follow by key.
`Bar` is the bars' look: edit it in the right pane and only the bars change. It writes into this
file and `Jobs` keeps a pickle beside it, so try it on a copy in a folder of its own.
"""
from meltygui import Source, columns, gui, imgui, os_window, save, style
from meltygui.rust import draw_any, draw_float, draw_progress, draw_str, draw_tabs

ORDERS = ('Added', 'Most done', 'Least done')   # one object: a new tuple each run would run the tabs again
NAME = 80.                                      # width of a job's name
NUMBER = 70.                                    # width of a job's number


@save(to_code=True)
class Bar:
    radius = 6
    background = 0.0
    outline = 0.0


bar = Source(Bar)


@save
class Jobs:
    done = {'render': 0.2, 'bake': 0.65, 'train': 1.0, 'export': 0.0, 'upload': 1.25}
    order = 'Added'


def ordered(done, order):
    if order == 'Added':
        return list(done)
    return sorted(done, key=done.get, reverse=order == 'Most done')


@gui(height=None)
def job(input_value: float, label=''):
    """A job's name and share as a number, then its bar filling the rest of the row."""
    draw_str(label, editable=False, width=NAME)
    imgui.same_line()
    edited, value = draw_float(input_value, width=NUMBER)
    imgui.same_line()
    draw_progress(value)
    return edited, value


@gui
def board():
    """The order's tabs, then one row per job in that order, keyed by name. Only the bars get `Bar`."""
    _, Jobs.order = draw_tabs(Jobs.order, options=ORDERS, height=None)
    with style(inside={draw_progress: style(Bar)}):
        for name in ordered(Jobs.done, Jobs.order):
            _, Jobs.done[name] = job(Jobs.done[name], name, key=name)


@os_window
def progress(split: list):
    with columns(('jobs', 'look'), sizes=split or None) as panes:
        with panes.cell('jobs'):
            board()
        with panes.cell('look'):
            draw_any(bar)
        split[:] = panes.sizes()
