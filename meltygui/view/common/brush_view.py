"""A brush over the whole history of some series: see where things happen, narrow to one, get back.

    changed, span = draw_brush(span, series=chosen)

`series` maps a name to equal-length floats, one per zero-based step. `span` is an inclusive pair
of steps, `None` for all of them, and the edit comes back as a pair of ints. The curves are
`draw_overview` (overview_view.py), the gestures `draw_span` (span_view.py): drag out a new interval,
drag an edge or the interval, double click for the whole. Its labels are the levers below.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.overview_view import draw_overview
from meltygui.view.common.span_view import draw_span
from meltygui.view.common.value_view import PAD, SLATE, look

GAP = 4.0                       # between an edge of the interval and its step label


@gui(listen=())
def marks(input_value: tuple, count=0, width=0.0, height=0.0):
    """The first and last step of the interval, outside it where there is room, above the curves."""
    if count <= 0 or width < 1.0:
        return
    first, last = sorted(min(max(int(step), 0), count - 1) for step in input_value)
    ink = look(SLATE).text
    draw_list = imgui.get_window_draw_list()
    y = height - imgui.get_text_line_height() - 1.0
    text = str(first)
    wide = imgui.calc_text_size(text).x
    x = first / count * width - GAP - wide
    draw_list.add_text(min(max(x, PAD * 0.5), width - wide), y, ink, text)
    if last != first:
        text = str(last)
        wide = imgui.calc_text_size(text).x
        x = (last + 1) / count * width + GAP
        draw_list.add_text(max(min(x, width - wide - PAD * 0.5), 0.0), y, ink, text)


@gui(listen=())
def draw_brush(input_value: tuple = None, series=None, width=0.0, height=0.0):
    """Return (changed, (first, last)): the inclusive steps of `series` the brush holds."""
    count = max(map(len, series.values()), default=0) if series else 0
    draw_overview(series or {}, name='curves', left=0.0, top=0.0, width=width, height=height)
    shown = (0, count - 1) if input_value is None else tuple(input_value)
    marks(shown, count=count, name='marks', left=0.0, top=0.0, width=width, height=height)
    # Last, so it is the one under the pointer: a passive view above it would take the press.
    return draw_span(input_value, count=count, name='span', left=0.0, top=0.0, width=width, height=height)
