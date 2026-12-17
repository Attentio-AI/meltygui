"""Choose one of 10,000 records by its ID: `draw_list` under `draw_search_box` (view/common/list_view.py).

    .venv/bin/python examples/list.py

Titles repeat (eight titles for 10,000 records), so the ID at each row's right end is what tells
them apart. Type in the box to narrow the rows (a title or an ID), press a row or use Up and Down
in the list; the line above it names the record picked. `Pick` is kept in Pick.pkl beside this file.
"""
from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_list, draw_search_box
from meltygui.view.common.value_view import PAD, box_row

# Levers: the records, the room around the panes, the detail line's colour.
TITLES = ('Invoice', 'Meeting notes', 'Draft', 'Receipt', 'Contract', 'Invoice', 'Untitled', 'Report')
OWNERS = ('Ada', 'Grace', 'Edsger', 'Barbara', 'Ken')
RECORDS = {4000 + at: {'title': TITLES[at * 7 % len(TITLES)], 'owner': OWNERS[at % len(OWNERS)]}
           for at in range(10_000)}
SPACE = 8.0
TEXT = (0.92, 0.94, 0.96)


def title(record):
    return record['title']


@save
class Pick:
    """What a first launch starts from; kept between runs in Pick.pkl. No record has ID -1: it is
    "nothing picked", not None, until bug c9d1784b33ea (an edit to a None the caller passes is lost) is fixed."""
    id = -1
    text = ''


@gui(listen=())
def detail(input_value, height=0.0):
    """The picked record, in words."""
    record = RECORDS.get(input_value)
    text = 'Nothing picked'
    if record is not None:
        text = f'#{input_value}  {record["title"]}, by {record["owner"]}'
    imgui.get_window_draw_list().add_text(PAD, (height - imgui.get_text_line_height()) * 0.5, TEXT, text)


def records(width=None, height=None):
    line = box_row()
    top = SPACE
    typed, Pick.text = draw_search_box(Pick.text, name='search', left=SPACE, top=top, width=width - 2.0 * SPACE, height=line)
    top += line + SPACE
    detail(Pick.id, name='detail', left=SPACE, top=top, width=width - 2.0 * SPACE, height=line)
    top += line + SPACE
    picked, Pick.id = draw_list(Pick.id, name='records', options=RECORDS, label=title, search_text=Pick.text,
                                left=SPACE, top=top, width=width - 2.0 * SPACE, height=height - top - SPACE)


if __name__ == '__main__':
    os_window(min_width=320, min_height=240, use_cache=False)(records)
