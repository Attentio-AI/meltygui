"""The next step after brush_demo.py: keep narrowing in the detail plot itself.

    .venv/bin/python examples/brush_demo_zoom.py

The strip is the same `draw_brush`. Over the plot below, the wheel narrows around the step under
the pointer (away from you) and widens back (towards you), a left drag slides the interval and a
double click is the whole history again. The strip follows. ZOOM and LEAST are the levers.
"""
from meltygui import gui, os_window, rows, save
from meltygui.core.input import mouse_cursor
from meltygui.rust import draw_brush, draw_overview, draw_tabs

from brush_runs import NAMES, chosen

ZOOM = 0.8                      # length kept per wheel step
LEAST = 2                       # fewest steps a zoom narrows to


@save
class Zoom:
    picked = ['warm restart', 'no clip']
    span = None


class Lens:
    """The interval as floats, so a wheel step back undoes one forward exactly."""
    def __init__(self):
        self.span = None        # (first, last) floats
        self.press = None       # the span and step under the pointer at a left press


def whole(count):
    return 0.0, float(count - 1)


def fit(first, last, count):
    """Slide (first, last) inside the steps, shrinking it only when it is longer than all of them."""
    length = min(last - first, count - 1)
    first = min(max(first, 0.0), count - 1 - length)
    return first, first + length


@gui(cursor=mouse_cursor.RESIZE_EW, no_save=('lens',))
def detail(input_value: tuple, lens: Lens, series=None, width=0.0, height=0.0, event=None):
    """The curves of `series` over the span, which the wheel and a left drag edit. Returns (changed, span)."""
    wheel = event.mouse_wheel()
    event.mouse_moved()         # the wheel does not say where the pointer is: a move does
    down = event.left_mouse_down()
    drag = event.left_mouse_drag()
    double = event.left_mouse_double_clicked()
    count = max(map(len, series.values()), default=0) if series else 0
    shown = tuple(input_value) if input_value is not None else (0, count - 1)
    draw_overview(series or {}, span=shown, name='curves', left=0.0, top=0.0, width=width, height=height)
    if count < LEAST or width < 1.0:
        return False, input_value
    if lens.span is None or tuple(round(step) for step in lens.span) != shown:
        lens.span = tuple(map(float, shown))        # the caller moved it: start from there
    first, last = lens.span
    at = first + (event.x / width) * (last - first + 1)
    if double:
        first, last = whole(count)
    elif down:
        lens.press = (first, last, at)
    elif drag and lens.press is not None:
        start, end, held = lens.press
        moved = event.total_dx / width * (end - start + 1)
        first, last = fit(start - moved, end - moved, count)
    if wheel:
        keep = ZOOM ** wheel
        length = max((last - first) * keep, LEAST - 1.0)
        share = (at - first) / max(last - first, 1.0)
        first, last = fit(at - share * length, at - share * length + length, count)
    lens.span = first, last
    span = round(first), round(last)
    return span != shown, span


@os_window
def explorer_zoom():
    with rows(('runs', 'brush', 'detail'), fixed=(40, 72, None)) as frame:
        with frame.cell('runs'):
            _, Zoom.picked = draw_tabs(Zoom.picked, options=NAMES)
        picked = chosen(Zoom.picked)
        with frame.cell('brush'):
            _, Zoom.span = draw_brush(Zoom.span, series=picked)
        with frame.cell('detail'):
            _, Zoom.span = detail(Zoom.span, series=picked)

