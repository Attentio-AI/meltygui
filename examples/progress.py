"""Progress bars: `draw_progress` (meltygui/view/common/progress_view.py), many jobs in any order.

    .venv/bin/python examples/progress.py

What to look at:
- Order: the dropdown sorts the jobs by name, by share or by the order they were added. Each bar is
  keyed by its job, so a bar keeps its job wherever it moves.
- Step advances every unfinished job by a random amount; Reset sets them back. `Jobs.done` is kept
  in `Jobs.pkl` beside this file.
- Styled from outside: `DONE` tints a finished job's bar, `LATE` a job below a quarter. The view
  knows nothing about either.
"""
import random

from meltygui import gui, imgui, os_window, run, save, style
from meltygui.rust import draw_button, draw_dropdown, draw_progress
from meltygui.view.common.value_view import row

# Levers: sizes in logical pixels, the two outside styles, the orders.
PAD = 8.0
NAME = 90.0                             # room for a job's name left of its bar
TEXT = (0.92, 0.94, 0.96)
DONE = style(background=(-0.1, 0.05, -0.3))                     # greener than the bar would be
LATE = style(background=(0.25, -0.1, -0.1), radius=lambda: 0.0)  # warmer, square corners
ORDERS = ('Added', 'Name', 'Share')


@save
class Jobs:
    """The app's model: each job's done share, kept between runs in Jobs.pkl."""
    done = {'render': 0.1, 'bake': 0.45, 'upload': 0.0, 'train': 0.8, 'export': 1.0, 'index': 0.3}
    order = 'Added'


def ordered(done, order):
    """The job names in the order picked."""
    names = list(done)
    if order == 'Name':
        names.sort()
    if order == 'Share':
        names.sort(key=done.get, reverse=True)
    return names


@gui(listen=(), width=NAME)
def label(input_value: str, height=0.0):
    imgui.get_window_draw_list().add_text(0.0, (height - imgui.get_text_line_height()) * 0.5, TEXT, input_value)


@gui(listen=())
def job(input_value: float, title='', width=0.0, height=0.0):
    """One job: its name, then its bar filling the rest of the row."""
    label(title, name='name', left=0.0, top=0.0, height=height)
    scope = style()
    if input_value >= 1.0:
        scope = DONE
    elif input_value < 0.25:
        scope = LATE
    with scope:
        draw_progress(input_value, name='bar', left=NAME, top=0.0, width=width - NAME, height=height)


@gui(scroll=True)
def board(input_value: dict, order='Added', width=0.0, height=0.0):
    step = row() + PAD
    for at, name in enumerate(ordered(input_value, order)):
        job(input_value[name], key=name, title=name, left=PAD, top=PAD + at * step, width=width - 2.0 * PAD,
            height=row())


def progress(width=None, height=None):
    """The window's root, registered under the main guard: importing this file opens nothing."""
    tall = row()
    stepped, _ = draw_button('Step', name='step', left=PAD, top=PAD, width=None, height=tall)
    reset, _ = draw_button('Reset', name='reset', left=PAD + 60.0, top=PAD, width=None, height=tall)
    picked, Jobs.order = draw_dropdown(Jobs.order, name='order', choices=ORDERS, left=PAD + 130.0, top=PAD,
                                       width=110.0, height=tall)
    top = tall + 2.0 * PAD
    board(Jobs.done, name='board', order=Jobs.order, left=0.0, top=top, width=width, height=height - top)
    if stepped:
        Jobs.done = {name: min(share + random.uniform(0.0, 0.3), 1.0) for name, share in Jobs.done.items()}
    if reset:
        Jobs.done = dict.fromkeys(Jobs.done, 0.0)


if __name__ == '__main__':
    os_window(progress, min_width=320, min_height=200, use_cache=False)
    run()
