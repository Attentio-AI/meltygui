"""A search box: Clear, then the text to filter by, on one line.

    _, Find.query = draw_search_box(Find.query, key=pane)
    shown = [item for item in items if Find.query.lower() in item.lower()]

Every keystroke is returned, so a list filters as it is typed. A value the caller passes in its
place (a saved search) shows at once, also in a field being typed in. Clear wins over the
keystrokes of the same frame. Each pane passes its own `key=` and keeps its own typing.
Clear comes first because a later control cannot take room from the field that fills the line:
to move it, measure it in the body. The caption is the lever below.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_str

CLEAR = 'Clear'


@gui(height=None)
def draw_search_box(input_value: str):
    """Return (changed, text): each keystroke, or an empty text of the same type on Clear."""
    cleared, _ = draw_button(CLEAR, name='clear', width=None)
    imgui.same_line()
    _, value = draw_str(input_value, name='query')
    if cleared:
        value = type(input_value)()
    return value != input_value, value
