"""Find one record among 10,000 whose titles repeat.

    .venv/bin/python examples/list.py

Type in the search box: every word must be in the title or the ID ("amber fox 12").
Press a row, or click the list and use the arrows; the right pane shows the record picked.
Each title is shared by about 150 records, told apart by the ID at the row's right end.
The pick, the search and the split are kept in Pick.pkl beside this file.
"""
from collections import Counter
from dataclasses import dataclass

from meltygui import columns, gui, imgui, os_window, rows, save
from meltygui.rust import draw_any, draw_list, draw_search_box

COUNT = 10_000
SEARCH = 30.0       # the search row, its cell padding included
COLOURS = ('Amber', 'Basalt', 'Cobalt', 'Dune', 'Ember', 'Fern', 'Garnet', 'Heron')
ANIMALS = ('Fox', 'Owl', 'Lynx', 'Wren', 'Orca', 'Hare', 'Ibex', 'Moth')
OWNERS = ('Ada', 'Grace', 'Linus', 'Barbara', 'Ken', 'Margaret', 'Dennis')


@dataclass
class Record:
    id: int
    title: str
    owner: str
    size: int


RECORDS = {n: Record(n, f'{COLOURS[n * 7 % 8]} {ANIMALS[n * 3 % 8 ^ n // 64 % 8]}', OWNERS[n % 7], n * 37 % 1000)
           for n in range(1, COUNT + 1)}
SHARED = Counter(record.title for record in RECORDS.values())


def title(record):
    return record.title


@save
class Pick:
    record = None       # an ID of RECORDS
    query = ''
    split = []


@gui(listen=())
def detail(input_value=None):
    record = RECORDS.get(input_value)
    if record is None:
        return
    imgui.text(f'{SHARED[record.title]} records are titled {record.title}')
    draw_any(record)


@os_window(name='Records', app_id='meltygui-list', width=820, height=560)
def app():
    with columns(('list', 'record'), sizes=Pick.split or (420, None)) as panes:
        with panes.cell('list'):
            with rows(('search', 'list'), fixed=(SEARCH, None)) as stack:
                with stack.cell('search'):
                    _, Pick.query = draw_search_box(Pick.query)
                with stack.cell('list'):
                    _, Pick.record = draw_list(Pick.record, options=RECORDS, label=title, search_text=Pick.query)
        with panes.cell('record'):
            detail(Pick.record)
        Pick.split = panes.sizes()
