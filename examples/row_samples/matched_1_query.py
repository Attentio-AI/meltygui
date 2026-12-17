"""A search row: a Clear button, then a single-line field that fills the rest.

Lives in meltygui/view/common/query_view.py. Run stubs.py, then call it from any app:

    changed, Browser.query = draw_query(Browser.query, key=pane)

Give each pane its own key. The caller owns the query, so a saved search is
a plain assignment (Browser.query = saved) and the field shows it on the next
run. Every keystroke returns (True, text), so the results can filter as you type.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_str


# height=None keeps the row as tall as its controls. listen=() means the
# children take the input and their edits run this view.
@gui(height=None, listen=())
def draw_query(input_value: str):
    cleared, _ = draw_button("Clear", name="clear", width=None)
    imgui.same_line()
    edited, typed = draw_str(input_value, name="field")
    # Clear replaces the value, so it wins over text that its press committed.
    if cleared:
        query = ""
    elif edited:
        query = typed
    else:
        query = input_value
    changed = query != input_value
    return changed, query
