"""See the whole training history at once, narrow an inclusive interval around an event and get
back to the whole.

    changed, span = draw_brush(span, series=chosen)

The overview is `draw_lines` over every step, the interval is `draw_span` over it: drag outside
the interval for a new one, inside to move it, at an edge to resize it, double-click for the
whole. `Whole` appears while the interval is narrower than the history.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.lines_view import draw_lines
from meltygui.view.common.span_view import draw_span
from meltygui.view.common.steps import whole
from meltygui.view.common.value_view import PAD

WHOLE = 'Whole'


@gui
def draw_brush(input_value: tuple = None, series=None, width=0., height=0.):
    """Returns (changed, (lo, hi)) with int steps. A missing span is the whole history."""
    series = series or {}
    extent = whole(series)
    span = tuple(input_value) if input_value is not None else extent
    draw_lines(series, name='overview', span=extent, left=0., top=0., width=width, height=height)
    changed, span = draw_span(span, name='span', extent=extent, left=0., top=0., width=width, height=height)
    if span != extent:
        across = imgui.core._box_text(WHOLE).x + 2. * PAD
        reset, _ = draw_button(WHOLE, name='whole', left=width - across - PAD, top=PAD, width=None)
        if reset:
            changed, span = True, extent
    if not changed:
        return False, input_value       # a missing span stays missing, so it follows the history
    return changed, span
