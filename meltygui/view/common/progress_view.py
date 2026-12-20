"""A progress bar: the completed share of a job, 0 to 1.

    draw_progress(job.done, key=job.id)                 # fills across, as high as its text
    draw_progress(0.4, width=None)                      # as wide as its label

Read only: a left drag on it moves the window. Out of range values draw a clamped bar under the
true label (1.2 shows a full bar and 120%). None or NaN is not started yet: an empty track, no label.

Style it from outside. The track is a fill and the bar a fill inside it, so a list steps them:
    with style(inside={draw_progress: style(background=[0, (0, .2, 0)], radius=lambda: 2)}):
A string selector picks one job by its key: `inside={'render': style(...)}`.
Levers: `look(TINT)` for the track, `BAR`, the format in `label`.
"""
import math

import meltygui_imgui as imgui

from meltygui import gui
from meltygui.view.common.value_view import FLOAT, PAD, ROUND, box, box_row, look

TINT = FLOAT                    # the tint the track and label are made from
BAR = (*FLOAT, 1.0)             # the bar's fill


def label(share):
    """What the bar says: whole percent, rounded down, so 100% means done."""
    return f'{math.floor(share * 100 + 1e-9):d}%' if math.isfinite(share) else f'{share:%}'


@gui(listen=(), height=None)
def draw_progress(input_value: float = None, width=0.0, height=0.0, canvas=None):
    known = input_value is not None and not math.isnan(input_value)
    text = label(input_value) if known else ''
    wide = imgui.core._box_text(label(1.0)).x       # the widest common label, so wrapped bars line up
    if canvas.width is None:
        width = min(width, max(wide, imgui.core._box_text(text).x) + 2.0 * PAD)
    if canvas.height is None:
        height = min(height, box_row())
    imgui.dummy(width, height)          # the shapes below are draw list shapes: this is what a wrapping size measures
    table = look(TINT)
    draw_list = imgui.get_window_draw_list()
    y = box(draw_list, table, width, height)
    if not known:
        return
    filled = width * min(max(input_value, 0.0), 1.0)
    x = max((width - imgui.core._box_text(text).x) * 0.5, PAD)
    draw_list.push_clip_rect(filled, 0.0, width, height, True)      # the label on the track
    draw_list.add_text(x, y, table.text, text)
    draw_list.pop_clip_rect()
    if filled > 0.0:
        draw_list.add_rect_filled(0.0, 0.0, filled, height, BAR, ROUND)
        draw_list.push_clip_rect(0.0, 0.0, filled, height, True)    # the label on the bar, in the track's colour
        draw_list.add_text(x, y, table.field, text)
        draw_list.pop_clip_rect()
