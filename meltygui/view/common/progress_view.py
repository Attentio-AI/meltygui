"""A progress bar: the completed share of a job, 0.0 to 1.0.

    draw_progress(job.done, key=job.id, width=200.0)

    with style(background=(0.1, -0.1, -0.1)):      # styled from outside, like any fill
        draw_progress(0.4, name='late')

The bar is a fill on the track, so a `style` rule on the call reaches both: a relative
`background` shifts each from what is beneath it, `radius` rounds both. A share below 0 or
above 1 draws an empty or full bar and keeps its own number in the label. It takes no input:
a left drag on it moves the window. Colours are `look(TINT)` (value_view.py); the levers are below.
"""
import math

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import FLOAT, ROUND, box, high, look

TINT = FLOAT                    # the track is look(TINT).field, the bar this colour itself
TEXT = (0.95, 0.97, 1.0)        # the label, readable on the bar and on the track
INSET = 2.0                     # pixels between the track's edge and the bar
DIGITS = '.0%'                  # how the share is written; '' hides the label


def share(value):
    """The part of the track the bar covers: the value held to 0..1, NaN as 0."""
    if math.isnan(value):
        return 0.0
    return min(max(value, 0.0), 1.0)


@gui(listen=(), height=None)
def draw_progress(input_value: float = 0.0, width=0.0, height=0.0, canvas=None):
    """Show `input_value`, the done share of a job, as a bar. Width fills by default, height is
    a row. Read only: returns nothing, the caller gets (False, value)."""
    height = high(height, canvas)
    if canvas.width is None:
        width = min(width, imgui.calc_text_size('100%').x + 4.0 * INSET)
        imgui.dummy(width, 0.0)
    table = look(TINT)
    draw_list = imgui.get_window_draw_list()
    y = box(draw_list, table, width, height)
    span = (width - 2.0 * INSET) * share(input_value)
    if span > 0.0:
        draw_list.add_rect_filled(INSET, INSET, INSET + span, height - INSET, (*TINT, 1.0), max(ROUND - INSET, 0.0))
    if DIGITS:
        label = format(input_value, DIGITS)
        x = (width - imgui.calc_text_size(label).x) * 0.5
        draw_list.push_clip_rect(0.0, 0.0, width, height, True)
        draw_list.add_text(x, y, TEXT, label)
        draw_list.pop_clip_rect()
