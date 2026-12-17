"""notebook.py with a second finder over just the open notes, above the whole collection.

    .venv/bin/python examples/notebook_open_finder.py

The idea: with many tabs the strip cuts their labels short, and a search of the collection does
not say which notes are open. The upper finder searches only the open ones; a press there shows
the note. notebook.py stays the comparison. Kept in Desk.pkl beside this file.

The levers: `OPEN_HEIGHT` the upper finder's first height.
"""
import functools

from meltygui import columns, gui, os_window, rows, save
from meltygui.rust import draw_finder

from notebook import NOTES, opened, reader, title

OPEN_HEIGHT = 240.0                 # pixels: the upper finder, until its divider is dragged


@functools.lru_cache(maxsize=1)
def records(open):
    """{id: note} of the open notes: one dict per tuple of IDs, so the finder reads it once."""
    return {key: NOTES[key] for key in open}


@save
class Desk:
    open = ()
    shown = None
    split = []
    stack = []


@gui
def notebook():
    with columns(('browse', 'read'), sizes=Desk.split or (360, None), mins=220, padding=8) as panes:
        desk = Desk.open, Desk.shown
        with panes.cell('browse'):
            with rows(('open', 'all'), sizes=Desk.stack or (OPEN_HEIGHT, None), mins=80, padding=8) as stack:
                with stack.cell('open'):
                    picked, key = draw_finder(Desk.shown, name='open', options=records(Desk.open), label=title)
                    if picked:
                        desk = opened(desk, key)
                with stack.cell('all'):
                    picked, key = draw_finder(Desk.shown, name='all', options=NOTES, label=title)
                    if picked:
                        desk = opened(desk, key)
                Desk.stack = stack.sizes()
        with panes.cell('read'):
            _, desk = reader(desk, name='reader')
        Desk.open, Desk.shown = desk
        Desk.split = panes.sizes()


if __name__ == '__main__':
    os_window(name='Field notes, open finder', min_width=560, min_height=360)(notebook)
