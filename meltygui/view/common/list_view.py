"""A list of records to choose one from, by its ID: thousands of rows, filtered by a search.

    changed, Pick.text = draw_search_box(Pick.text, name='search')
    changed, Pick.id = draw_list(Pick.id, name='records', options=RECORDS, label=title, search_text=Pick.text)

`options` is `{id: record}`, or a sequence whose positions are the IDs. The value is an ID, never
a label: two records with the same title are two rows, each with its ID at the right end, and
only the chosen one is lit. `label` is a function of one record (a module constant, like
`options`); `search_text` keeps the rows whose label or ID holds it, ignoring case.

- A press picks the row under it; Up and Down move the pick among the matches and keep it in
  view. Below the last row the list is the window's to move.
- Only the rows in view are drawn: a frame costs the same for 10 or 10,000 records. The matches
  are found again only when `options`, `label` or `search_text` is another object (`Matches`).
- The colours are `look(TINT)` of the value views (value_view.py); `BAR` and `GAP` are the sizes.
"""
import meltygui_imgui as imgui

import meltygui.core.windowing.window_constants as glfw
from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.dict_view import end
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box, box_row, look

TINT = SLATE                    # the tint the rows' colours are made from
BAR = 8.0                       # width of the scroll thumb's lane, at the right edge
GAP = 12.0                      # between a label and the ID beside it
EMPTY = 'No matches'            # what an empty list says


class Matches:
    """The rows `search_text` lets through, as [(id, text)], kept until an input is another object."""

    def __init__(self, options, label, search_text):
        self.inputs = (options, label, search_text)
        found = options.items() if isinstance(options, dict) else enumerate(options)
        rows = [(key, label(record)) for key, record in found]
        text = search_text.casefold()
        if text:
            rows = [(key, shown) for key, shown in rows if text in shown.casefold() or text in str(key).casefold()]
        self.rows = rows
        self.where = {key: at for at, (key, _) in enumerate(rows)}

    def fits(self, options, label, search_text):
        held = self.inputs
        return held[0] is options and held[1] is label and held[2] == search_text


@gui(scroll=True, cursor=mouse_cursor.HAND, no_save=('matches',))
def draw_list(input_value, options=(), label=str, search_text='', matches=None, width=0.0, height=0.0,
              scroll_offset=(0.0, 0.0), draw_state=None, event=None):
    """Returns (True, id) in the run another record is picked."""
    event.scrolled()                # asked on every run: a scroll draws the rows that came into sight
    keys = event.keys()
    pressed = event.left_mouse_down()
    if matches is None or not matches.fits(options, label, search_text):
        matches = draw_state.matches = Matches(options, label, search_text)
    rows = matches.rows
    line = box_row()
    top = scroll_offset[1]
    event.reach(0.0, 0.0, width - BAR, min(height, len(rows) * line - top))
    value = input_value
    at = matches.where.get(value, -1)
    for key, mods in keys:
        if key == glfw.KEY_DOWN:
            at = min(at + 1, len(rows) - 1)
        elif key == glfw.KEY_UP:
            at = max(at - 1, 0)
    if keys and rows and at >= 0:
        value = rows[at][0]
        # Keep the pick in view: the offset moves only as far as the row needs.
        if at * line < top:
            top = at * line
        elif (at + 1) * line > top + height:
            top = (at + 1) * line - height
        draw_state.scroll_offset = (scroll_offset[0], top)
    if pressed:
        over = int((event.y + top) // line)
        if 0 <= over < len(rows):
            at = over
            value = rows[at][0]
    table = look(TINT)
    draw_list = imgui.get_window_draw_list()
    box(draw_list, table, width, height)
    text_y = (line - imgui.core._box_text().y) * 0.5
    if not rows:
        draw_list.add_text(PAD, text_y, table.dim, EMPTY)
    first = int(top // line)
    right = width - BAR - PAD
    for row in range(first, min(first + int(height // line) + 2, len(rows))):
        key, text = rows[row]
        y = row * line - top
        if key == value:
            draw_list.add_rect_filled(0.0, y, width - BAR, y + line, table.select, ROUND)
        tag = str(key)
        tag_x = right - imgui.core._box_text(tag).x
        draw_list.push_clip_rect(0.0, y, max(tag_x - GAP, PAD), y + line, True)
        draw_list.add_text(PAD, y + text_y, table.text, text)
        draw_list.pop_clip_rect()
        draw_list.add_text(tag_x, y + text_y, table.dim, tag)
    if rows:
        end(None, name='end', left=0.0, top=(len(rows) - 1) * line, width=1.0, height=line)
    reach = len(rows) * line - height
    if reach > 0:
        # The scroll thumb: where the rows in view are among all of them.
        size = max(height * height / (reach + height), 24.0)
        thumb = (height - size) * min(top / reach, 1.0)
        draw_list.add_rect_filled(width - BAR + 2.0, thumb, width - 2.0, thumb + size, table.outline, 3.0)
    return value != input_value, value
