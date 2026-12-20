"""examples/list.py, and the picked record stays in view when the search changes.

    .venv/bin/python examples/list_keep_picked.py

Search "invoice", pick a row far down, then Clear: the list opens at the record picked, among
its neighbours, instead of at the top. ABOVE is how many rows show above it. `Pick` (Pick.pkl beside this file) keeps the search and ID.
"""
from meltygui import imgui, os_window, save
from meltygui.rust import draw_list, draw_search_box
from meltygui.view.common.value_view import box_row

# Levers: how many records, and the few titles they share.
COUNT = 10_000
TITLES = ('Quarterly report', 'Invoice', 'Meeting notes', 'Design review', 'Budget draft',
          'Field survey', 'Purchase order', 'Release checklist')
OWNERS = ('Ana', 'Bo', 'Chen', 'Dara', 'Eli', 'Femi', 'Gus')

RECORDS = {f'R-{n:05d}': (TITLES[n * 7 % len(TITLES)], OWNERS[n % len(OWNERS)],
                          f'2026-{n % 12 + 1:02d}-{n % 28 + 1:02d}') for n in range(COUNT)}
IDS = tuple(RECORDS)        # one object: a new tuple each run would run the list again
ABOVE = 3


def title(id):
    return RECORDS[id][0]


@save
class Pick:
    id = None
    query = ''


class Seen:
    query = ''                  # the search the list last ran with
    view = None                 # its state, from the last frame


def reveal(view, id, query):
    """Before the list runs with a new `query`: scroll it so the row of `id` is ABOVE rows from the top.
    Written after the call, the offset would move the rows declared for the old one out of sight."""
    shown = view.matches.of(IDS, title, query)
    at = next((at for at, row in enumerate(shown) if row[2] == id), None)
    if at is not None:
        view.scroll_offset = (0.0, max(0.0, (at - ABOVE) * box_row()))


@os_window(name='Pick a record', app_id='meltygui-list-keep-picked', width=520, height=640)
def app():
    _, Pick.query = draw_search_box(Pick.query)
    record = RECORDS.get(Pick.id)
    imgui.text(f'{Pick.id}   {record[0]}   {record[1]}, {record[2]}' if record else 'Nothing picked')
    if Seen.view is not None and Pick.query != Seen.query:
        reveal(Seen.view, Pick.id, Pick.query)
    Seen.query = Pick.query
    _, Pick.id, Seen.view = draw_list(Pick.id, options=IDS, label=title, search_text=Pick.query,
                                      return_extras=True)

