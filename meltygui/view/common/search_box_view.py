"""A search box: one line of text to filter by, and a Clear button.

    changed, Pane.query = draw_search_box(Pane.query, name='search')
    shown = [item for item in items if Pane.query.lower() in item.lower()]

Every keystroke is returned, so a filter follows the typing. A text the caller passes in place of
the typed one (a saved search loaded from elsewhere) shows at once, even mid-typing. Clear returns
''. Each call site is its own box: give several panes their own `name=` or `key=`.

The line is `draw_button` then `draw_str` (button_view.py, value_view.py): their looks and sizes
are the levers. `GAP` is the room between them.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_str

GAP = 4.0                       # space between the Clear button and the field
CLEAR = 'Clear'                 # the button's caption


@gui(listen=(), height=None)
def draw_search_box(input_value: str):
    """Return (changed, text): the text as typed, '' after Clear. Width fills by default,
    height wraps."""
    cleared, _ = draw_button(CLEAR, name='clear', width=None)
    imgui.same_line(spacing=GAP)
    typed, text = draw_str(input_value, name='field')
    # Only an edit is taken: a field that already ran this frame returns its earlier text, which
    # would undo a search loaded into it by a press elsewhere in the same frame.
    value = input_value
    if typed:
        value = text
    if cleared:
        value = ''
    return value != input_value, value
