"""A search row for a file browser: a one-line query field and a Clear button.

The caller owns the query. Each keystroke returns (True, text), so results
follow the typing. A saved search passed in replaces the query on the next run.
Give each pane its own key so the panes keep independent state:

    changed, Pane.query = meltygui.rust.draw_query(Pane.query, key=pane_id)

Lives in meltygui/view/common/query_view.py. Run stubs.py to publish it.
"""
from meltygui import gui, imgui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_str

CLEAR_WIDTH = 60.0  # room for the Clear button; raise it for a larger font
GAP = 4.0  # space between the field and the button


@gui(height=None, listen=())
def draw_query(input_value: str, width=0.0):
    field_width = max(width - CLEAR_WIDTH - GAP, 1.0)
    _, text = draw_str(input_value, name='field', width=field_width)
    imgui.same_line(spacing=GAP)
    cleared, _ = draw_button('Clear', name='clear', width=CLEAR_WIDTH)
    if cleared:
        text = ''
    changed = text != input_value
    return changed, text
