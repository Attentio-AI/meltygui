"""A search row for a file browser: a Clear button, then a one line query field.

The caller owns the query. Results follow typing because the field reports
each keystroke as an edit and the caller filters with the returned text.
Give each pane its own identity with key=. To apply a saved search, assign
the new text to the caller's value; the row shows what it is passed.

    changed, Browser.queries[pane] = draw_query(Browser.queries[pane], key=pane)

Keep this file beside the browser that uses it. Run stubs.py once it moves to
meltygui/view/common/query_view.py.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_str

CLEAR_LABEL = 'Clear'  # caption of the button; the button wraps to its styled width
GAP = 4.0  # pixels between the button and the field; raise for a looser row


@gui(height=None, listen=())
def draw_query(input_value: str):
    cleared, _ = draw_button(CLEAR_LABEL, name='clear', width=None)
    imgui.same_line(spacing=GAP)
    edited, typed = draw_str(input_value, name='query')
    # Clear replaces the query, so it wins over text the press just committed.
    if cleared:
        query = ''
    elif edited:
        query = typed
    else:
        query = input_value
    changed = query != input_value
    return changed, query
