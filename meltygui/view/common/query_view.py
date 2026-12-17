"""A search query: a Clear button and a single line field, on one compact row.

    changed, pane['query'] = draw_query(pane['query'], name='query')
    shown = [path for path in paths if pane['query'].lower() in path.lower()]

Every keystroke is returned, so whatever the caller filters with the query follows the typing. The
caller owns the query: passing another one (a saved search that was picked) replaces what the field
shows. Clear returns ''. Each call site is a field of its own: panes key theirs (`key=pane`).

The row is as high as a field and fills across: the button as wide as its label, the field the
rest. A row that wraps (`width=None`) is as wide as its query, and `ROOM` at least. Its parts are
`draw_button` (button_view.py) and `draw_str` (value_view.py); their colours and sizes are the
levers of value_view.py. `CLEAR`, `GAP` and `ROOM` are this row's.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import PAD, draw_str

CLEAR = 'Clear'                 # the button's label
GAP = 4.0                       # pixels between the button and the field
ROOM = 120.0                    # the field's least width in a row that wraps: room to type


@gui(listen=(), height=None)
def draw_query(input_value: str, width=0.0, height=0.0, canvas=None):
    """Return (True, query) for each keystroke, and (True, '') for Clear on a query that had text."""
    # A height the caller gave is the row's; a wrapping one is each control's own.
    tall = None if canvas.height is None else height
    cleared, _ = draw_button(CLEAR, name='clear', width=None, height=tall)
    imgui.same_line(spacing=GAP)
    across = 1e8                        # the field fills the rest of the row
    if canvas.width is None:
        across = max(imgui.core._box_text(input_value).x + 2.0 * PAD, ROOM)
    _, query = draw_str(input_value, name='field', width=across, height=tall)
    # Clear wins: its press also ends typing, and the field, which ran for that this frame,
    # answers with the text it had.
    if cleared:
        query = ''
    return query != input_value, query
