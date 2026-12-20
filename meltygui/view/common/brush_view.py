"""The whole training history in a shallow strip, and the interval the main view shows.

    _, state.span = draw_brush(state.span, series=chosen)

Drag the window to move it, its edges to resize, sweep outside it for a new one, wheel to zoom
around the pointer, double-click for the whole history again. Levers: the gestures are in
range_view.py, the curves in lines_view.py, the axis in axis_view.py.
"""
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.axis_view import TICK, draw_axis
from meltygui.view.common.lines_view import draw_lines
from meltygui.view.common.range_view import draw_range
from meltygui.view.common.trace_view import longest
from meltygui.view.common.value_view import row


@gui
def draw_brush(input_value: tuple = None, series=None, width=0., height=0.):
    """Returns (changed, (lo, hi)): inclusive integer steps inside the history of `series`.
    None selects the whole history. Unedited, `input_value` comes back unchanged."""
    series = series or {}
    whole = (0, max(longest(series) - 1, 0))
    axis = row() + TICK
    tall = max(height - axis, 1.)
    draw_lines(series, name='lines', span=whole, left=0., top=0., width=width, height=tall)
    changed, span = draw_range(input_value, name='range', limits=whole, left=0., top=0., width=width, height=tall)
    draw_axis(whole, name='axis', left=0., top=tall, width=width, height=axis)
    # Unedited, the caller's span comes back as it was: an empty or shorter history must not overwrite it.
    return changed, span if changed else input_value
