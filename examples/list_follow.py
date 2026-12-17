"""examples/list.py, and the pick stays in sight while the search changes.

    .venv/bin/python examples/list_follow.py

Pick a record, then type or clear the search: the list scrolls so the picked row sits a third of
the way down, if the search lets it through. examples/list.py is the same demo without this, to
compare. Done by the caller alone: it writes the list's `scroll_offset` through `return_extras`.
"""
from meltygui import os_window
from meltygui.rust import draw_list, draw_search_box
from meltygui.view.common.list_view import Matches
from meltygui.view.common.value_view import box_row

from list import RECORDS, SPACE, Pick, detail, title

HOLD = 1.0 / 3.0                # where in the list's height the followed row is put


def records(width=None, height=None):
    line = box_row()
    top = SPACE
    typed, Pick.text = draw_search_box(Pick.text, name='search', left=SPACE, top=top, width=width - 2.0 * SPACE, height=line)
    top += line + SPACE
    detail(Pick.id, name='detail', left=SPACE, top=top, width=width - 2.0 * SPACE, height=line)
    top += line + SPACE
    tall = height - top - SPACE
    picked, Pick.id, state = draw_list(Pick.id, name='records', options=RECORDS, label=title, search_text=Pick.text,
                                       left=SPACE, top=top, width=width - 2.0 * SPACE, height=tall, return_extras=True)
    if typed:
        at = Matches(RECORDS, title, Pick.text).where.get(Pick.id)
        if at is not None:
            state.scroll_offset = (0.0, max(at * line - tall * HOLD, 0.0))


if __name__ == '__main__':
    os_window(min_width=320, min_height=240, use_cache=False)(records)
