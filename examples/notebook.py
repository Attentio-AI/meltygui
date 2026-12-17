"""A notebook for reading a large collection of field notes.

    .venv/bin/python examples/notebook.py

Left: search and browse every note (`draw_search_box` over `draw_list`); a pick opens it. Right: the
open notes as tabs over the selected one's text (`draw_documents`). Close shuts the selected note and
keeps the rest; Find loads the selected note into the search, so after any other search its row is
back in the list, lit. Titles repeat on purpose: rows and tabs are told apart by the note's number.

What is kept between runs is `Notebook` (Notebook.pkl beside this file): the open notes, the
selected one, the search and the split. The search is the app's, not the finder's: `draw_finder`
keeps its own query and a `query=` passed once lasts one run, so Find could not set it.
Levers: COUNT and SEED shape the sample, BAR the toolbar's and search's height, LINE the count's,
SPLIT the first split.
"""
import random

from meltygui import columns, gui, imgui, os_window, rows, save
from meltygui.rust import draw_button, draw_documents, draw_list, draw_search_box, draw_text
from meltygui.view.common.finder_view import count

COUNT = 3000                    # notes in the sample
SEED = 7                        # another seed, another collection
BAR = 40.0                      # height of the toolbar over the open notes and of the search
LINE = 26.0                     # height of the count under the search
DIM = (0.6, 0.64, 0.7)
SPLIT = (420.0, None)           # the browse pane's first width
EMPTY = 'No open notes'

TITLES = ('Heron count', 'Creek survey', 'Moth trap', 'Owl pellets', 'Frost line', 'Lichen plot',
          'Tide pools', 'Bat detector', 'Beaver dam', 'Fern transect', 'Snow tracks', 'Dawn chorus')
PLACES = ('North marsh', 'Cedar ridge', 'Mill creek', 'Old orchard', 'Gravel bar', 'East meadow',
          'Pine hollow', 'Salt flats')
WORDS = ('wind', 'light', 'mud', 'reeds', 'tracks', 'water', 'calls', 'cloud', 'cold', 'shade',
         'moss', 'feathers', 'rain', 'stones', 'birch', 'sedge', 'nests', 'scat', 'bank', 'fog')


def sample():
    """COUNT notes as (record, ...): a title from TITLES, so each title is shared by hundreds."""
    pick = random.Random(SEED)
    notes = []
    for at in range(COUNT):
        title = pick.choice(TITLES)
        place = pick.choice(PLACES)
        date = f'2026-{pick.randint(1, 12):02d}-{pick.randint(1, 28):02d}'
        lines = [f'{title}, {place}, {date}', '']
        for _ in range(pick.randint(3, 30)):
            lines.append(' '.join(pick.choice(WORDS) for _ in range(pick.randint(12, 60))).capitalize() + '.')
            lines.append('')
        notes.append({'title': title, 'place': place, 'date': date, 'body': '\n'.join(lines)})
    return tuple(notes)


NOTES = sample()                # the note's number is its position


def entry(note):
    """A row of the list: what the search matches."""
    return f"{note['title']}, {note['place']}, {note['date']}"


def listed(opened):
    """The list's label for the open notes `opened`: `entry` here, a lever for variants
    (notebook_marked.py marks the open ones)."""
    return entry


def tab(at):
    return f"{NOTES[at]['title']} ({at})"


def text(at):
    return NOTES[at]['body']


@save
class Notebook:
    """The open notes (a tuple, replaced when it changes: the tabs take it as their options), the
    selected one, the search and the split."""
    open = ()
    current = None
    query = ''
    split = None


def show(at):
    """Open the note `at` if it is not, and select it."""
    if at not in Notebook.open:
        Notebook.open = Notebook.open + (at,)
    Notebook.current = at


def close():
    """Close the selected note; its right neighbour, else its left one, is selected."""
    shut = Notebook.open.index(Notebook.current)
    Notebook.open = Notebook.open[:shut] + Notebook.open[shut + 1:]
    Notebook.current = Notebook.open[min(shut, len(Notebook.open) - 1)] if Notebook.open else None


@gui(height=None)
def toolbar(input_value: str):
    """Close and Find on one line. Returns (True, 'close' or 'find') in the run one is pressed.
    A view of its own: each view placed in a layout cell starts at the cell's corner."""
    closed, _ = draw_button('Close', name='close', width=None)
    imgui.same_line(spacing=4.0)
    found, _ = draw_button('Find', name='find', width=None)
    action = input_value
    if closed:
        action = 'close'
    if found:
        action = 'find'
    return action != input_value, action


def notebook():
    """The window's root: browse on the left, read on the right. Becomes the window under the main guard."""
    with columns(('browse', 'read'), sizes=Notebook.split or SPLIT, mins=(220.0, 240.0), padding=2.0) as panes:
        # The reading side first: a Find pressed here reaches the search in the same run.
        with panes.cell('read'):
            with rows(('tools', 'page'), fixed=(BAR, None), padding=4.0, key='side') as side:
                with side.cell('tools'):
                    if Notebook.current is not None:
                        pressed, action = toolbar('', name='toolbar')
                        if pressed and action == 'find':
                            Notebook.query = entry(NOTES[Notebook.current])
                        if pressed and action == 'close':
                            close()
                with side.cell('page'):
                    if Notebook.open:
                        _, Notebook.current = draw_documents(Notebook.current, name='documents',
                                                             options=Notebook.open, label=tab, content=text)
                    else:
                        draw_text(EMPTY, name='empty', color=DIM)
        with panes.cell('browse'):
            with rows(('search', 'count', 'list'), fixed=(BAR, LINE, None), padding=4.0, key='shelf') as shelf:
                with shelf.cell('search'):
                    _, Notebook.query = draw_search_box(Notebook.query, name='search')
                with shelf.cell('list'):
                    picked, at, found = draw_list(Notebook.current, name='list', options=NOTES, label=listed(Notebook.open),
                                                  search_text=Notebook.query, return_extras=True)
                    if picked:
                        show(at)
                with shelf.cell('count'):
                    draw_text(count(len(found.matches.rows), len(NOTES)), name='count', color=DIM)
        split = panes.sizes()
        if split != Notebook.split:
            Notebook.split = split


if __name__ == '__main__':
    os_window(notebook, min_width=480, min_height=240)
