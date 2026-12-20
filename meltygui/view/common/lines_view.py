"""Named curves over an inclusive step interval, read only.

    draw_lines({'loss': (1.0, .8, .5), 'val': (1.1, .9, .7)}, span=(0, 2), marker=1)

`span=None` shows every step; `marker` is a step that gets a vertical line. Steps map to pixels with
`to_x` across the whole box, so an overlay at the same rectangle lines up. `extent(series, span)` is the
padded y range that is drawn. A span with more steps than pixel columns draws min and max per column,
so the cost follows the width. Levers: PAD_Y, GRID, WIDTH, MARKER, LABELS below.
"""
import math

import numpy as np

import meltygui_imgui as imgui
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.steps import tone, ticks, to_x, whole
from meltygui.view.common.value_view import ROUND, SLATE, look

PAD_Y = .06                     # share of the data range added above and below
GRID = 4                        # y gridlines, fewer in a shallow box
GRID_GAP = 36.                  # least pixels between y gridlines
WIDTH = 1.5                     # line width of a series
MARKER = .5                     # alpha of the marker line
LABELS = 3.                     # gap between a label and the box edge
CACHE = {}                      # id(sequence) -> (sequence, array with non-finite values as nan)
SHAPES = {}                     # (id(sequence), first step, span, width) -> (sequence, shape)


def array(values):
    """`values` as floats with nan for every non-finite one, kept while the same sequence is drawn."""
    held = CACHE.get(id(values))
    if held is not None and held[0] is values:
        return held[1]
    if len(CACHE) > 64:
        CACHE.clear()
    data = np.array(values, dtype=np.float64)
    data[~np.isfinite(data)] = np.nan
    CACHE[id(values)] = values, data
    return data


def window(values, span):
    """(first step, array) of what `values` has inside the inclusive `span`."""
    lo, hi = int(span[0]), int(span[1])
    first = max(lo, 0)
    return first, array(values)[first:hi + 1]


def extent(series, span=None):
    """(ymin, ymax) drawn for `series` over `span`: the finite range padded 6%, value +-1 when flat, (0, 1) with no data."""
    span = span or whole(series)
    low, high = math.inf, -math.inf
    for values in series.values():
        part = window(values, span)[1]
        if part.size:
            with np.errstate(all='ignore'):
                a, b = np.fmin.reduce(part), np.fmax.reduce(part)
            if a == a:
                low, high = min(low, a), max(high, b)
    if low > high:
        return 0., 1.
    if low == high:
        return float(low) - 1., float(low) + 1.
    pad = (high - low) * PAD_Y
    return float(low - pad), float(high + pad)


def shape(values, first, part, span, width):
    """(x, value, valid) of every point of `part`: min and max per pixel column when there are more steps than
    columns. Kept while the same sequence, span and width are drawn, so a moving marker costs no reduction."""
    key = id(values), first, span, width
    held = SHAPES.get(key)
    if held is not None and held[0] is values:
        return held[1]
    n, columns = part.size, max(int(width), 1)
    if n > columns:
        edge = (np.arange(columns + 1) * n) // columns
        with np.errstate(all='ignore'):
            low, high = np.fmin.reduceat(part, edge[:-1]), np.fmax.reduceat(part, edge[:-1])
        x = np.repeat(to_x(first + (edge[:-1] + edge[1:] - 1) * .5, span, width), 2)
        y = np.empty(columns * 2)
        y[0::2], y[1::2] = high, low
        y[2::4], y[3::4] = low[1::2], high[1::2]        # every other column upward: the path turns, never doubles back
        found = x, y, ~np.isnan(y)
    else:
        found = np.broadcast_to(to_x(first + np.arange(n), span, width), (n,)), part, ~np.isnan(part)
    if len(SHAPES) > 64:
        SHAPES.clear()
    SHAPES[key] = values, found
    return found


def points(values, first, part, span, width, height, y0, y1):
    """Runs of (x, y) pixel points of `part` (steps first..), split at gaps."""
    x, value, valid = shape(values, first, part, span, width)
    pts = np.empty((x.size, 2))
    pts[:, 0] = x
    pts[:, 1] = height - (value - y0) * (height / (y1 - y0))
    if valid.all():
        return [pts.tolist()]
    edges = np.flatnonzero(np.diff(np.concatenate(([0], valid, [0]))))
    return [pts[a:b].tolist() for a, b in zip(edges[0::2], edges[1::2])]


@gui(listen=())
def draw_lines(input_value: dict, span=None, marker=None, width=0.0, height=0.0):
    """Plot `input_value` (name -> equal length floats) over the inclusive `span` (None: all steps) with a
    vertical line at step `marker` (None: none). Read only: it only paints."""
    imgui.dummy(width, height)
    table = look(SLATE)
    draw = imgui.get_window_draw_list()
    series = input_value or {}
    span = tuple(span) if span else whole(series)
    lo, hi = span
    y0, y1 = extent(series, span)
    line = (*table.dim[:3], .18)
    draw.add_rect_filled(0., 0., width, height, table.field, ROUND)
    draw.push_clip_rect(0., 0., width, height, True)
    text = imgui.core._box_text('0').y
    grid = max(min(GRID, int(height // GRID_GAP) - 1), 1)
    for k in range(1, grid + 1):
        v = y0 + (y1 - y0) * k / (grid + 1)
        y = height - (v - y0) / (y1 - y0) * height
        draw.add_line(0., y, width, y, line)
        draw.add_text(LABELS, y - text - 1., table.dim, format(v, '.4g'))
    for step in ticks(lo, hi, width):
        x = to_x(step, span, width)
        draw.add_line(x, 0., x, height, line)
        draw.add_text(x + LABELS, height - text - LABELS, table.dim, str(step))
    if marker is not None and lo <= marker <= hi:
        x = to_x(marker, span, width)
        draw.add_line(x, 0., x, height, (*table.text[:3], MARKER))
    for name, values in series.items():
        first, part = window(values, span)
        if not part.size:
            continue
        color = tone(name)
        for run in points(values, first, part, span, width, height, y0, y1):
            if len(run) > 1:
                # Segments, not add_polyline: its joins drop steep turns (examples/flat_polyline_gap.py).
                for (ax, ay), (bx, by) in zip(run, run[1:]):
                    draw.add_line(ax, ay, bx, by, color, WIDTH)
            else:
                x, y = run[0]
                draw.add_line(x - WIDTH * .5, y, x + WIDTH * .5, y, color, WIDTH)
    draw.pop_clip_rect()
