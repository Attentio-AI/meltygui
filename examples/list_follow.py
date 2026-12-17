"""Trial beside examples/list.py: the list scrolls to the record picked whenever the query changes.

    .venv/bin/python examples/list_follow.py

Search "memo 003", pick a row, press Clear: the pick stays in view among all 10,000, where
`draw_list` keeps its pixel offset and the pick is gone. `follow` is `draw_list` over `trail`, a copy of
`rows` with one change: handed a new list of IDs, it writes its own `scroll_offset` to put the
pick in view. (A `scroll_offset=` passed once from outside is dropped on the next run: the view's
own write is what sticks.) Compare the two by running both. `ABOVE` is how many rows show above.
"""
import meltygui_imgui as imgui

from meltygui import columns, gui, os_window, save
from meltygui.rust import draw_any, draw_search_box
from meltygui.view.common.list_view import BAR, GAP, THUMB, TINT, Matches, end, entry
from meltygui.view.common.value_view import box_row, look

from list import RECORDS, title

ABOVE = 3                       # rows shown above the pick after the query changes


@gui(no_save=('matches',))
def follow(input_value: object = None, options=(), label=str, search_text='', matches: Matches = None,
           width=0.0, height=0.0, draw_state=None):
    if matches is None:
        matches = draw_state.matches = Matches()
    typed, query = draw_search_box(search_text, name='search', width=width)
    if typed:
        draw_state.search_text = query
    found = matches.find(options, label, query)
    line = box_row()
    top = imgui.get_cursor_pos_y() + GAP
    return trail(input_value, name='rows', found=found, titles=matches.titles, left=0.0, top=top, width=width,
                 height=max(height - top, line))


@gui(scroll=True, no_save=('last',))
def trail(input_value, found=(), titles=None, last=None, width=0.0, height=0.0, scroll_offset=(0.0, 0.0),
          draw_state=None, event=None):
    event.scrolled()
    line = box_row()
    top = scroll_offset[1]
    if last is not None and found is not last and input_value in found:
        # The one change from `rows`: another query puts the pick ABOVE rows from the top.
        top = max(found.index(input_value) - ABOVE, 0) * line
        draw_state.scroll_offset = (0.0, top)
    draw_state.last = found
    first = max(int(top // line), 0)
    shown = found[first:first + int(height // line) + 2]
    wide = max(width - BAR, 1.0)
    value = input_value
    for at, key in enumerate(shown, first):
        picked, _ = entry(key == input_value, key=key, text=titles[key], tag=str(key),
                          left=0.0, top=at * line, width=wide, height=line)
        if picked:
            value = key
    end(None, name='end', left=0.0, top=max(len(found) - 1, 0) * line, width=1.0, height=line)
    reach = len(found) * line - height
    if reach > 0:
        size = max(height * height / (reach + height), THUMB)
        at = (height - size) * min(top / reach, 1.0)
        imgui.get_window_draw_list().add_rect_filled(width - BAR + 2.0, at, width - 2.0, at + size, look(TINT).outline, 3.0)
    return value != input_value, value


@save
class Followed:
    id = None
    split = []


def records():
    with columns(('list', 'record'), sizes=Followed.split or None, mins=200) as panes:
        with panes.cell('list'):
            picked, Followed.id = follow(Followed.id, name='records', options=RECORDS, label=title)
        with panes.cell('record'):
            draw_any({'id': Followed.id, **RECORDS.get(Followed.id, {})}, name='record', editable=False)
        Followed.split[:] = panes.sizes()


if __name__ == '__main__':
    os_window(min_width=480, min_height=240)(records)
