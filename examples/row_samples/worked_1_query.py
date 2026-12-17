"""A search row for the file browser: a Clear button, then a single-line query field.

The file browser calls it from this module once per pane, for example
`changed, pane.query = draw_query(pane.query, key=pane_id)`. Each pane passes its
own query. A saved search replaces the query by passing a different string.
Every keystroke returns `(True, text)`, so the results follow typing.
To make it a public view, move this file to `meltygui/view/common/query_view.py`,
import the defining modules, and run `.venv/bin/python stubs.py`.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_str

CLEAR = 'Clear'          # the button's caption: edit the text to relabel it
GAP = 4.0                # pixels between the button and the field: raise for more air


@gui(height=None, listen=())
def draw_query(input_value: str):
    cleared, _ = draw_button(CLEAR, name='clear', width=None)
    imgui.same_line(spacing=GAP)
    edited, query = draw_str(input_value, name='query')
    if cleared:
        emptied = input_value != ''
        return emptied, ''
    if edited:
        differs = query != input_value
        return differs, query
    return False, input_value
