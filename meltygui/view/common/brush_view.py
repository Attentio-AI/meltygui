"""The whole history of some series with an interval brush on it.

    changed, span = draw_brush(span, series=chosen)

`series` is {name: equal-length tuple of floats}, `span` an inclusive (lo, hi) pair of zero-based
steps or None for all of them. The plot is `draw_lines` (lines_view.py) over every step, the brush
`draw_range` (range_view.py) over the same box: sweep to narrow, drag the band or an edge,
double-click for the whole history. It fills its pane; a wrapping height is SHALLOW.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.lines_view import draw_lines
from meltygui.view.common.range_view import draw_range

SHALLOW = 64.0                  # height when the caller wraps it (height=None)
EMPTY = {}                      # one object: a new {} each run would run the plot again


def steps(series):
    """How many steps the series have: the length of the first."""
    return len(next(iter(series.values()), ())) if series else 0


@gui
def draw_brush(input_value=None, series=None, width=0.0, height=0.0, canvas=None):
    """Narrow an inclusive step interval of `series` and get back to the whole. Returns (changed, span)."""
    if canvas.height is None:
        height = min(height, SHALLOW)
    imgui.dummy(width, height)
    draw_lines(series or EMPTY, left=0.0, top=0.0, width=width, height=height)
    return draw_range(input_value, count=steps(series), left=0.0, top=0.0, width=width, height=height)
