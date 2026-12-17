"""A search row for a file browser: a Clear button, then a one-line field.

The row is as high as its controls and fills the width it is given. Each
keystroke comes back as an edit, so the caller's results follow the typing.
The caller owns the query: passing another string, such as a saved search,
replaces what the field shows.

Publish with `.venv/bin/python stubs.py`, then, once per pane:

    changed, Browser.queries[pane] = meltygui.rust.draw_query(Browser.queries[pane], key=pane)
    if picked:
        Browser.queries[pane] = saved_search      # the field shows it on the next run

Parts: CLEAR and GAP are the levers. `draw_query` is the whole view.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_str

CLEAR = 'Clear'                   # the button's caption; an f-string icon also works here
GAP = 6.0                         # pixels between the button and the field


@gui(height=None, listen=())
def draw_query(input_value: str):
    """A Clear button and a field that fills the rest of the row. Returns (changed, query)."""
    cleared, _ = draw_button(CLEAR, name='clear', width=None)
    imgui.same_line(spacing=GAP)
    typed, text = draw_str(input_value, name='field')
    if cleared:
        # Clear replaces the value, so it wins over text the press just committed
        if input_value == '':
            return False, input_value
        return True, ''
    if typed:
        if text == input_value:
            return False, input_value
        return True, text
    return False, input_value
