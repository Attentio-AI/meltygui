"""draw_log on a growing event history.

    .venv/bin/python examples/log.py

`Events.lines` is the history, a tuple of strings kept in Events.pkl beside this file. "Add" appends
one event by passing a new tuple, as a caller of `draw_log` does; "Add 1000" appends many. Type in
the search box to keep the matching entries, step through their pages, scroll a page to read the
long entries in full. Importing this file opens nothing: the window starts under the main guard.
"""
import random

from meltygui import imgui, os_window, save
from meltygui.rust import draw_button, draw_log

GAP = 4.0                       # pixels between the toolbar's buttons
WORDS = ('loaded', 'saved', 'step', 'loss', 'grad', 'warning', 'checkpoint', 'cuda:0', 'batch', 'epoch')


def event(at):
    """A made up event: mostly one line, now and then a long one."""
    rng = random.Random(at)
    words = rng.choices(WORDS, k=rng.choice((4, 6, 8, 120)))
    return ' '.join(words)


@save
class Events:
    lines = tuple(event(at) for at in range(500))


def history():
    """The root: a toolbar that appends, and the log under it."""
    one, _ = draw_button('Add', name='add', width=None)
    imgui.same_line(spacing=GAP)
    many, _ = draw_button('Add 1000', name='many', width=None)
    start = len(Events.lines)
    if one:
        Events.lines += (event(start),)
    if many:
        Events.lines += tuple(event(at) for at in range(start, start + 1000))
    draw_log(Events.lines, name='log', page_size=20)


if __name__ == '__main__':
    os_window(history, min_width=320, min_height=240)
