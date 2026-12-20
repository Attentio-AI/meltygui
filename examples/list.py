"""Find one record among 10,000 whose titles repeat, and pick it by its ID.

    .venv/bin/python examples/list.py

Type in the search box: the list keeps the records whose title or ID holds the text. Equal
titles are told apart by the ID at the right of each row. The line above the list is the record
picked, with what else it holds. `Pick` (Pick.pkl beside this file) keeps the search and the ID.
"""
from meltygui import imgui, os_window, save
from meltygui.rust import draw_list, draw_search_box

# Levers: how many records, and the few titles they share.
COUNT = 10_000
TITLES = ('Quarterly report', 'Invoice', 'Meeting notes', 'Design review', 'Budget draft',
          'Field survey', 'Purchase order', 'Release checklist')
OWNERS = ('Ana', 'Bo', 'Chen', 'Dara', 'Eli', 'Femi', 'Gus')

RECORDS = {f'R-{n:05d}': (TITLES[n * 7 % len(TITLES)], OWNERS[n % len(OWNERS)],
                          f'2026-{n % 12 + 1:02d}-{n % 28 + 1:02d}') for n in range(COUNT)}
IDS = tuple(RECORDS)        # one object: a new tuple each run would run the list again


def title(id):
    return RECORDS[id][0]


@save
class Pick:
    id = None
    query = ''


@os_window(name='Pick a record', app_id='meltygui-list', width=520, height=640)
def app():
    _, Pick.query = draw_search_box(Pick.query)
    record = RECORDS.get(Pick.id)
    imgui.text(f'{Pick.id}   {record[0]}   {record[1]}, {record[2]}' if record else 'Nothing picked')
    _, Pick.id = draw_list(Pick.id, options=IDS, label=title, search_text=Pick.query)

