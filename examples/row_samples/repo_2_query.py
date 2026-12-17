"""A search strip: a Clear button and a one line field that returns every keystroke.

    changed, query = draw_query(query)
    shown = [path for path in paths if query in path]

The caller owns the query. Pass back what the strip returns. A query set elsewhere, such as a
saved search, shows in the field, also while it is being typed in. Each call is its own view
with its own field, so several panes keep apart with a key: `draw_query(query, key=pane)`.

The parts are the stock views: `draw_button` for Clear, `draw_str` for the field (value_view.py).
The button is drawn first so the field takes the rest of the line, and so a Clear shows in the
field in the run it is pressed. Levers: the caption `CLEAR`, the wrapped width `LEAST`.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import PAD, draw_str

CLEAR = 'Clear'                 # the button's caption; a Font Awesome glyph in an f-string works too
LEAST = 160.0                   # the field's width when the strip wraps (width=None); a longer query widens it


@gui(listen=(), height=None)
def draw_query(input_value: str, width=0.0, height=0.0, canvas=None):
    """Return (True, query) on each keystroke and on Clear. Width fills by default, width=None is
    as wide as the query. A given height is shared by the button and the field."""
    tall = None                 # each part's own row, unless the caller gave the strip a height
    if canvas.height is not None:
        tall = height
    cleared, _ = draw_button(CLEAR, width=None, height=tall)
    imgui.same_line()
    query = input_value
    if cleared:
        query = type(input_value)()
    field = 1e8
    if canvas.width is None:
        room = width - imgui.get_cursor_pos_x()
        field = min(max(LEAST, imgui.core._box_text(query).x + 2.0 * PAD), room)
    _, query = draw_str(query, width=field, height=tall)
    return query != input_value, query
