"""A finder over 2000 people, many sharing a name: type to narrow them, press one to select it.

    .venv/bin/python examples/finder.py

The app owns the records (`PEOPLE`) and the selected ID (`Pick.id`, kept in Pick.pkl beside this
file); `draw_finder` (meltygui/view/common/finder_view.py) shows them. Under the pane the selected
record is read back by its ID, so two people named alike are still told apart.
"""
from meltygui import os_window, rows, save
from meltygui.rust import draw_finder, draw_text

# Levers: how many records, and the names they are made from.
COUNT = 2000
FIRST = ('Ada', 'Grace', 'Alan', 'Edsger', 'Barbara', 'Ken', 'Margaret', 'Donald')
LAST = ('Lovelace', 'Hopper', 'Turing', 'Dijkstra', 'Liskov', 'Thompson', 'Hamilton', 'Knuth')
PEOPLE = {1000 + at: {'name': f'{FIRST[at % 8]} {LAST[at * 3 % 8]}', 'team': at % 12} for at in range(COUNT)}


def name(person):
    return person['name']


@save
class Pick:
    id = None


def finder():
    """The window's root: the finder over the selection, which `os_window` hosts under the guard."""
    with rows(('find', 'picked'), fixed=(None, 40), padding=8) as frame:
        with frame.cell('find'):
            picked, Pick.id = draw_finder(Pick.id, options=PEOPLE, label=name, name='people')
        with frame.cell('picked'):
            person = PEOPLE.get(Pick.id)
            if person is None:
                draw_text('Nothing selected', name='picked')
            else:
                draw_text(f"{person['name']}, team {person['team']}, ID {Pick.id}", name='picked')


if __name__ == '__main__':
    # Decorating starts the window when the script's top level ends; here, so an import opens nothing.
    os_window(min_width=320, min_height=240)(finder)
