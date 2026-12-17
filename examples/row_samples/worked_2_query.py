"""A search row for a file browser: a Clear button, then a field filling the rest.

Used as meltygui.rust.draw_query after running stubs.py.
Caller: changed, Browser.query = draw_query(Browser.query, key=pane)
A saved search replaces the query by passing the new string.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_str


@gui(height=None, listen=())
def draw_query(input_value: str):
    cleared, _ = draw_button("Clear", name="clear", width=None)
    imgui.same_line()
    edited, query = draw_str(input_value, name="query")
    if cleared:
        return input_value != "", ""
    if edited:
        return query != input_value, query
    return False, input_value
