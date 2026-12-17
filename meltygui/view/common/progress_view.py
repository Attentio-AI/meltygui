"""A progress bar: the completed share of a job, 0 to 1, as a fill in a track.

    draw_progress(job.fraction, key=job.id)                 # fills the width, as high as a value row
    draw_progress(0.4, width=120.0, height=6.0)             # a thin bar

It only paints (`listen=()`): it runs when its value changes, never for input, so a left drag on it
moves the window it is in. A value outside 0 to 1 is drawn at the nearest end, NaN as empty; the
value is returned as it came.

Style it from outside like any view: the track and the fill are two fills, the outline a rectangle,
so `style(background=...)`, `style(radius=...)` and `style(outline=...)` around the call, or
`style(inside={draw_progress: style(...)})` around many, reach them. The colours are `look(TINT)` of
the value views (value_view.py), the fill is `FILL`; the levers are below.
"""
import math

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import FLOAT, RING, ROUND, high, look

TINT = FLOAT                    # the tint the track and outline are made from
FILL = (*TINT, 1.0)             # the done share: the tint itself, so it reads against the track


def share(value):
    """The drawn share of `value`: clamped to 0 to 1, NaN as 0."""
    if math.isnan(value):
        return 0.0
    return min(max(float(value), 0.0), 1.0)


@gui(listen=(), height=None)
def draw_progress(input_value: float, width=0.0, height=0.0, canvas=None):
    """Return (False, input_value). Width fills by default, height is a value row."""
    height = high(height, canvas)
    table = look(TINT)
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(0.0, 0.0, width, height, table.field, ROUND)
    # The fill is the whole track's shape clipped at the share, so a short fill keeps the track's round end.
    done = width * share(input_value)
    if done > 0.0:
        draw_list.push_clip_rect(0.0, 0.0, done, height, True)
        draw_list.add_rect_filled(0.0, 0.0, width, height, FILL, ROUND)
        draw_list.pop_clip_rect()
    draw_list.add_rect(0.5, 0.5, width - 0.5, height - 0.5, table.outline, ROUND, 0, RING)
    return False, input_value
