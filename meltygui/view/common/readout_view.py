"""A read only legend of the exact values of named series at one step.

    draw_readout({'loss': 0.25, 'lr': 1e-4, 'acc': None})

One row per entry: a colour swatch (`tone(name)`), the name, and the value right aligned.
Fills across and wraps its height to the rows; an empty dict wraps to zero height.
`text(value)` is the string shown. Sizes and colours are the levers of value_view.py.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.steps import tone
from meltygui.view.common.value_view import PAD, SLATE, look, row

SWATCH = 8.                      # side of the colour swatch
DASH = '-'                       # what a missing value shows as


def text(value):
    """The string shown for `value`: the shortest exact repr of the float, `nan` and `inf` as is."""
    return DASH if value is None else repr(float(value))


@gui(listen=(), height=None)
def draw_readout(input_value: dict = None, width=0., height=0., canvas=None):
    """Read only; returns nothing. Wraps its height to `row()` per entry."""
    values = input_value or {}
    line = row()
    imgui.dummy(width, min(height, line * len(values)) if canvas.height is None else 0.)
    if not values:
        return
    draw_list = imgui.get_window_draw_list()
    table = look(SLATE)
    inset = line * .5 - SWATCH * .5
    left = PAD + SWATCH + PAD       # where a name starts
    for index, (name, value) in enumerate(values.items()):
        top = index * line
        if top >= height:
            break
        shown = text(value)
        size = imgui.calc_text_size(shown).x
        # Text is placed by its top: centre it in the row.
        y = top + (line - imgui.calc_text_size(shown).y) * .5
        draw_list.add_rect_filled(PAD, top + inset, PAD + SWATCH, top + inset + SWATCH, tone(name), 2.)
        draw_list.push_clip_rect(left, top, max(left, width - PAD - size - PAD), top + line, True)
        draw_list.add_text(left, y, table.text, str(name))
        draw_list.pop_clip_rect()
        draw_list.add_text(max(left, width - PAD - size), y, table.dim if value is None else table.text, shown)
