"""An idea beside examples/log.py: the search text marked in each closed entry, so a page of matches
shows where each one matched.

    .venv/bin/python examples/log_highlight.py

A fixed history of 5000 events in the style of log.py. Type a word that is not at the start of the
lines (`font`, `took 1`) and the matches light up. `marked` is `entry` of
meltygui/view/common/log_view.py with the marks; the page and the log are that file's, calling it.
"""
import random

import meltygui_imgui as imgui

from meltygui import gui, os_window
from meltygui.core.input import mouse_cursor
from meltygui.view.common import log_view
from meltygui.view.common.log_view import Found, fit
from meltygui.view.common.pager_view import draw_pager
from meltygui.view.common.search_box_view import draw_search_box
from meltygui.view.common.value_view import PAD, SLATE, look, row

WORDS = ('render', 'upload', 'cache', 'resize', 'save', 'load', 'click', 'scroll', 'font', 'shader')
PICK = random.Random(0)
LINES = tuple(f'{PICK.choice(("info", "warn", "error"))} {PICK.choice(WORDS)} {PICK.choice(WORDS)} took '
              f'{PICK.randint(1, 900)} us' for _ in range(5000))
MARK = (1.2, .9, .2, .25)        # behind a match: above white on an HDR display


@gui(height=None, cursor=mouse_cursor.HAND)
def marked(input_value: str, number=0, gutter=0., open=False, query='', width=0., event=None):
    """`entry` with every match of `query` in a closed entry's line marked."""
    if open:
        return log_view.entry(input_value, name='open', number=number, gutter=gutter, open=True, width=width)
    clicked = event.left_mouse_clicked()
    table = look(SLATE)
    draw_list = imgui.get_window_draw_list()
    line = row()
    y = (line - imgui.get_text_line_height()) * .5
    first = input_value[:log_view.PEEK].split('\n', 1)[0]
    text = fit(first, max(width - gutter - PAD, 1.), first != input_value)
    needle, lower = query.lower(), text.lower()
    at = lower.find(needle) if needle else -1
    while at >= 0:
        left = gutter + imgui.calc_text_size(text[:at]).x
        draw_list.add_rect_filled(left, y, left + imgui.calc_text_size(text[at:at + len(needle)]).x,
                                  line - y, MARK, 2.)
        at = lower.find(needle, at + len(needle))
    draw_list.add_text(gutter, y, table.text, text)
    reach = min(gutter + imgui.calc_text_size(text).x + PAD, width)
    event.reach(0., 0., reach, line)
    imgui.dummy(width, line)
    if event.is_hovered():
        draw_list.add_rect(.5, .5, reach - .5, line - .5, table.outline, 4.)
    draw_list.add_text(gutter - PAD - imgui.calc_text_size(str(number)).x, y, table.dim, str(number))
    return clicked, input_value


@gui(scroll=True)
def page(input_value: tuple, hits=(), start=0, size=0, opened=(), query='', width=0.):
    gutter = imgui.calc_text_size(str(len(input_value))).x + 2. * PAD
    picked = None
    for at in hits[start:start + size]:
        clicked, _ = marked(input_value[at], key=at, number=at + 1, gutter=gutter, open=at in opened,
                            query=query, width=width)
        if clicked:
            picked = at
    return picked is not None, picked


@gui(no_save=('found',))
def marked_log(input_value: tuple = (), page_size=20, query='', number=0, opened=(), found: Found = None,
               draw_state=None):
    """draw_log of log_view.py, drawing its page with `marked`."""
    if found is None:
        found = draw_state.found = Found()
    size = max(int(page_size), 1)
    last = max(-(-len(found.hits) // size), 1)
    following = number == 0 or (found.query is not None and number == last)
    hits = found.update(input_value, query)
    pages = max(-(-len(hits) // size), 1)
    if following:
        number = pages
    _, number = draw_pager(number, total=pages, name='pager')
    imgui.same_line()
    typed, typing = draw_search_box(query, name='search')
    if typed:
        draw_state.query = query = typing
        hits = found.update(input_value, typing)
        number = max(-(-len(hits) // size), 1)
    if number != draw_state.number:
        draw_state.number = number
    imgui.dummy(0., log_view.GAP)
    clicked, at = page(input_value, name='page', hits=hits, start=(number - 1) * size, size=size, opened=opened,
                       query=query)
    if clicked:
        draw_state.opened = tuple(sorted(set(opened) ^ {at}))


@os_window
def log_highlight():
    marked_log(LINES, page_size=20)
