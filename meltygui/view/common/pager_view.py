"""A pager: the page shown out of `total`, between a back and a forward button, on one row.

    changed, Results.page = draw_pager(Results.page, total=pages, name='page')

Pages count from 1. The number is `draw_int` (value_view.py): click it and type a page to jump
there, or drag it sideways to sweep through them. What comes back is always a page in 1..total, so
when `total` shrinks under the page shown the pager returns (True, total) and the caller follows.

The levers: `BACK` / `NEXT` are the buttons' labels, `OF` the count after the number, `GAP` the
room between the parts. Colours and sizes are those of value_view.py and button_view.py.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.value_view import PAD, SLATE, draw_int, high, look

BACK = '<'
NEXT = '>'
OF = 'of {}'
GAP = 4.0


def wide(text):
    return imgui.core._box_text(text).x


@gui(height=None)
def draw_pager(input_value: int, total=1, editable=True, width=0.0, height=0.0, canvas=None):
    """Returns (True, page) in the run it changed. Width fills by default, height wraps; a wrapping
    width is the two buttons, a number wide enough for `total` and the count."""
    height = high(height, canvas)
    last = max(int(total), 1)
    page = min(max(int(input_value), 1), last)
    count = OF.format(last)
    button = max(wide(BACK), wide(NEXT)) + 2.0 * PAD
    label = wide(count) + PAD
    sides = (2.0 * (button + GAP) if editable else 0.0) + label
    if canvas.width is None:
        width = min(width, sides + wide(str(last)) + 2.0 * PAD)
    field = max(width - sides, 1.0)
    left = button + GAP if editable else 0.0
    back = forward = False
    if editable:
        back, _ = draw_button(BACK, name='back', left=0.0, top=0.0, width=button, height=height)
    _, typed = draw_int(page, name='page', editable=editable, left=left, top=0.0, width=field, height=height)
    if editable:
        forward, _ = draw_button(NEXT, name='next', left=width - button, top=0.0, width=button, height=height)
    draw_list = imgui.get_window_draw_list()
    draw_list.add_text(left + field + PAD, (height - imgui.core._box_text(count).y) * 0.5, look(SLATE).dim, count)
    # A step moves from the page the field just committed (docs/GUI_VIEW_GUIDE.md, "Controls on one line").
    page = typed - back + forward
    page = min(max(page, 1), last)
    return page != input_value, page
