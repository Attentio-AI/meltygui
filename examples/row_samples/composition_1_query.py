"""A search row for a file browser: a Clear button, then a one-line field that fills the rest.

The caller owns the query and keeps what this view returns:
    changed, Browser.queries[pane] = draw_query(Browser.queries[pane], key=pane)
Give each pane its own `key=` so each pane keeps its own field state. Passing a saved
search as the value replaces the query, because the view shows whatever its caller passes.
Each keystroke is reported as an edit, so the results can follow the typing.

This file lives in meltygui/view/common/query_view.py. Publish it with
`.venv/bin/python stubs.py`, then use it as `meltygui.rust.draw_query`.
"""
from meltygui import gui, imgui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_str

CLEAR_LABEL = 'Clear'    # caption of the button; the button wraps to its styled caption
CLEAR_SPACING = 5.0      # pixels between the button and the field; raise it for more air


@gui(height=None, listen=())
def draw_query(input_value: str):
    """Draw a one-line search field after a Clear button. Return (changed, query)."""
    # Fixed-width controls come first, then the field takes the remaining width.
    cleared, _ = draw_button(CLEAR_LABEL, name='clear', width=None)
    imgui.same_line(spacing=CLEAR_SPACING)
    edited, typed = draw_str(input_value, name='query')
    # Clear replaces the value, so it wins over text the press just committed.
    if cleared:
        was_empty = input_value == ''
        if was_empty:
            return False, input_value
        return True, ''
    if edited:
        differs = typed != input_value
        return differs, typed
    return False, input_value
