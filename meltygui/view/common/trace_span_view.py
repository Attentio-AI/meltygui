"""An overview of whole series with a window over the span to steer it.

    _, span = draw_trace_span(span, series=chosen)
    _, step = draw_trace(step, series=chosen, span=span)

Drag inside the window to pan, drag one of its edges to move that end, press outside to move the
window there, turn the wheel to zoom around its middle, double-click for every step. Returns
(changed, (lo, hi)), inclusive. Levers: STRIP (wrapped height), GRIP (edge reach), ZOOM (per notch).
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.curves_view import INSET, Plot, tint
from meltygui.view.common.value_view import ROUND, SLATE, look

STRIP = 56.                      # height when it wraps
GRIP = 6.                        # pixels either side of an edge that drag that edge
ZOOM = .8                        # share of the span kept per wheel notch
SHADE = (0., 0., 0., .55)        # over the steps outside the span


def clamp(lo, hi, last):
    """The span (lo, hi) as ints inside 0..last, at least one step wide when there is room."""
    lo, hi = int(round(min(lo, hi))), int(round(max(lo, hi)))
    width = min(max(hi - lo, 1 if last else 0), last)
    lo = min(max(lo, 0), last - width)
    return lo, lo + width


@gui(height=None, cursor=mouse_cursor.RESIZE_EW, no_save=('plot', 'grab'))
def draw_trace_span(input_value: tuple = None, series=None, plot: Plot = None, grab: tuple = None,
              width=0.0, height=0.0, canvas=None, event=None, draw_state=None):
    """Steer the inclusive span (lo, hi) over `series` (name -> values). None means every step."""
    pressed = event.left_mouse_down()
    dragged = event.left_mouse_drag()
    double = event.left_mouse_double_clicked()
    wheel = event.mouse_wheel()
    if plot is None:
        plot = draw_state.plot = Plot()
    if canvas.height is None:
        height = min(height, STRIP)
    imgui.dummy(width, height)

    series = series or {}
    last = max((len(values) for values in series.values()), default=1) - 1
    x0, x1, y0, y1 = INSET, max(width - INSET, INSET + 1.), INSET, max(height - INSET, INSET + 1.)
    scale = last / (x1 - x0)                    # steps per pixel
    lo, hi = start = clamp(*(input_value or (0, last)), last)
    span = start

    def at(step):
        return x0 + step / scale if scale else (x0 + x1) / 2

    if double:
        span = 0, last
    elif pressed:
        a, b = at(lo), at(hi)
        mode = 'lo' if abs(event.x - a) <= GRIP else 'hi' if abs(event.x - b) <= GRIP else 'pan'
        if mode == 'pan' and not a < event.x < b:           # outside: center the window on the press
            half = (hi - lo) / 2
            span = clamp((event.x - x0) * scale - half, (event.x - x0) * scale + half, last)
        draw_state.grab = grab = (mode, *span)
    elif dragged and grab:
        mode, start_lo, start_hi = grab
        move = event.total_dx * scale
        if mode == 'pan':
            span = clamp(start_lo + move, start_hi + move, last)
        elif mode == 'lo':
            span = clamp(min(start_lo + move, start_hi - 1), start_hi, last)
        else:
            span = clamp(start_lo, max(start_hi + move, start_lo + 1), last)
    if wheel and event.wheel_y:
        center = (lo + hi) / 2      # the pointer once a wheel event carries it (test_trace_span_view.py, xfail)
        keep = ZOOM ** event.wheel_y
        span = clamp(center - (center - lo) * keep, center + (hi - center) * keep, last)
    lo, hi = span

    colors = look(SLATE)
    ink = imgui.get_window_draw_list()
    ink.add_rect_filled(0., 0., width, height, colors.field, ROUND)
    ink.push_clip_rect(0., 0., width, height, True)
    if series:
        plot.fit(series, 0, last, x0, x1, y0, y1)
        for name, row in plot.rows.items():
            color = tint(name)
            for line in row.lines:      # segments: joined add_polyline draws with gaps (examples/polyline_gaps.py)
                for (ax, ay), (bx, by) in zip(line, line[1:]):
                    ink.add_line(ax, ay, bx, by, color, 1.)
        a, b = at(lo), at(hi)
        ink.add_rect_filled(0., 0., a, height, SHADE)
        ink.add_rect_filled(b, 0., width, height, SHADE)
        ink.add_rect(a, .5, b, height - .5, colors.caret, 0., 0, 1.5)
    ink.pop_clip_rect()
    return span != start, span
