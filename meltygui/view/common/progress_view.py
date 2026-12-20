"""A progress bar: the completed share of a job, 0 to 1, read only.

    draw_progress(job.done, key=job.id)                 # fills across, as high as a value view
    draw_progress(.4, width=None)                       # WIDE across

The track is a field's fill (`look(TINT).field`), the completed part `DONE`; both are opaque fills, so
a style reaches them: `with style(inside={draw_progress: style(background=.1, radius=lambda: 0)}):`.
A value outside 0 to 1 fills to the nearest end and keeps its own number in the text; None or
NaN draws the empty track with no text. Colours, sizes and the text format are the levers below.
"""
import math

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import FLOAT, PAD, box, box_row, look

TINT = FLOAT                    # the tint the track, its outline and the text are made from
DONE = (0., .34, .42, 1.)       # the completed part's fill
WIDE = 160.                     # width of a bar that wraps
SHOWN = '.0%'                   # how the share is written on the bar


@gui(listen=(), height=None)
def draw_progress(input_value: float = 0., width=0., height=0., canvas=None):
    """The share `input_value` of the width filled. Width fills by default, height wraps."""
    if canvas.width is None:
        width = min(width, WIDE)
    if canvas.height is None:
        height = min(height, box_row())
    if canvas.width is None or canvas.height is None:
        imgui.dummy(width, height)      # the bar is a draw list shape: this is what a wrapping size measures
    share = input_value if isinstance(input_value, (int, float)) and not math.isnan(input_value) else None
    table = look(TINT)
    draw_list = imgui.get_window_draw_list()
    y = box(draw_list, table, width, height)
    if share is None:
        return
    done = width * min(max(share, 0.), 1.)
    if done > 0.:
        draw_list.push_clip_rect(0., 0., done, height, True)
        box(draw_list, table, width, height, DONE)
        draw_list.pop_clip_rect()
    text = format(share, SHOWN)
    x = max((width - imgui.core._box_text(text).x) * .5, PAD)
    draw_list.push_clip_rect(0., 0., width, height, True)
    draw_list.add_text(x, y, table.text, text)
    draw_list.pop_clip_rect()
