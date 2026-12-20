"""A pager: back, the page number, the page count and forward on one compact line.

    changed, Results.page = draw_pager(Results.page, total=pages)

Pages count from 1. The arrows step one page; drag the number sideways or click it and type to
jump. The page is kept between 1 and `total`, so a result set that shrinks pulls the page back in
and the caller gets that page as an edit. The levers are the glyphs below; the colours and sizes
are the value views' (value_view.py).
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import PAD, SLATE, box_row, draw_int, look

BACK = f'\uf053'                 # Font Awesome chevron-left
NEXT = f'\uf054'                 # Font Awesome chevron-right
INK = 0.6                       # opacity of the page count


@gui(listen=(), width=None, height=None)
def count(input_value: str):
    """The page count beside the number: read only, as large as its text."""
    size = imgui.core._box_text(input_value)
    height = box_row()
    imgui.dummy(size.x + PAD, height)
    imgui.get_window_draw_list().add_text(PAD * 0.5, (height - size.y) * 0.5, (*look(SLATE).text[:3], INK), input_value)


@gui(width=None, height=None)
def draw_pager(input_value: int = 1, total=1):
    """Return (changed, page). `total` below 1 is one page."""
    last = max(int(total), 1)
    back, _ = draw_button(BACK, name='back', width=None)
    imgui.same_line()
    # The number is as wide as the largest page, so the line keeps its size while paging.
    field = imgui.core._box_text(str(last)).x + 2.0 * PAD + 4.0
    edited, page = draw_int(input_value, name='page', width=field)
    imgui.same_line()
    count(f'of {last}')
    imgui.same_line()
    forward, _ = draw_button(NEXT, name='next', width=None)
    # A press can finish typing in the same frame: step from what was just typed.
    if not edited:
        page = input_value
    page = min(max(page + forward - back, 1), last)
    return page != input_value, page
