"""Every series of a run explorer as a line over the steps of a span.

    draw_lines({'a': (0., 1., .5), 'b': (1., 0., 2.)}, span=(0, 2), bounds=None, bold='a')

- `series`: {name: sequence of floats}, may be empty, with nan or inf (the line breaks there) and
  sequences of different lengths. `span=None` is the whole `(0, longest - 1)`.
- `bounds=(low, high)` fixes the y range; None is what `series_view.bounds(series, span)` gives.
- `bold=name` draws that run thicker and last. A run's colour is `series_view.ink(name)`.
- `level(value, bounds, height)` is the y of a value: what a sibling draws markers with.

Past two steps per pixel column a run is reduced to the lowest and highest value of each group of
steps, so a frame costs the width, not the steps. A crowd of runs gets wider groups (`BUDGET`). The levers are the constants below. Arrays of the
runs are kept per name until the run's tuple is another one (`series_view.ARRAYS`).
"""
import numpy as np

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.series_view import array, extent, ink
from meltygui.view.common.value_view import PAD, SLATE, look

INSET = 5.                      # room above the highest and below the lowest value
GRID = 4                        # horizontal grid lines, the first and last at the bounds
THIN, THICK = 1.25, 2.75        # line widths of a run and of the bold one
BACK, RULE = .45, .16           # alpha of the background and of the grid lines
WIDTH, HEIGHT = 240., 120.      # the size when an axis wraps
LUMP = 2                        # steps per pixel column from which a run is reduced
FLAT = .5                       # a group whose lowest and highest are less than this apart is a single point
BUDGET = 10000                  # groups drawn per frame over all runs (add_polyline costs about 0.2 us a point)
FAR = 1e4                       # a point is kept this far from the box at most


def level(value, bounds, height):
    """The y of `value` in a box `height` high: `high` near the top, `low` near the bottom, both INSET
    inside. A flat range sits in the middle."""
    low, high = bounds
    top, bottom = INSET, height - INSET
    if high <= low:
        return (top + bottom) * .5
    return bottom - (value - low) / (high - low) * (bottom - top)


def runs(ok):
    """The (start, stop) of each stretch of True in `ok`."""
    edge = np.flatnonzero(np.diff(np.concatenate(([0], ok.view(np.int8), [0]))))
    return zip(edge[::2].tolist(), edge[1::2].tolist())


def points(values, span, width, room, scale, columns):
    """The (x, y) points of one run as two arrays, y nan where there is no value. With at least
    two steps per pixel column, each group of steps keeps its lowest and highest value."""
    lo, hi = span
    a, b = max(lo, 0), min(hi, len(values) - 1)
    if b < a:
        return None
    part = values[a:b + 1]
    count = len(part)
    base, rise, low = scale
    step = columns.get((a, b))
    if step is None:
        # The x of every step, and the size of a group; the same for runs of one length.
        x = (np.arange(a, b + 1) - lo) * (width / (hi - lo)) if hi > lo else np.full(count, width * .5)
        group = int(count // (width / room)) if width > 0 else 1
        if group >= LUMP:
            groups = -(-count // group)
            middle = (np.arange(groups) * group + (group - 1) * .5 + a - lo) * (width / (hi - lo)) if hi > lo \
                else np.full(groups, width * .5)
            step = (x, group, np.repeat(middle, 2))
        else:
            step = (x, 0, None)
        columns[a, b] = step
    x, group, middle = step
    if not group:
        return x, base + (part - low) * rise
    rows = -(-count // group)
    if rows * group > count:
        part = np.concatenate((part, np.full(rows * group - count, np.nan)))
    part = part.reshape(rows, group)
    ends = np.empty(2 * rows)
    ends[::2] = np.fmin.reduce(part, axis=1)
    ends[1::2] = np.fmax.reduce(part, axis=1)
    y = base + (ends - low) * rise
    keep = np.abs(y[::2] - y[1::2]) >= FLAT              # a group of one pixel is one point
    keep = np.column_stack((np.ones(rows, bool), keep)).ravel()
    return middle[keep], y[keep]


@gui(listen=())
def draw_lines(input_value: dict = None, span=None, bounds=None, bold=None, width=0., height=0., canvas=None):
    """Lines of {name: floats} over `span`, read only. See the module docstring for the call."""
    if canvas.width is None:
        width = min(width, WIDTH)
    if canvas.height is None:
        height = min(height, HEIGHT)
    imgui.dummy(width, height)
    series = input_value or {}
    arrays = {name: array(name, values) for name, values in series.items()}
    if span is None:
        span = (0, max(map(len, series.values()), default=1) - 1)
    span = (int(span[0]), int(span[1]))
    if bounds is None:
        bounds = extent(arrays.values(), span)
    bounds = (float(bounds[0]), float(bounds[1]))

    colors = look(SLATE)
    draw = imgui.get_window_draw_list()
    draw.push_clip_rect(0., 0., width, height, True)
    draw.add_rect_filled(0., 0., width, height, (*colors.field[:3], BACK))
    low, high = bounds
    text = imgui.core._box_text('0').y
    grid = max(2, min(GRID, int(height // (3. * text)) + 1))     # a shallow box gets fewer rules, so labels never touch
    for i in range(grid):
        value = low + (high - low) * i / (grid - 1)
        y = level(value, bounds, height)
        draw.add_line(0., y, width, y, (*colors.dim[:3], RULE), 1.)
        draw.add_text(PAD * .5, min(max(y - text - 1., 0.), height - text), colors.dim, f'{value:.4g}')

    top, bottom = level(high, bounds, height), level(low, bounds, height)
    rise = (top - bottom) / (high - low) if high > low else 0.
    scale = (level(low, bounds, height) if high > low else top, rise, low)
    room = max(1., len(arrays) * width / BUDGET)       # pixels per group: a crowd gets coarser groups
    columns = {}
    names = [name for name in series if name != bold]
    if bold in series:
        names.append(bold)
    for name in names:
        shape = points(arrays[name][1], span, width, room, scale, columns)
        if shape is None:
            continue
        thick = THICK if name == bold else THIN
        color = ink(name)
        x, y = shape
        ok = np.isfinite(y)
        y = np.clip(y, -FAR, FAR)
        line = np.column_stack((x, y))
        for start, stop in runs(ok):
            if stop - start > 1:
                # Segments, not add_polyline: its joins drop stretches of a noisy curve (examples/polyline_gaps.py).
                part = line[start:stop].ravel().tolist()
                add = draw.add_line
                for i in range(0, len(part) - 2, 2):
                    add(part[i], part[i + 1], part[i + 2], part[i + 3], color, thick)
            else:
                px, py = line[start].tolist()
                draw.add_rect_filled(px - thick * .5, py - thick * .5, px + thick * .5, py + thick * .5, color)
    draw.pop_clip_rect()
