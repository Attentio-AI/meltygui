"""The detail of an interval, zoomed and panned by hand: the partner of `draw_brush` on the same span.

    _, span = draw_zoom(span, series=chosen)        # span: (first, last) zero-based steps, None for all

- Turn the wheel to narrow or widen the interval around the step under the pointer.
- Drag to pan it. A double click goes to the whole history.

Returns `(changed, (first, last))`. A list span is edited in place.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.axis_view import draw_axis
from meltygui.view.common.brush_view import BACKGROUND, length, ordered
from meltygui.view.common.lines_view import draw_lines
from meltygui.view.common.value_view import row

KEEP = 0.8                      # the share of the steps one wheel step in keeps


def zoom(span, n, at, turns):
    """`span` narrowed (turns > 0) or widened around the fractional step `at`, which stays where it is
    on screen. Every turn changes it by a step at least, down to one step and up to all n."""
    first, last = span
    count = last - first + 1
    wanted = min(max(round(count * KEEP ** turns), 1), n)
    if wanted == count:
        wanted = min(max(count - (1 if turns > 0 else -1), 1), n)
    start = round(at - (at - first) * wanted / count)
    start = min(max(start, 0), n - wanted)
    return start, start + wanted - 1


@gui(min_height=24.0, no_save=('grab',))
def draw_zoom(input_value=None, series=None, grab=None, width=0.0, height=0.0, event=None, draw_state=None):
    """Zoom (wheel) and pan (drag) an inclusive (first, last) interval of `series` ({name: floats}),
    drawn below it. Returns (changed, (first, last))."""
    pressed = event.left_mouse_down()
    dragged = event.left_mouse_drag()
    turns = event.mouse_wheel()
    event.mouse_moved()                 # the wheel does not say where the pointer is: its last move does
    n = length(series)
    imgui.get_window_draw_list().add_rect_filled(0.0, 0.0, width, height, BACKGROUND, 4.0)
    if n == 0 or width <= 0.0:
        return False, input_value
    first, last = shown = ordered(input_value, n)
    cell = width / (last - first + 1)
    if pressed:
        draw_state.grab = grab = shown
        if event.clicks == 2:
            first, last = 0, n - 1
    elif dragged and grab is not None:
        shift = -round(event.total_dx / (width / (grab[1] - grab[0] + 1)))
        shift = min(max(shift, -grab[0]), n - 1 - grab[1])
        first, last = grab[0] + shift, grab[1] + shift
    if turns:
        first, last = zoom((first, last), n, first + min(max(event.x, 0.0), width) / cell, turns)

    value = (first, last)
    span = input_value if value == shown else value     # the caller's object while it holds: the curves stay drawn
    plot = max(height - row(), 0.0)
    draw_lines(series, span=span, name='curves', left=0.0, top=0.0, width=width, height=plot)
    draw_axis(value if span is None else span, name='axis', left=0.0, top=plot, width=width)
    if value == shown:
        return False, input_value if input_value is not None else value
    if isinstance(input_value, list):
        input_value[:] = value
        return True, input_value
    return True, value
