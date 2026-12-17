"""A finder: one pane to search records and select one by its ID, with the count of what matched.

    RECORDS = {1041: {'title': 'Invoice'}, 2207: {'title': 'Invoice'}, ...}
    TITLE = lambda record: record['title']
    picked, Pick.id = draw_finder(Pick.id, options=RECORDS, label=TITLE, name='finder')

The caller owns the selected ID (`input_value`) and the records (`options`, a dict `{id: record}`
or a sequence whose IDs are its positions). `label` turns a record into the title its row shows.
Two records with one title stay two rows: each shows its ID dim at the right, and the pick is the ID.

The pane is a line with the search box and the count ('3 of 120'), and under it the rows that
match. The query is the view's own, kept with its session; pass `search_text=` to pin one.
The parts are list_view.py's: `Matches` finds, `rows` scrolls and picks. Restyle the count here
(`COUNT_GAP`) and the rows there. Keep `options` and `label` the same objects between runs: a new
dict is read again.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.list_view import GAP, Matches, TINT, rows
from meltygui.view.common.search_box_view import draw_search_box
from meltygui.view.common.value_view import PAD, box_row, look

COUNT_GAP = 8.0                 # pixels between the search box and the count


def count(found, total):
    """What the count says: every record, or how many of them the query found."""
    if found == total:
        return f'{total}'
    return f'{found} of {total}'


@gui(no_save=('matches',))
def draw_finder(input_value: object = None, options=(), label=str, search_text='', matches: Matches = None,
                width=0.0, height=0.0, canvas=None, draw_state=None):
    """Returns (True, id) in the run another record is picked. Width and height fill; a height that
    wraps is as tall as the rows found, up to the room there is."""
    if matches is None:
        matches = draw_state.matches = Matches()
    # Room for the widest count, so the box keeps its width while the count changes.
    wide = imgui.core._box_text(count(len(options), len(options) + 1)).x
    typed, query = draw_search_box(search_text, name='search', width=max(width - wide - COUNT_GAP, 1.0))
    if typed:
        draw_state.search_text = query
    found = matches.find(options, label, query)
    shown = count(len(found), len(options))
    line = box_row()
    text = imgui.core._box_text(shown)
    bottom = imgui.get_cursor_pos_y()
    imgui.get_window_draw_list().add_text(width - text.x - PAD * 0.5, (bottom - text.y) * 0.5, look(TINT).dim, shown)
    top = bottom + GAP
    room = max(height - top, line)
    if canvas.height is None:
        room = min(room, max(len(found), 1) * line)
    return rows(input_value, name='rows', found=found, titles=matches.titles, left=0.0, top=top, width=width, height=room)
