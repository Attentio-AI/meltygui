"""Compare runs over an interval and read them at one step.

    _, state.step = draw_trace(state.step, series=chosen, span=(lo, hi))

The curves fill the left, the step axis runs under them and the exact values at the step stand in a
column on the right. Press or drag over the curves to scrub; after a press Left and Right move one
step, Home and End go to the ends of the span. Hovering a run in the column draws it bold.
Levers: `SIDE` (the column's width), `GAP`, and `CURSOR` (the scrub line's colour).
"""
import meltygui.core.windowing.window_constants as glfw
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.axis_view import TICK, draw_axis
from meltygui.view.common.lines_view import draw_lines, level
from meltygui.view.common.readout_view import draw_readout
from meltygui.view.common.series_view import bounds, ink, place, step_at
from meltygui.view.common.value_view import row

SIDE = 300.                     # the readout column, at most this share of the width below
SHARE = .35
GAP = 8.
CURSOR = (1., 1., 1., .55)
DOT = 3.5


def longest(series):
    return max((len(values) for values in series.values()), default=0)


def within(span, series):
    """`span` as ints inside the steps of `series`; None is all of them."""
    last = max(longest(series) - 1, 0)
    if span is None:
        return 0, last
    lo, hi = sorted((int(span[0]), int(span[1])))
    lo = min(max(lo, 0), last)
    return lo, min(max(hi, lo), last)


@gui(cursor=mouse_cursor.RESIZE_EW)
def scrub(input_value: int, series=None, span=(0, 0), low=0., high=1., width=0., height=0., event=None):
    """The step under the pointer while the left button is held, and the arrows after a press.
    Draws the line at the step and a dot on each curve."""
    step = input_value
    if event.left_mouse_down() or event.left_mouse_drag():
        step = step_at(event.x, span, width)
    for key, _ in event.keys():
        if key == glfw.KEY_LEFT:
            step -= 1
        elif key == glfw.KEY_RIGHT:
            step += 1
        elif key == glfw.KEY_HOME:
            step = span[0]
        elif key == glfw.KEY_END:
            step = span[1]
    if step != input_value:
        step = min(max(step, span[0]), span[1])
    ink_ = imgui.get_window_draw_list()
    lo, hi = span
    if series and lo <= step <= hi:
        x = place(step, span, width)
        ink_.add_line(x, 0., x, height, CURSOR, 1.)
        for name, values in series.items():
            if step < len(values) and values[step] == values[step] and abs(values[step]) != float('inf'):
                ink_.add_circle_filled(x, level(values[step], (low, high), height), DOT, ink(name))
    return step != input_value, step


@gui(no_save=('hot',))
def draw_trace(input_value: int = 0, series=None, span=None, hot=None, width=0., height=0., draw_state=None):
    """Returns (changed, step). `series` is {name: floats}, `span` the inclusive (lo, hi) shown;
    None shows every step. The step may lie outside the span: its values still show, the line not."""
    series = series or {}
    span = within(span, series)
    step = int(input_value or 0)
    side = min(SIDE, width * SHARE)
    plot = max(width - side - GAP, 1.)
    axis = row() + TICK
    tall = max(height - axis, 1.)
    low, high = bounds(series, span)
    # The column first: the run it highlights is drawn bold in the same run.
    _, hot = draw_readout(hot, name='readout', series=series, step=step, left=plot + GAP, top=0., width=side, height=None)
    draw_state.hot = hot
    draw_lines(series, name='lines', span=span, bounds=(low, high), bold=hot, left=0., top=0., width=plot, height=tall)
    changed, step = scrub(step, name='scrub', series=series, span=span, low=low, high=high,
                          left=0., top=0., width=plot, height=tall)
    draw_axis(span, name='axis', left=0., top=tall, width=plot, height=axis)
    return changed, step
