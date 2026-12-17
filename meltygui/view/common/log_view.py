"""A log to read: many lines of event history, searched and paged, each entry opened in full.

    changed, _ = draw_log(Events.lines, name='events')                  # the caller's tuple of str
    Events.lines = Events.lines + ('saved model.pt',)                    # appending is passing a new tuple

The parts, top to bottom: `draw_search_box` (search_box_view.py) filters the entries that contain its
text in any case; `draw_pager` (pager_view.py) moves among pages of `page_size` matches, oldest
first; `entries` lists the page. An entry shows its first line cut to the width, with MORE where
there is more; a press opens it, wrapped in full, and a second press closes it.

The last page follows the log: while it is the page shown, appended entries come into it and a
new page is taken as it fills. Any other page stays where it is. The query, the page and the open
entries are the view's own (`Reading`), kept with the session.

The levers: MORE, COUNT and the sizes below; colours are value_view.py's `look(SLATE)`.
"""
import meltygui_imgui as imgui

from meltygui.core.conversion.dict_conversion import DictConversion
from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.pager_view import draw_pager
from meltygui.view.common.search_box_view import draw_search_box
from meltygui.view.common.value_view import PAD, SLATE, look, row

MORE = '...'                    # after an entry that is longer than its row
COUNT = '{} of {}'              # matches, then entries, right of the pager
GAP = 4.0                       # between the search box, the pager and the list
LEAD = 3.0                      # above and below the text of an entry
RULE = 0.5                      # how much of the line colour the divider under each entry gets


class Reading(DictConversion):
    """What one log view keeps: the query, the page (0 follows the last one) and the indices of
    the open entries."""

    def __init__(self):
        super().__init__()
        self.query = ''
        self.page = 0
        self.opened = []


def matches(log, query):
    """The indices of the entries that contain `query`, in any case."""
    if not query:
        return range(len(log))
    needle = query.casefold()
    return [at for at, text in enumerate(log) if needle in text.casefold()]


def tall(text, opened, room):
    """Height of an entry: one line, or its text wrapped at `room` when open."""
    if opened:
        return imgui.calc_text_size(text, wrap_width=room).y + 2.0 * LEAD
    return imgui.get_text_line_height() + 2.0 * LEAD


@gui(cursor=mouse_cursor.HAND)
def entry(input_value: tuple, gutter=0.0, width=0.0, height=0.0, event=None):
    """One entry, `(number, text, opened)`. A press returns it flipped."""
    number, text, opened = input_value
    pressed = event.left_mouse_down()
    table = look(SLATE)
    draw_list = imgui.get_window_draw_list()
    if event.is_hovered():
        draw_list.add_rect_filled(0.0, 0.0, width, height, table.field)
    draw_list.add_text(PAD, LEAD, table.dim, str(number))
    if opened:
        imgui.set_cursor_pos((gutter, LEAD))
        imgui.push_text_wrap_pos(width - PAD)
        imgui.push_style_color(imgui.COLOR_TEXT, *table.text)
        imgui.text_wrapped(text)
        imgui.pop_style_color(1)
        imgui.pop_text_wrap_pos()
    else:
        first = text.split('\n', 1)[0]
        room = width - gutter - PAD
        cut = first != text or imgui.calc_text_size(first).x > room
        if cut:
            room -= imgui.calc_text_size(MORE).x + PAD
            draw_list.add_text(width - PAD - imgui.calc_text_size(MORE).x, LEAD, table.dim, MORE)
        draw_list.push_clip_rect(gutter, 0.0, gutter + max(room, 0.0), height, True)
        draw_list.add_text(gutter, LEAD, table.text, first)
        draw_list.pop_clip_rect()
    line = table.outline
    draw_list.add_line(0.0, height - 0.5, width, height - 0.5, (line[0], line[1], line[2], RULE))
    if pressed:
        return True, (number, text, not opened)
    return False, input_value


@gui(scroll=True)
def entries(input_value: tuple, gutter=0.0, width=0.0, height=0.0):
    """A page of entries, `(number, text, opened)` each, one under the other. Returns the page with
    the pressed entry flipped."""
    page = list(input_value)
    changed = False
    top = 0.0
    room = width - gutter - PAD
    for at, item in enumerate(page):
        step = tall(item[1], item[2], room)
        flipped, page[at] = entry(item, key=item[0], gutter=gutter, left=0.0, top=top, width=width, height=step)
        if flipped:
            changed = True
        top += step
    if changed:
        return True, tuple(page)
    return False, input_value


@gui
def draw_log(input_value: tuple, page_size=20, reading: Reading = None, width=0.0, height=0.0):
    """Search, page through and open the entries of `input_value`, a tuple of str. Never edits it.
    Width and height fill by default."""
    line = row()
    typed, query = draw_search_box(reading.query, name='search', left=0.0, top=0.0, width=width, height=line)
    if typed:
        reading.query = query
        reading.page = 0
    found = matches(input_value, reading.query)
    size = max(int(page_size), 1)
    total = max(-(-len(found) // size), 1)
    shown = total
    if 0 < reading.page < total:
        shown = reading.page
    moved, picked = draw_pager(shown, total=total, name='page', left=0.0, top=line + GAP, width=None, height=line)
    if moved:
        shown = picked
        reading.page = picked
        if picked == total:
            reading.page = 0
    count = COUNT.format(len(found), len(input_value))
    count_x = width - imgui.calc_text_size(count).x - PAD
    imgui.get_window_draw_list().add_text(count_x, line + GAP + LEAD, look(SLATE).dim, count)
    # The page as (number, text, opened); its own key gives each page its own scroll.
    opened = set(reading.opened)
    first = (shown - 1) * size
    page = tuple((at + 1, str(input_value[at]), at in opened) for at in found[first:first + size])
    gutter = imgui.calc_text_size(str(len(input_value))).x + 2.0 * PAD
    top = 2.0 * (line + GAP)
    flipped, after = entries(page, key=shown, gutter=gutter, left=0.0, top=top, width=width, height=max(height - top, 1.0))
    if flipped:
        for before, now in zip(page, after):
            if now[2]:
                opened.add(now[0] - 1)
            else:
                opened.discard(now[0] - 1)
        reading.opened = sorted(opened)
