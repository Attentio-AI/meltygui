"""A finder: a search, the count of what it matches, and the matching records to choose one from.

    changed, App.picked = draw_finder(App.picked, options=PEOPLE, label=name)

The value is the chosen record's ID; the caller owns it and `options`, `{id: record}` or a
sequence whose positions are the IDs. `label` is a function of one record. Keep both as module
constants: a new dict or lambda each run filters again. Two records with the same label are two
rows, told apart by the ID at each row's right end (`draw_list`).

The search is the pane's own and is kept with the session (`query`); pass `query=` to set it.
Width and height fill by default; `height=None` is as high as the matching rows, up to the room.

The pane is `draw_search_box`, `draw_text` and `draw_list` (search_box_view.py, text_view.py,
list_view.py), one under the other: their looks and sizes are the levers. `COUNT` words the count.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.list_view import TINT, Matches, draw_list
from meltygui.view.common.search_box_view import draw_search_box
from meltygui.view.common.text_view import draw_text
from meltygui.view.common.value_view import box_row, look


def count(shown, total):
    """The line under the search: '3 of 120' while searching, '120 records' otherwise."""
    if shown == total:
        return f'{total} record' if total == 1 else f'{total} records'
    return f'{shown} of {total}'


@gui(listen=(), no_save=('matches',))
def draw_finder(input_value, options=(), label=str, query='', matches=None, width=0.0, height=0.0,
                canvas=None, draw_state=None):
    """Return (True, id) in the run another record is chosen."""
    typed, text = draw_search_box(query, name='search')
    if typed:
        query = draw_state.query = text
    # One filter for the count and the list: draw_list takes the Matches it is given while they fit.
    if matches is None or not matches.fits(options, label, query):
        matches = draw_state.matches = Matches(options, label, query)
    total = len(options)
    draw_text(count(len(matches.rows), total), name='count', color=look(TINT).dim)
    room = max(height - imgui.get_cursor_pos_y(), 1.0)
    if canvas.height is None:
        room = min(room, max(len(matches.rows), 1) * box_row())
    _, value = draw_list(input_value, name='list', options=options, label=label, search_text=query,
                         matches=matches, height=room)
    return value != input_value, value
