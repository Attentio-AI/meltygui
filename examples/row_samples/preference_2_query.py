"""A search row for a file browser: a Clear button, then a one-line query field.

Public view `meltygui.rust.draw_query`. Publish it with `.venv/bin/python stubs.py`.
The caller owns the query. Each run, pass back what this view returned so the
results follow your typing. To use a saved search, pass that search instead.
Give each pane its own key, for example `draw_query(pane.query, key=pane_id)`.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_str

SPACING = 4.0  # gap in pixels between Clear and the field; raise it to loosen the row


@gui(height=None, listen=())
def draw_query(input_value: str):
    cleared, _ = draw_button("Clear", name="clear", width=None)
    imgui.same_line(spacing=SPACING)
    typed, query = draw_str(input_value, name="field", width=1e8)
    if cleared:
        query = ""
    changed = query != input_value
    return changed, query
