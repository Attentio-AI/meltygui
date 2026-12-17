"""A search row for a file browser: a Clear button, then a one line field that fills the rest.

Caller side (one pane per key; a saved search replaces the query by passing it):

    changed, Browser.queries[pane] = draw_query(Browser.queries[pane], key=pane)
    if picked:
        Browser.queries[pane] = saved_search

The caller owns the query, so a replaced value shows on the next run. Each edit
returns at once, so results can follow the typing. Publish with
`.venv/bin/python stubs.py`, then `from meltygui.rust import draw_query`.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_str

CLEAR = 'Clear'     # the button's caption: change it to relabel the row
GAP = 4.0           # pixels between the button and the field: raise it to loosen the row


@gui(height=None)
def draw_query(input_value: str):
    cleared, _ = draw_button(CLEAR, name='clear', width=None)
    imgui.same_line(spacing=GAP)
    typed, query = draw_str(input_value, name='field')
    if cleared:
        emptied = input_value != ''
        return emptied, ''
    if typed:
        edited = query != input_value
        return edited, query
    return False, input_value
