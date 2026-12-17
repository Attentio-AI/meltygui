"""A search row for a file browser: a Clear button, then a one-line query field.

Caller side, one call per pane, keyed by the pane:
    changed, Browser.queries[pane] = draw_query(Browser.queries[pane], key=pane)
A saved search replaces the query by passing it in. The caller owns the text.
File: meltygui/view/common/query_view.py. Publish with .venv/bin/python stubs.py.
"""
from meltygui import gui, imgui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_str

GAP = 4.0  # pixels between Clear and the field; raise it to loosen the row


@gui(height=None, listen=())
def draw_query(input_value: str):
    cleared, _ = draw_button('Clear', name='clear', width=None)
    imgui.same_line(spacing=GAP)
    edited, typed = draw_str(input_value, name='field')
    if cleared:
        had_text = len(input_value) > 0
        return had_text, ''
    if edited:
        return True, typed
    return False, input_value
