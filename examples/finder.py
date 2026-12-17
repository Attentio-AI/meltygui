"""draw_finder: find one of 2,000 people by name, with repeated names told apart by ID.

    .venv/bin/python examples/finder.py

Type in the search: the count and the rows follow each key. Press a row or use Up and Down in the
list to choose; the chosen record shows at the top. `Pick.id` is kept in Pick.pkl beside this file.
"""
from meltygui import os_window, save
from meltygui.rust import draw_finder, draw_text

FIRST = ('Ada', 'Grace', 'Alan', 'Edsger', 'Barbara', 'Ken', 'Margaret', 'Linus', 'Donald', 'Frances')
LAST = ('Lovelace', 'Hopper', 'Turing', 'Dijkstra', 'Liskov', 'Thompson', 'Hamilton', 'Knuth', 'Allen')
# {id: record}: 2,000 people, so every name repeats about 22 times.
PEOPLE = {1000 + at: {'name': f'{FIRST[at % 10]} {LAST[at * 7 % 9]}', 'team': at % 12}
          for at in range(2000)}


def name(person):
    return person['name']


@save
class Pick:
    id = None


def finder():
    person = PEOPLE.get(Pick.id)
    draw_text(f"{person['name']}, team {person['team']} (ID {Pick.id})" if person else 'Nothing chosen',
              name='chosen')
    _, Pick.id = draw_finder(Pick.id, options=PEOPLE, label=name)


if __name__ == '__main__':
    os_window(min_width=280, min_height=200)(finder)
