"""draw_query: a compact search row for a file browser, with a Clear button and a one-line field.

The file is meltygui/view/common/query_view.py. Run `.venv/bin/python stubs.py` to publish it as
meltygui.rust.draw_query.

Caller side (the caller owns the query, so results follow every keystroke):
    changed, Pane.queries[pane] = draw_query(Pane.queries[pane], key=pane)
    if picked:                                  # a saved search replaces the query
        Pane.queries[pane] = saved

Each pane gets its own field state by passing its own `key=`.
"""
from meltygui import gui, imgui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_str

GAP = 4.0                                       # pixels between Clear and the field; raise to loosen the row


@gui(height=None, listen=())
def draw_query(input_value: str):
    # Clear comes first so the field can fill the rest of the row without measuring a label.
    cleared, _ = draw_button("Clear", name="clear", width=None)
    imgui.same_line(spacing=GAP)
    typed, text = draw_str(input_value, name="field", width=1e8)
    if cleared:
        if input_value:
            return True, ""
        return False, input_value
    return typed, text
