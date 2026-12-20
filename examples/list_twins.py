"""examples/list.py, and a second list of the pick's twins: the records with its title, by owner.

    .venv/bin/python examples/list_twins.py

Pick "Amber Fox" on the left; the lower right lists every Amber Fox with its owner. Press one there
to hop to it, and the left list follows it the next time you search.
"""
from dataclasses import dataclass

from meltygui import columns, gui, imgui, os_window, rows, save
from meltygui.rust import draw_any, draw_list, draw_search_box

COUNT = 10_000
SEARCH = 30.0       # the search row, its cell padding included
RECORD = 150.0      # the record's row above the twins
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
TWINS = {}          # title -> {id: record}: one dict per title, so draw_list sees the same options each run
for n, record in RECORDS.items():
    TWINS.setdefault(record.title, {})[n] = record


def title(record):
    return record.title


def owner(record):
    return f'{record.owner}, size {record.size}'


@save
class Twins:
    record = None
    query = ''
    split = []


@gui(listen=())
def detail(input_value=None):
    record = RECORDS.get(input_value)
    if record is None:
        return
    imgui.text(f'{len(TWINS[record.title])} records are titled {record.title}')
    draw_any(record)


@os_window(name='Records and twins', app_id='meltygui-list-twins', width=820, height=560)
def app():
    record = RECORDS.get(Twins.record)
    with columns(('list', 'record'), sizes=Twins.split or (420, None)) as panes:
        with panes.cell('list'):
            with rows(('search', 'found'), key='finder', fixed=(SEARCH, None)) as stack:
                with stack.cell('search'):
                    _, Twins.query = draw_search_box(Twins.query)
                with stack.cell('found'):
                    _, Twins.record = draw_list(Twins.record, options=RECORDS, label=title, search_text=Twins.query)
        with panes.cell('record'):
            with rows(('fields', 'twins'), key='picked', fixed=(RECORD, None)) as stack:
                with stack.cell('fields'):
                    detail(Twins.record)
                with stack.cell('twins'):
                    if record is not None:
                        _, Twins.record = draw_list(Twins.record, name='twins', options=TWINS[record.title], label=owner)
        Twins.split = panes.sizes()
