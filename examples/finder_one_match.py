"""Experiment beside finder.py: typing that leaves one record selects it.

    .venv/bin/python examples/finder_one_match.py

Type a whole ID ("c-0123") or a name and ID together and the record opens without a click.
Typing only narrows, so once one record is left, further letters keep it or show none; Backspace
widens the list again and leaves the selection alone. A press on a row still picks as before.
`finder` is draw_finder's body with the one rule added (marked); finder.py keeps the original.
"""
from meltygui import columns, gui, imgui, os_window, save
from meltygui.rust import draw_list, draw_search_box, draw_text
from meltygui.view.common.finder_view import GAP, Search, tally
from meltygui.view.common.list_view import Matches
from meltygui.view.common.value_view import PAD, box_row

FIRST = ('Ada', 'Alan', 'Grace', 'Edsger', 'Barbara', 'Donald', 'Frances', 'Ken', 'Margaret', 'Dennis')
LAST = ('Lovelace', 'Turing', 'Hopper', 'Dijkstra', 'Liskov', 'Knuth', 'Allen', 'Thompson', 'Hamilton')
CUSTOMERS = {f'C-{n:04}': f'{FIRST[n % 10]} {LAST[n * 7 % 9]}' for n in range(1, 2001)}
IDS = tuple(CUSTOMERS)


def name(id):
    return CUSTOMERS[id]


@save
class Desk:
    id = None
    split = []


@gui(no_save=('matches',))
def finder(input_value: object = None, options=(), label=str, search: Search = None, matches: Matches = None,
           width=0.0):
    total = len(options)
    room = imgui.core._box_text(f'{total} of {total}').x + PAD
    typed, search.query = draw_search_box(search.query, name='search', width=max(0.0, width - room - GAP))
    shown = matches.of(options, label, search.query)
    imgui.same_line(spacing=GAP)
    tally(f'{len(shown)} of {total}', name='count', width=room, height=box_row())
    imgui.dummy(0.0, GAP)
    changed, value = draw_list(input_value, name='list', options=options, label=label, search_text=search.query)
    if typed and len(shown) == 1 and shown[0][2] != value:      # the rule: one left, picked
        changed, value = True, shown[0][2]
    return changed, value


@os_window
def finder_one_match():
    with columns(('find', 'record'), sizes=Desk.split or None, mins=(200, 160), padding=8) as panes:
        with panes.cell('find'):
            _, Desk.id = finder(Desk.id, options=IDS, label=name)
        with panes.cell('record'):
            if Desk.id in CUSTOMERS:
                draw_text(f'{CUSTOMERS[Desk.id]}\n{Desk.id}', name='record')
            else:
                draw_text('No customer selected', name='none')
        Desk.split[:] = panes.sizes()
