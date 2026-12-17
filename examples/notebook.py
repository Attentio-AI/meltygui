"""A notebook of field notes: search them on the left, read the ones you opened on the right.

    .venv/bin/python examples/notebook.py

Press a note in the finder to open it as a tab; it stays open while you search for others.
Close drops the note shown and shows its neighbour. A tab's label ends with the note's ID, and the
finder searches IDs as well as titles, so typing a tab's ID finds that note again after any search.
Many notes share a title ('Tide pools at dawn' and so on): they are told apart by their IDs.

What is kept between runs (`Notebook`, Notebook.pkl beside this file): the open notes, the one
shown and the split. Try it on a copy in a folder of its own so the pickle lands there.

The levers: `COUNT` how many notes, `PLACES` / `SUBJECTS` the titles, `tab` a tab's label, `text` a note's body.
"""
import functools
import random

from meltygui import columns, gui, imgui, os_window, save
from meltygui.rust import draw_button, draw_documents, draw_finder

GAP = 6.0                           # pixels between Close and the tabs
COUNT = 20_000                      # notes in the sample collection
SUBJECTS = ('Tide pools', 'Lichen survey', 'Bird count', 'Soil core', 'Night moths', 'Stream gauge',
            'Fox tracks', 'Fern spores', 'Weather log', 'Beetle trap')
PLACES = ('at dawn', 'north ridge', 'east marsh', 'old quarry', 'river bend')
WORDS = ('the', 'wind', 'low', 'tide', 'moss', 'damp', 'cold', 'clear', 'south', 'banks', 'grey', 'heron',
         'counted', 'two', 'seven', 'near', 'pines', 'sample', 'jar', 'labelled', 'trail', 'mud', 'rain')


def sample(count=COUNT, seed=7):
    """{id: {'title'}}: field notes with IDs from 1000, titles drawn with repeats. The text is `text(id)`."""
    rng = random.Random(seed)
    return {1000 + at: {'title': f'{rng.choice(SUBJECTS)} {rng.choice(PLACES)}'} for at in range(count)}


NOTES = sample()


def title(note):
    return note['title']


def tab(key):
    return f'{NOTES[key]["title"]}  {key}'


@functools.cache
def text(key):
    """A note's text, made from its ID the first time it is read: the same on every run."""
    rng = random.Random(key)
    lines = [' '.join(rng.choice(WORDS) for _ in range(rng.randint(6, 14))).capitalize() + '.'
             for _ in range(rng.randint(8, 60))]
    return f'{NOTES[key]["title"]}\n\n' + '\n'.join(lines)


@save
class Notebook:
    """The open notes as a tuple of IDs in tab order (a new tuple only when one opens or closes),
    the one shown, and the split between the panes."""
    open = ()
    shown = None
    split = []


def opened(desk, key):
    """(open, shown) with `key` shown, its tab added after the others when it was not open."""
    open, _ = desk
    return (open if key in open else (*open, key)), key


def closed(desk):
    """(open, shown) without the note shown; its right neighbour, else its left one, is shown next."""
    open, shown = desk
    if shown not in open:
        return desk
    at = open.index(shown)
    open = open[:at] + open[at + 1:]
    return open, (open[min(at, len(open) - 1)] if open else None)


@gui
def reader(input_value: tuple = ((), None), width=0.0, height=0.0):
    """The open notes, `(ids, shown)`: Close over their tabs. Returns (True, (ids, shown)) when one
    is closed or another tab is picked."""
    desk = input_value
    if not desk[0]:
        return False, desk
    if draw_button('Close', name='close', width=None)[0]:
        desk = closed(desk)
    open, shown = desk
    if open:
        top = imgui.get_cursor_pos_y() + GAP
        _, shown = draw_documents(shown, name='notes', options=open, label=tab, content=text, top=top,
                                  height=height - top)
    return (open, shown) != input_value, (open, shown)


@gui
def notebook():
    """The finder and the open notes side by side, over `Notebook`."""
    with columns(('browse', 'read'), sizes=Notebook.split or (360, None), mins=220, padding=8) as panes:
        desk = Notebook.open, Notebook.shown
        with panes.cell('browse'):
            picked, key = draw_finder(Notebook.shown, name='finder', options=NOTES, label=title)
            if picked:
                desk = opened(desk, key)
        with panes.cell('read'):
            _, desk = reader(desk, name='reader')
        Notebook.open, Notebook.shown = desk
        Notebook.split = panes.sizes()


if __name__ == '__main__':
    os_window(name='Field notes', min_width=560, min_height=320)(notebook)
