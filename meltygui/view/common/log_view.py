"""A log: many lines of event history, searched and read a page at a time.

    draw_log(Events.lines)                          # the caller appends: Events.lines += (line,)
    draw_log(lines, page_size=50, key=pane)

Above the page: the pager, then the search box. Typing filters to the entries that contain the
text (any case) and the pager moves among pages of those. An entry shows its first line; a click
opens it in full, wrapped, and a second click closes it. The log starts on the last page and
stays on it while lines arrive; any other page holds still. Search, page and the open entries
are kept. Read only: returns nothing.

Appending scans only the new lines (`Found`). The levers are the constants below; the colours and
sizes are the value views' (value_view.py).
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.pager_view import draw_pager
from meltygui.view.common.search_box_view import draw_search_box
from meltygui.view.common.value_view import LEAD, PAD, SLATE, look, row

MORE = ' …'                 # after an entry cut to its first line
PEEK = 400                       # characters of a closed entry that are measured and drawn
OPEN = .35                       # opacity of an open entry's background
GAP = 4.                         # space between the controls and the page


class Found:
    """Indices of the entries in `lines` that contain `query`. `update` scans only what was
    appended since the last call, so a growing log costs its new lines."""

    def __init__(self):
        self.lines, self.query, self.hits = (), None, []

    def update(self, lines, query):
        needle, old = query.lower(), self.lines
        start = len(old)
        # An append keeps the old tuple's first and last line objects: checked by identity, not compared.
        if needle != self.query or start > len(lines) or start and (lines[0] is not old[0] or lines[start - 1] is not old[-1]):
            self.hits, start = [], 0
        if needle:
            self.hits += [at for at in range(start, len(lines)) if needle in lines[at].lower()]
        else:
            self.hits += range(start, len(lines))
        self.lines, self.query = lines, needle
        return self.hits


@gui(height=None, cursor=mouse_cursor.HAND)
def entry(input_value: str, number=0, gutter=0., open=False, width=0., event=None):
    """One entry: its number, then its first line, or all of it wrapped when open. Returns the click."""
    clicked = event.left_mouse_clicked()
    table = look(SLATE)
    draw_list = imgui.get_window_draw_list()
    line = row()
    y = (line - imgui.get_text_line_height()) * .5
    room = max(width - gutter - PAD, 1.)
    if open:
        reach = width
        event.reach(0., 0., reach, 1e8)
        tall = imgui.calc_text_size(input_value, False, room).y + 2. * y
        draw_list.add_rect_filled(0., 0., width, tall, (*table.select[:3], OPEN), 4.)
        imgui.set_cursor_pos((gutter, y))
        imgui.push_text_wrap_pos(gutter + room)
        imgui.text_wrapped(input_value)
        imgui.pop_text_wrap_pos()
        imgui.set_cursor_pos((0., tall))
    else:
        tall = line
        first = input_value[:PEEK].split('\n', 1)[0]
        text = fit(first, room, first != input_value)
        draw_list.add_text(gutter, y, table.text, text)
        # Only the text takes the click: a left drag beside it moves the window.
        reach = min(gutter + imgui.calc_text_size(text).x + PAD, width)
        event.reach(0., 0., reach, tall)
    imgui.dummy(width, 0. if open else tall)
    if event.is_hovered():
        draw_list.add_rect(.5, .5, reach - .5, tall - .5, table.outline, 4.)
    draw_list.add_text(gutter - PAD - imgui.calc_text_size(str(number)).x, y, table.dim, str(number))
    return clicked, input_value


def fit(text, room, cut):
    """`text`, shortened with MORE to fit `room` pixels. `cut`: it is already short of the entry."""
    if not cut and imgui.calc_text_size(text).x <= room:
        return text
    low, high = 0, len(text)
    while low < high:
        middle = (low + high + 1) // 2
        if imgui.calc_text_size(text[:middle] + MORE).x <= room:
            low = middle
        else:
            high = middle - 1
    return text[:low] + MORE


@gui(scroll=True)
def page(input_value: tuple, hits=(), start=0, size=0, opened=(), width=0.):
    """The entries at `hits[start:start + size]`. Returns (True, index) for the one clicked."""
    gutter = imgui.calc_text_size(str(len(input_value))).x + 2. * PAD
    picked = None
    for at in hits[start:start + size]:
        clicked, _ = entry(input_value[at], key=at, number=at + 1, gutter=gutter, open=at in opened, width=width)
        if clicked:
            picked = at
    return picked is not None, picked


@gui(no_save=('found',))
def draw_log(input_value: tuple = (), page_size=20, query='', number=0, opened=(), found: Found = None,
             draw_state=None):
    """A searchable, paged log of the lines in `input_value`, `page_size` to a page. Read only:
    returns nothing. Click an entry to read it in full."""
    if found is None:
        found = draw_state.found = Found()
    size = max(int(page_size), 1)
    last = max(-(-len(found.hits) // size), 1)
    # 0: never paged, start at the end. A fresh `found` (a restart) knows no last page yet.
    following = number == 0 or (found.query is not None and number == last)
    hits = found.update(input_value, query)
    pages = max(-(-len(hits) // size), 1)
    if following:
        number = pages
    _, number = draw_pager(number, total=pages, name='pager')
    imgui.same_line()
    typed, typing = draw_search_box(query, name='search')
    if typed:
        draw_state.query = typing
        hits = found.update(input_value, typing)
        number = max(-(-len(hits) // size), 1)
    if number != draw_state.number:
        draw_state.number = number
    imgui.dummy(0., GAP)
    clicked, at = page(input_value, name='page', hits=hits, start=(number - 1) * size, size=size, opened=opened)
    if clicked:
        draw_state.opened = tuple(sorted(set(opened) ^ {at}))
