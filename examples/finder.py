"""Find a person among 5,000 and see their record: draw_finder beside draw_any.

    .venv/bin/python examples/finder.py

Type `ana` and watch the count. Several people share a name, so their IDs show at the right
of the row; pick one and the record on the right says which. After a press the arrows move the
pick. The pick is kept in Pick.pkl beside this file, the query and the scroll with the window.
"""
import random

from meltygui import columns, os_window, save
from meltygui.rust import draw_any, draw_finder

FIRST = ('Ana', 'Ben', 'Chloe', 'Dmitri', 'Eun-ji', 'Farah', 'Gus', 'Hana', 'Ivo', 'June', 'Kofi', 'Lena')
LAST = ('Silva', 'Okafor', 'Novak', 'Tanaka', 'Haddad', 'Berg', 'Moreau', 'Kowalski')
CITIES = ('Lisbon', 'Lagos', 'Prague', 'Osaka', 'Beirut', 'Oslo', 'Lyon', 'Krakow')
draw = random.Random(7)
PEOPLE = {f'p{n:04}': {'name': f'{draw.choice(FIRST)} {draw.choice(LAST)}', 'city': draw.choice(CITIES),
                       'born': draw.randint(1940, 2010)} for n in range(5000)}


def name(person):
    return person['name']


@save
class Pick:
    id = None


@os_window(name='Finder', app_id='meltygui-finder', width=760, height=560)
def finder(split: list):
    with columns(('find', 'record'), sizes=split or (360, None)) as panes:
        with panes.cell('find'):
            _, Pick.id = draw_finder(Pick.id, options=PEOPLE, label=name)
        with panes.cell('record'):
            draw_any(PEOPLE.get(Pick.id, {}), name='record')
        split[:] = panes.sizes()
