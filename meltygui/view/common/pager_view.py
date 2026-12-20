"""A page number on one compact line: back, the page, its count, forward.

    _, Results.page = draw_pager(Results.page, total=pages)

Pages start at 1. Click the number to type a page and press Enter, or drag across it to scrub.
A page past `total` (the results shrank) comes back as the last page, reported as an edit.
The field is as wide as the largest page number, so the line keeps its length while paging.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import PAD, SLATE, high, look, draw_int

BACK = f""                     # the icons of the two buttons (model/icon_model.py lists the rest)
NEXT = f""


@gui(listen=(), width=None, height=None)
def count(input_value: int, height=0.0, canvas=None):
    """'of 12', centred on the row of the controls beside it."""
    height = high(height, canvas)
    text = f"of {input_value}"
    width = imgui.core._box_text(text).x + PAD
    imgui.dummy(width, 0.0)
    imgui.get_window_draw_list().add_text(PAD * 0.5, (height - imgui.core._box_text(text).y) * 0.5,
                                          look(SLATE).text, text)


@gui(width=None, height=None)
def draw_pager(input_value: int, total=1):
    """Return (changed, page) for a page in 1..total: the buttons step, the number jumps."""
    pages = max(int(total), 1)
    back, _ = draw_button(BACK, width=None)
    imgui.same_line()
    digits = imgui.core._box_text("0" * len(str(pages))).x
    edited, value = draw_int(input_value, width=digits + 2.0 * PAD)
    imgui.same_line()
    count(pages)
    imgui.same_line()
    forward, _ = draw_button(NEXT, width=None)
    # A press can finish typing: step from the page just committed.
    if not edited:
        value = input_value
    value = min(max(value + forward - back, 1), pages)
    return value != input_value, value
