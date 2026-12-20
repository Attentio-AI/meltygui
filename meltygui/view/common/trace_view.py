"""Compare curves over an inclusive interval and scrub to a step to read their exact values.

    _, state.step = draw_trace(state.step, series=chosen, span=(lo, hi))

`series` is a dict name -> equal-length floats, `span` the inclusive steps shown (None: all).
A press or drag on the curves moves the step there; Left and Right step by one, with Shift by
`LEAP`, Home and End go to the ends of the span. A step outside the span is brought to its edge. The readout beside the curves shows every
value at the step. Levers: `SHARE` of the width the values may take, `GAP` between the parts.
"""
import meltygui.core.windowing.window_constants as glfw
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.lines_view import draw_cursor, draw_lines, step_at, whole
from meltygui.view.common.readout_view import draw_readout, wide
from meltygui.view.common.ruler_view import TICK, draw_ruler
import meltygui_imgui as imgui

SHARE = 0.4                     # the values beside the curves take their width, at most this share
GAP = 8.0                       # between the curves and the values
LEAP = 10                       # steps per Shift+Left / Shift+Right


@gui
def draw_trace(input_value: int = 0, series=None, span=None, width=0.0, height=0.0, event=None):
    """Returns (changed, step): the step a press, a drag or a key moved to."""
    pressed = event.left_mouse_down()
    dragged = event.left_mouse_drag()
    keys = event.keys()
    series = series or {}
    span = span or whole(series)
    side = min(wide(series), width * SHARE)
    across = max(width - side - GAP, 1.0)
    ruler = TICK + imgui.core._box_text().y
    tall = max(height - ruler, 1.0)
    event.reach(0.0, 0.0, across, tall)
    step = input_value
    if span is not None:
        lo, hi = span
        step = min(max(step, lo), hi)           # a span that leaves the step out brings it in
        if pressed or dragged:
            step = step_at(event.x, span, across)
        for key, mods in keys:
            leap = LEAP if mods & glfw.MOD_SHIFT else 1
            if key == glfw.KEY_LEFT:
                step = max(step - leap, lo)
            elif key == glfw.KEY_RIGHT:
                step = min(step + leap, hi)
            elif key == glfw.KEY_HOME:
                step = lo
            elif key == glfw.KEY_END:
                step = hi
    draw_lines(series, name='lines', span=span, left=0.0, top=0.0, width=across, height=tall)
    draw_cursor(step, name='cursor', series=series, span=span, left=0.0, top=0.0, width=across, height=tall)
    draw_ruler(span, name='ruler', left=0.0, top=tall, width=across, height=ruler)
    draw_readout(series, name='readout', step=step, left=across + GAP, top=0.0, width=side, height=height)
    return step != input_value, step
