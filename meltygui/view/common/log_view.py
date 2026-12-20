"""Event history to read: search it, page through the matches, click an entry to read it in full.

    draw_log(Events.lines)                          # a tuple of strings, newest last
    Events.lines += (f'{now} saved',)               # append: pass the longer tuple next frame

The search keeps the entries that contain it, ignoring case. Pages hold `page_size` matches and
start on the newest page, which follows new entries until another page is picked. A click opens
or closes an entry; an open one wraps in full. Query, page and open entries persist.
Levers: `GUTTER` for the room after the entry number, `HOVER` for the row under the pointer.
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.pager_view import draw_pager
from meltygui.view.common.search_box_view import draw_search_box
from meltygui.view.common.text_view import draw_text
from meltygui.view.common.value_view import PAD, SLATE, look, row

GUTTER = 12.                    # between the entry number and its text
HOVER = (1., 1., 1., .025)       # over the row under the pointer
MORE = '  …'               # after a closed entry that has more to read


class Found:
    """The matches of `query` in `lines`, searched again only past the lines it already read."""
    def __init__(self):
        self.lines, self.query, self.hits = (), None, []

    def matches(self, lines, query):
        start = len(self.lines)
        if query != self.query or start > len(lines) or lines[:start] != self.lines:
            start, self.hits = 0, []
        needle = query.casefold()
        self.hits += [at for at in range(start, len(lines)) if needle in lines[at].casefold()]
        self.lines, self.query = lines, query
        return self.hits


@gui(cursor=mouse_cursor.HAND, height=None)
def entry(input_value: str, number=0, digits=1., opened=False, width=0., event=None):
    """One entry: its number, then its first line, or all of it wrapped when `opened`.
    Returns (True, opened) when a click flips it."""
    clicked = event.left_mouse_clicked()
    table = look(SLATE)
    gutter = digits + GUTTER
    pitch = row()
    lead = (pitch - imgui.get_text_line_height()) * .5
    draw_list = imgui.get_window_draw_list()
    draw_list.add_text(digits - imgui.calc_text_size(str(number)).x, lead, table.dim, str(number))
    if opened:
        imgui.dummy(0., lead)
        imgui.dummy(gutter, 0.)
        imgui.same_line(gutter)
        draw_text(input_value, width=width - gutter)
        imgui.dummy(0., lead)
    else:
        imgui.dummy(width, pitch)
        first = input_value.split('\n', 1)[0]
        across, more = imgui.calc_text_size(first).x, imgui.calc_text_size(MORE).x
        whole = first == input_value and across <= width - gutter - PAD
        right = width - PAD - (0. if whole else more)
        draw_list.push_clip_rect(gutter, 0., right, pitch, True)
        draw_list.add_text(gutter, lead, table.text, first)
        draw_list.pop_clip_rect()
        if not whole:
            draw_list.add_text(min(gutter + across, right), lead, table.dim, MORE)
    if event.is_hovered():
        draw_list.add_rect_filled(0., 0., width, imgui.get_cursor_pos_y(), HOVER, 3.)
    return clicked, opened != clicked


@gui(scroll=True)
def page(input_value: tuple, lines=(), shown=(), width=0.):
    """The entries of `lines` numbered in `shown`, oldest first. `input_value` holds the numbers
    of the open ones; a click opens or closes one."""
    digits = imgui.calc_text_size(str(len(lines))).x
    value = input_value
    for at in shown:
        flipped, opened = entry(lines[at], key=at, number=at + 1, digits=digits, opened=at in value,
                                width=width - PAD)
        if flipped:
            value = value + (at,) if opened else tuple(n for n in value if n != at)
    return value != input_value, value


def last(hits, size):
    return max(-(-len(hits) // size), 1)


@gui(no_save=('found',))
def draw_log(input_value: tuple, page_size=20, query='', at=0, opened=(), found=None, draw_state=None):
    """Read a tuple of strings: search it, page through the matches, click an entry to read it in full."""
    if found is None:
        found = draw_state.found = Found()
    size = max(int(page_size), 1)
    pages = last(found.matches(input_value, query), size)
    turned, picked = draw_pager(at or pages, total=pages)
    imgui.same_line()
    searched, query = draw_search_box(query)
    if searched:
        draw_state.query, draw_state.at = query, 0          # 0: the last page, which follows new entries
    elif turned:
        draw_state.at = 0 if picked == pages else picked
    hits = found.matches(input_value, query)
    shown = last(hits, size) if searched else picked
    flipped, opened = page(opened, lines=input_value, shown=hits[(shown - 1) * size:shown * size], key=(shown, query))
    if flipped:
        draw_state.opened = opened
