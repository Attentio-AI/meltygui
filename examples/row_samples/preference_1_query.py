"""A search row for a file browser: a wrapped Clear button, then a field that fills the rest of the line.

Lives in meltygui/view/common/query_view.py. Run stubs.py once to publish it as meltygui.rust.draw_query.
Give each pane its own key and pass the query back, so a saved search can replace it:
    changed, Browser.query = draw_query(Browser.query, key='left')
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_str


@gui(height=None, listen=())
def draw_query(input_value: str):
    cleared, _ = draw_button('Clear', name='clear', width=None)
    imgui.same_line()
    typed, text = draw_str(input_value, name='text', width=1e8)
    if cleared and input_value:
        return True, ''
    return typed, text
