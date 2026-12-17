"""A pager: back, the page number, ahead and the page count on one compact line.

    changed, Search.page = draw_pager(Search.page, total=pages)

Pages count from 1. Click the number to type a page, or drag it sideways; `<` and `>` step one
page. The page is held to 1..total, so when the caller's results shrink the pager hands back the
last page that still exists. A press on a button can finish typing in the field: the step then
applies to the page just typed. The levers are `BACK`, `AHEAD` and `GAP`; sizes and colours are
value_view.py's.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import PAD, SLATE, box_row, draw_int, look

BACK, AHEAD = '<', '>'          # the step buttons' captions
GAP = 4.0                       # pixels between the controls of the line


@gui(listen=(), width=None, height=None)
def count(input_value: str, width=0.0, height=0.0, canvas=None):
    """A dim caption as wide as its text: the "of 12" after the number."""
    label = imgui.core._box_text(input_value).x
    if canvas.width is None:
        width = min(width, label + 2.0 * PAD)
    if canvas.height is None:
        height = min(height, box_row(0))
    imgui.dummy(width, height)          # the text is a draw list shape: this is what a wrapping size measures
    imgui.get_window_draw_list().add_text(PAD, (height - imgui.core._box_text('', 0).y) * 0.5, look(SLATE).dim,
                                          input_value)


@gui(listen=(), width=None, height=None)
def draw_pager(input_value: int = 1, total=1, width=0.0, height=0.0):
    """Return (changed, page): the page after this run's press or typing, held to 1..total."""
    total = max(1, int(total))
    back, _ = draw_button(BACK, name='back', width=None)
    imgui.same_line(spacing=GAP)
    digits = imgui.core._box_text('0' * len(str(total))).x + 2.0 * PAD   # wide enough for the last page
    edited, page = draw_int(input_value, name='page', width=digits)
    imgui.same_line(spacing=GAP)
    ahead, _ = draw_button(AHEAD, name='ahead', width=None)
    imgui.same_line(spacing=GAP)
    count(f'of {total}', name='count')
    page += ahead - back
    page = min(max(page, 1), total)
    return page != input_value, page
