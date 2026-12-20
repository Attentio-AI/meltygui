"""The brush demo, and the detail plot zooms where you point: what the overview is too coarse for.

    .venv/bin/python examples/brush_zoom_demo.py

The overview is `draw_brush` as in brush_demo.py: sweep, drag the band or an edge, double-click for
the whole. In the large plot turn the wheel to narrow or widen the interval around the pointer,
drag to pan it, double-click for the whole. The band in the overview follows. Kept in Zoomed.pkl.
"""
from functools import lru_cache

from meltygui import gui, os_window, rows, save
from meltygui.rust import draw_brush, draw_lines, draw_tabs
from meltygui.view.common.brush_view import EMPTY, steps
from meltygui.view.common.range_view import clamp
from training_runs import NAMES, RUNS

ZOOM = 0.8                      # share of the interval one wheel step in keeps
NARROWEST = 8                   # fewest steps the wheel narrows to


@save
class Zoomed:
    picked = ['spike', 'restart']
    span = None


class Pan:
    def __init__(self):
        self.start = None           # the span at the press


@lru_cache(maxsize=32)
def chosen(names):
    """The selected subset as one dict per selection: a stable object keeps the plots idle."""
    return {name: RUNS[name] for name in names if name in RUNS}


@gui(no_save=('pan',))
def detail(input_value: object, pan: Pan, series=None, width=0.0, height=0.0, event=None):
    """The series over `input_value`: the wheel zooms it around the pointer, a drag pans it."""
    turned, down, moving = event.mouse_wheel(), event.left_mouse_down(), event.left_mouse_drag()
    double = event.left_mouse_double_clicked()
    event.mouse_moved()             # the wheel does not say where the pointer is: the moves do
    draw_lines(series or EMPTY, span=input_value, left=0.0, top=0.0, width=width, height=height)
    count = steps(series)
    if count < 1 or width < 1.0:
        return False, input_value
    lo, hi = span = clamp(input_value, count - 1)
    shown = hi - lo + 1
    if double:
        span = (0, count - 1)
    elif turned:
        at = lo + min(max(event.x / width, 0.0), 1.0) * shown
        keep = min(max(round(shown * ZOOM ** turned), NARROWEST), count)
        first = min(max(round(at - (at - lo) * keep / shown), 0), count - keep)
        span = (first, first + keep - 1)
    elif down:
        pan.start = span
    elif moving and pan.start:
        first, last = pan.start
        length = last - first + 1
        first = min(max(first - round(event.total_dx / width * length), 0), count - length)
        span = (first, first + length - 1)
    if span == clamp(input_value, count - 1):
        return False, input_value
    return True, span


@os_window(name='Brush zoom demo', width=1200, height=640)
def brush_zoom_demo():
    series = chosen(tuple(Zoomed.picked))
    with rows(('runs', 'brush', 'detail'), fixed=(34, 80, None), padding=6) as layout:
        with layout.cell('runs'):
            draw_tabs(Zoomed.picked, options=NAMES, width=None)
        with layout.cell('brush'):
            _, Zoomed.span = draw_brush(Zoomed.span, series=series)
        with layout.cell('detail'):
            _, Zoomed.span = detail(Zoomed.span, series=series)
