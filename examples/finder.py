"""Find a customer by name or ID and open their record.

    .venv/bin/python examples/finder.py

Type part of a name ("ada") or an ID ("C-0042"). The count beside the search says how many are
left. Several customers share a name: their IDs, dim at the right of each row, tell them apart.
The app owns the selected ID (`Desk.id`); the finder only returns the one picked. The selection,
the search and the split survive a restart.
"""
from meltygui import columns, os_window, save
from meltygui.rust import draw_finder, draw_text

FIRST = ('Ada', 'Alan', 'Grace', 'Edsger', 'Barbara', 'Donald', 'Frances', 'Ken', 'Margaret', 'Dennis')
LAST = ('Lovelace', 'Turing', 'Hopper', 'Dijkstra', 'Liskov', 'Knuth', 'Allen', 'Thompson', 'Hamilton')
# 2,000 customers over 90 names: about 22 share each name.
CUSTOMERS = {f'C-{n:04}': f'{FIRST[n % 10]} {LAST[n * 7 % 9]}' for n in range(1, 2001)}
IDS = tuple(CUSTOMERS)


def name(id):
    return CUSTOMERS[id]


@save
class Desk:
    id = None
    split = []


@os_window
def finder():
    with columns(('find', 'record'), sizes=Desk.split or None, mins=(200, 160), padding=8) as panes:
        with panes.cell('find'):
            _, Desk.id = draw_finder(Desk.id, options=IDS, label=name)
        with panes.cell('record'):
            if Desk.id in CUSTOMERS:
                draw_text(f'{CUSTOMERS[Desk.id]}\n{Desk.id}', name='record')
            else:
                draw_text('No customer selected', name='none')
        Desk.split[:] = panes.sizes()

