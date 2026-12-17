"""Trial beside examples/documents.py: the same notes, with a thumb that shows where the reader is
in a long note (as draw_collection draws one). draw_documents itself is unchanged.

    .venv/bin/python examples/documents_thumb.py
"""
from bisect import bisect_right

from meltygui import gui, imgui, os_window
from meltygui.rust import draw_tabs, draw_text
from meltygui.view.common.choice_view import entries
from meltygui.view.common.dict_view import end
from meltygui.view.common.documents_view import PAD, Pages
from meltygui.view.common.tabs_view import chosen
from meltygui.view.common.value_view import SLATE, look

from documents import OPEN, Desk, content, title

BAR = 8.0                           # the thumb's lane at the right edge


@gui(scroll=True, no_save=('pages',))
def page(input_value: str, pages: Pages, width=0.0, height=0.0, scroll_offset=(0.0, 0.0), event=None):
    event.scrolled()
    wide = max(width - 2.0 * PAD - BAR, 1.0)
    pages.measure(input_value, wide)
    top = scroll_offset[1]
    first = max(bisect_right(pages.tops, top - PAD) - 1, 0)
    last = min(bisect_right(pages.tops, top + height), len(pages.blocks))
    for at in range(first, last):
        draw_text(pages.blocks[at], key=at, left=PAD, top=PAD + pages.tops[at], width=wide, height=None)
    end(None, name='end', left=0.0, top=pages.tops[-1] + PAD, width=1.0, height=PAD)
    reach = pages.tops[-1] + 2.0 * PAD - height
    if reach > 0:                   # drawn by the viewport's body: it stays put while the text scrolls
        size = max(height * height / (reach + height), 24.0)
        at = (height - size) * min(top / reach, 1.0)
        imgui.get_window_draw_list().add_rect_filled(width - BAR + 2, at, width - 2, at + size, look(SLATE).outline, 3.0)
    return False, input_value


def documents(width=None, height=None):
    found = entries(OPEN, title)
    Desk.note = found[max(chosen(found, Desk.note), 0)][1]
    _, Desk.note = draw_tabs(Desk.note, name='tabs', options=OPEN, label=title)
    page(content(Desk.note), key=('page', OPEN.index(Desk.note)), width=1e8, height=1e8)


if __name__ == '__main__':
    os_window(documents, use_cache=False)
