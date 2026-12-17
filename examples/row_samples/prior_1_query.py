"""draw_query: a compact search row, a single-line field and a Clear button.

Caller: changed, Browser.query = meltygui.rust.draw_query(Browser.query, key=pane)
Key each pane. Assigning a saved search to the caller's value replaces the query.
File: meltygui/view/common/query_view.py. Publish with .venv/bin/python stubs.py.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_str

CLEAR_WIDTH = 60.0  # Clear button width; widen it for a longer label
GAP = 4.0  # space between the field and the button


@gui(height=None, listen=())
def draw_query(input_value: str, width=0.0):
    room = max(width - CLEAR_WIDTH - GAP, 1.0)
    typed, text = draw_str(input_value, name="text", width=room)
    imgui.same_line(spacing=GAP)
    cleared, _ = draw_button("Clear", name="clear", width=CLEAR_WIDTH)
    if cleared:
        text = ""
    changed = text != input_value
    return changed, text
