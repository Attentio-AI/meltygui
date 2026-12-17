"""A search row for a file browser: a Clear button, then a one-line query field.

Published as meltygui.rust.draw_query by running stubs.py. Caller side:

    edited, Browser.queries[pane] = draw_query(Browser.queries[pane], key=pane)
    if picked:
        Browser.queries[pane] = saved      # a saved search replaces the query

Each pane passes its own query under its own key. The caller owns the text.
Every keystroke comes back as an edit, so results can follow the typing. A
saved search is a plain assignment that the row shows on its next run.
"""
from meltygui import gui, imgui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import draw_str

CLEAR = 'Clear'          # caption of the button; the button wraps to it
GAP = 4.0                # pixels between the button and the field


@gui(height=None, listen=())
def draw_query(input_value: str):
    # The wrapped button goes first so the field fills what remains of the row.
    cleared, _ = draw_button(CLEAR, name='clear', width=None)
    imgui.same_line(spacing=GAP)
    typed, query = draw_str(input_value, name='query')
    # Clear replaces the value, so it wins over text the press just committed.
    if cleared:
        query = ''
    elif not typed:
        query = input_value
    changed = query != input_value
    return changed, query
