"""A search box: one line of text to filter by, and a Clear button.

    changed, Pane.query = draw_search_box(Pane.query, name='search')
    shown = [item for item in items if Pane.query.lower() in item.lower()]

Every keystroke is returned, so a list filters as it is typed. A query the caller passes from
elsewhere (a saved search) shows at once, also while the field is being typed in. Each call site
is its own box: give panes a `key=` each. The field is `draw_str`, the button `draw_button`.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_str

CLEAR = 'Clear'                 # the button's caption
GAP = 4.0                       # pixels between the button and the field


@gui(listen=(), height=None)
def draw_search_box(input_value: str, width=0.0, height=0.0, canvas=None):
    """Return (True, query) for each keystroke, (True, '') for Clear. Width fills, height wraps."""
    tall = None if canvas.height is None else height
    cleared, _ = draw_button(CLEAR, name='clear', width=None, height=tall)
    imgui.same_line(spacing=GAP)
    typed, query = draw_str(input_value, name='query', height=tall)
    # Clear replaces the query, so it wins over what its press committed in the field.
    if cleared:
        return input_value != '', ''
    # Without an edit the caller's query stands: the field's own can be the one its last keystroke left
    # (bug b674a474db99, a press elsewhere ends typing in the frame the caller loads another query).
    if typed:
        return True, query
    return False, input_value
