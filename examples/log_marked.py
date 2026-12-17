"""A trial beside examples/log.py: `draw_log` that shows where the query matched.

    .venv/bin/python examples/log_marked.py

A collapsed entry shows the line the query is on, not its first line, and the match is lit, in
the collapsed line and the open text alike. The rest is log_view.py's (`Reading`, `matches`,
`tall`, the levers); compare with examples/log.py, which runs the published view.
"""
import meltygui_imgui as imgui

from meltygui import gui, os_window
from meltygui.core.input import mouse_cursor
from meltygui.view.common.log_view import GAP, LEAD, MORE, RULE, COUNT, Reading, matches, tall
from meltygui.view.common.pager_view import draw_pager
from meltygui.view.common.search_box_view import draw_search_box
from meltygui.view.common.value_view import PAD, SLATE, look, row

import log

MARK = (0.9, 0.6, 0.1, 0.3)         # the fill behind a match: extended sRGB, above 1.0 is allowed


def lit(draw_list, x, y, text, needle, top):
    """Fill behind each match of `needle` in the one line `text` drawn at (x, y)."""
    if not needle:
        return
    folded = text.casefold()
    at = folded.find(needle)
    while at >= 0:
        left = x + imgui.calc_text_size(text[:at]).x
        right = x + imgui.calc_text_size(text[:at + len(needle)]).x
        draw_list.add_rect_filled(left, y, right, y + top, MARK, 2.0)
        at = folded.find(needle, at + len(needle))


@gui(cursor=mouse_cursor.HAND)
def entry(input_value: tuple, needle='', gutter=0.0, width=0.0, height=0.0, event=None):
    number, text, opened = input_value
    pressed = event.left_mouse_down()
    table = look(SLATE)
    draw_list = imgui.get_window_draw_list()
    if event.is_hovered():
        draw_list.add_rect_filled(0.0, 0.0, width, height, table.field)
    draw_list.add_text(PAD, LEAD, table.dim, str(number))
    step = imgui.get_text_line_height()
    lines = text.split('\n')
    if opened:
        # Marks are drawn per source line: a line that wraps is marked on its first row only.
        for at, part in enumerate(lines):
            lit(draw_list, gutter, LEAD + at * step, part, needle, step)
        imgui.set_cursor_pos((gutter, LEAD))
        imgui.push_text_wrap_pos(width - PAD)
        imgui.push_style_color(imgui.COLOR_TEXT, *table.text)
        imgui.text_wrapped(text)
        imgui.pop_style_color(1)
        imgui.pop_text_wrap_pos()
    else:
        shown = next((part for part in lines if needle and needle in part.casefold()), lines[0])
        room = width - gutter - PAD
        cut = shown != text or imgui.calc_text_size(shown).x > room
        if cut:
            room -= imgui.calc_text_size(MORE).x + PAD
            draw_list.add_text(width - PAD - imgui.calc_text_size(MORE).x, LEAD, table.dim, MORE)
        draw_list.push_clip_rect(gutter, 0.0, gutter + max(room, 0.0), height, True)
        lit(draw_list, gutter, LEAD, shown, needle, step)
        draw_list.add_text(gutter, LEAD, table.text, shown)
        draw_list.pop_clip_rect()
    line = table.outline
    draw_list.add_line(0.0, height - 0.5, width, height - 0.5, (line[0], line[1], line[2], RULE))
    if pressed:
        return True, (number, text, not opened)
    return False, input_value


@gui(scroll=True)
def entries(input_value: tuple, needle='', gutter=0.0, width=0.0, height=0.0):
    page = list(input_value)
    changed = False
    top = 0.0
    room = width - gutter - PAD
    for at, item in enumerate(page):
        step = tall(item[1], item[2], room)
        flipped, page[at] = entry(item, key=item[0], needle=needle, gutter=gutter, left=0.0, top=top, width=width,
                                  height=step)
        if flipped:
            changed = True
        top += step
    if changed:
        return True, tuple(page)
    return False, input_value


@gui
def draw_marked_log(input_value: tuple, page_size=20, reading: Reading = None, width=0.0, height=0.0):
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
    imgui.get_window_draw_list().add_text(width - imgui.calc_text_size(count).x - PAD, line + GAP + LEAD,
                                          look(SLATE).dim, count)
    opened = set(reading.opened)
    first = (shown - 1) * size
    page = tuple((at + 1, str(input_value[at]), at in opened) for at in found[first:first + size])
    gutter = imgui.calc_text_size(str(len(input_value))).x + 2.0 * PAD
    top = 2.0 * (line + GAP)
    flipped, after = entries(page, key=shown, needle=reading.query.casefold(), gutter=gutter, left=0.0, top=top,
                             width=width, height=max(height - top, 1.0))
    if flipped:
        for now in after:
            if now[2]:
                opened.add(now[0] - 1)
            else:
                opened.discard(now[0] - 1)
        reading.opened = sorted(opened)


def marked(width=None, height=None):
    top = 2.0 * log.PAD + imgui.get_frame_height()
    draw_marked_log(log.Events.lines, name='events', left=log.PAD, top=top, width=width - 2.0 * log.PAD,
                    height=height - top - log.PAD)


if __name__ == '__main__':
    os_window(min_width=360, min_height=240, use_cache=False)(marked)
