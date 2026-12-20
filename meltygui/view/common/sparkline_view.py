"""A sparkline: a series as a thin curve, read only.

    draw_sparkline(losses, key=name, span=(0.0, 3.0), mark=step, left=8.0, top=8.0, width=120.0, height=24.0)

- `input_value`: a sequence of floats (tuple, list, 1-D array or tensor); step i is the i-th point,
  the first at the left edge, the last at the right.
- `span=(low, high)`: one y scale for many rows, outside it the curve is clipped. None: its own range.
- `mark`: a step to point at, with a line and a dot. `color`: RGB or RGBA, above 1.0 stays (HDR).
- Non-finite values are gaps. More steps than pixels are drawn as one min/max pair per pixel.

Height wraps to `row()` unless given. The levers are the constants below.
"""
from math import isfinite

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import SLATE, high, look

INSET = 2.                      # space above and below the curve
THICK = 1.                      # the curve's width in pixels
DOT = 2.                        # radius of the dot at the mark and of a lone value
GUIDE = .5                      # the mark's line: its share of the curve's alpha
REACH = 1e4                     # points are kept this far from the box, the clip rect hides the rest


def values_of(series):
    series = series.tolist() if hasattr(series, 'tolist') else series
    return series if isinstance(series, (list, tuple)) else list(series)


def buckets(values, cols):
    """The (x share, low, high) of every column with a finite value, None between gaps: one
    pass, and C speed slices while the series has no non-finite value."""
    n = len(values)
    clean = isfinite(sum(values))               # a nan or inf anywhere spoils the sum
    out, last = [], max(n, 2) - 1
    if n <= cols:
        for i, v in enumerate(values):
            out.append((i / last if n > 1 else .5, v, v) if clean or isfinite(v) else None)
        return out
    for c in range(cols):
        part = values[c * n // cols:(c + 1) * n // cols]
        if not clean:
            part = [v for v in part if isfinite(v)]
        out.append((c / (cols - 1), min(part), max(part)) if part else None)
    return out


@gui(listen=(), height=None)
def draw_sparkline(input_value: tuple = (), span=None, mark=None, color=None, width=0.0, height=0.0, canvas=None):
    """The series `input_value` as a curve over the whole view, on `span` (low, high) or its own range."""
    height = high(height, canvas)
    values = values_of(input_value)
    if not len(values) or width <= 0.:
        return
    cols = max(2, int(width))
    columns = buckets(values, cols)
    if span is None:
        finite = [(b[1], b[2]) for b in columns if b]
        if not finite:
            return
        low, top = min(f[0] for f in finite), max(f[1] for f in finite)
    else:
        low, top = span
    inner = height - 2. * INSET
    scale = inner / (top - low) if top > low else 0.
    middle = height * .5

    def y_of(v):
        y = height - INSET - (v - low) * scale if scale else middle
        return min(max(y, -REACH), REACH)

    paint = tuple(color) if color is not None else look(SLATE).text
    draw_list = imgui.get_window_draw_list()
    draw_list.push_clip_rect(0., 0., width, height, True)
    run = []
    for b in columns + [None]:
        if b is None:
            if len(run) > 1:
                # One line per segment: add_polyline drops segments on the desktop renderer.
                for (x0, y0), (x1, y1) in zip(run, run[1:]):
                    draw_list.add_line(x0, y0, x1, y1, paint, THICK)
            elif run:
                draw_list.add_circle_filled(*run[0], DOT, paint)
            run = []
            continue
        x = b[0] * width
        run.append((x, y_of(b[1])))
        if b[2] != b[1]:
            run.append((x, y_of(b[2])))
    if mark is not None and 0 <= mark < len(values):
        x = mark / (len(values) - 1) * width if len(values) > 1 else width * .5
        guide = (*paint[:3], (paint[3] if len(paint) > 3 else 1.) * GUIDE)
        draw_list.add_line(x, 0., x, height, guide, THICK)
        if isfinite(values[mark]):
            draw_list.add_circle_filled(x, y_of(values[mark]), DOT, paint)
    draw_list.pop_clip_rect()
