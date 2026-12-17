"""A progress bar: a track and the share of it that is done.

    draw_progress(job.fraction, key=job.id)                  # fills the row, as high as a thin bar
    draw_progress(0.4, width=None)                            # WIDE pixels at the UI font
    with style(background=(0.0, 0.3, 0.6), radius=4):         # restyled from the caller
        draw_progress(0.4)

The fraction is drawn, never changed: below 0 and NaN are an empty track, above 1 a full one.
The view keeps no state and listens to nothing, so a list of them reorders by `key=` and rests
the frame its value stops changing.

The track and the fill are two fills of one box, the fill on top, so a caller's `style` reaches
both and a rule with `parent` and `delta` sees the track under the fill. The track is
`look(TINT).field` of the value views (value_view.py), the fill is FILL.
"""
import math

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import BOOL, ROUND, ROW, look, row

TINT = BOOL                     # the tint the track is made from (`look(TINT).field`)
FILL = (0.05, 0.62, 1.25)       # the done share, extended sRGB: above 1.0 glows on an HDR display
THICK = 0.4                     # a wrapping bar's height, as a share of a value view's row
WIDE = 160.0                    # a wrapping bar's width at the UI font, scaled with the font


@gui(listen=(), height=None)
def draw_progress(input_value: float = 0.0, width=0.0, height=0.0, canvas=None):
    """Draw `input_value` (0.0 to 1.0) as the filled share of a bar. Width fills by default,
    height wraps to a thin bar; both follow the font in force."""
    line = row()
    if canvas.width is None:
        width = min(width, WIDE * line / ROW)
    if canvas.height is None:
        height = min(height, -(-line * THICK // 1.0))
    imgui.dummy(width, height)          # what a wrapping size measures
    share = input_value or 0.0
    if not share > 0.0:                 # NaN and below 0 are an empty track
        share = 0.0
    share = min(share, 1.0)
    table = look(TINT)
    radius = min(ROUND, height * 0.5)
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(0.0, 0.0, width, height, table.field, radius)
    if share > 0.0:
        # The whole bar's shape cut at the share: a small share keeps the left end's curve.
        draw_list.push_clip_rect(0.0, 0.0, math.ceil(width * share), height, True)
        draw_list.add_rect_filled(0.0, 0.0, width, height, FILL, radius)
        draw_list.pop_clip_rect()
