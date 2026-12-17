"""Pick one of 10,000 records by its ID, where titles repeat: `draw_list` beside the record picked.

    .venv/bin/python examples/list.py

Type in the box to narrow the list (a title, or an ID such as 4217), scroll, press a row. Each
title is shared by 40 records; the dim number at a row's right is its ID, and the pane on the right
shows the record that ID names. The pick and the split are kept in `Pick.pkl` beside this file,
the query with the list's session. To change the data, change `RECORDS`.
"""
from meltygui import columns, os_window, save
from meltygui.rust import draw_any, draw_list

WORDS = ('Invoice', 'Receipt', 'Contract', 'Memo', 'Quote')
RECORDS = {1000 + at: {'title': f'{WORDS[at % 5]} {at % 250:03d}', 'amount': round(at * 3.7 % 900, 2),
                       'owner': ('Ada', 'Grace', 'Linus', 'Barbara')[at % 4]}
           for at in range(10_000)}


def title(record):
    return record['title']


@save
class Pick:
    id = None
    split = []


def records():
    with columns(('list', 'record'), sizes=Pick.split or None, mins=200) as panes:
        with panes.cell('list'):
            picked, Pick.id = draw_list(Pick.id, name='records', options=RECORDS, label=title)
        with panes.cell('record'):
            draw_any({'id': Pick.id, **RECORDS.get(Pick.id, {})}, name='record', editable=False)
        Pick.split[:] = panes.sizes()


if __name__ == '__main__':
    os_window(min_width=480, min_height=240)(records)      # the window opens as this script ends
