"""A compact search row for a file browser: a Clear button, then a one-line field that fills the rest.

Caller side, one per pane:
    changed, Pane.queries[pane] = draw_query(Pane.queries[pane], key=pane)
The caller owns the text. Assigning a saved search to that field replaces what the row shows.
Each keystroke returns (True, text), so results can follow typing.
Publish with .venv/bin/python stubs.py; use as meltygui.rust.draw_query.
"""
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_str

GAP = 4.0  # pixels between the button and the field; raise for a looser row


@gui(height=None, listen=())
def draw_query(input_value: str):
    cleared, _ = draw_button('Clear', name='clear', width=None)
    imgui.same_line(spacing=GAP)
    typed, text = draw_str(input_value, name='text', width=1e8)
    if cleared:
        had_text = len(input_value) > 0
        return had_text, ''
    return typed, text
