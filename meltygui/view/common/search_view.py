"""A search field: a magnifier, the text, and a clear control while there is text.

    changed, query = draw_search(query, name='search', left=8.0, top=8.0, width=240.0)
    shown = [run for run in runs if match(query, run)]

`match(query, text)` is the rule: every word of the query occurs in the text, in any case.
The colours and sizes are the value views' (value_view.py).
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import PAD, SLATE, box_row, draw_str, look

MAGNIFIER = ''                 # Font Awesome's magnifying-glass, at the left end
CLEAR = ''                     # and its xmark, at the right end while there is text


def match(query, text):
    """Whether every whitespace-separated word of `query` is in `text`, ignoring case. A blank query matches all."""
    text = text.lower()
    return all(word in text for word in query.lower().split())


@gui(height=None)
def draw_search(input_value: str, width=0.0, height=0.0, canvas=None, event=None):
    """Return (changed, text): each keystroke of the field, and (True, '') when clear is pressed.
    Height wraps to one field row; width is the room the field fills."""
    event.left_mouse_down()                 # asked on every run, before any return
    if canvas.height is None:
        height = min(height, box_row())
    icon = imgui.core._box_text(MAGNIFIER).x + 2.0 * PAD
    cross = imgui.core._box_text(CLEAR).x + 2.0 * PAD if input_value else 0.0
    imgui.dummy(icon, height)
    draw_list = imgui.get_window_draw_list()
    y = max(0.0, (height - imgui.core._box_text(MAGNIFIER).y) * 0.5)
    draw_list.add_text(PAD, y, look(SLATE).dim, MAGNIFIER)
    imgui.same_line(spacing=0.0)
    _, value = draw_str(input_value, name='field', width=max(width - icon - cross, 0.0), height=height)
    if input_value:
        imgui.same_line(spacing=0.0)
        if draw_button(CLEAR, name='clear', width=cross, height=height)[0]:
            return True, ''
    return value != input_value, value
