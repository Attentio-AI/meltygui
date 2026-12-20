"""Lines: every series of a dict over its steps, each scaled to its own range, to see events in a run.

    draw_lines(series)                          # the whole history, filling its box
    draw_lines(series, span=(lo, hi))           # the inclusive step interval, clamped; None is whole

`series` maps a name to equal-length floats; NaN and inf break the line. Read-only and idle: it draws
only when `series` or `span` or its size changes. More steps than pixels are cut into one min and
max pair per pixel column, so a one step spike stays. No fill, so a brush or texture can sit
under or over it.
"""
import numpy as np

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui

# Series take these in dict order, then repeat: bright enough for a dark background.
COLORS = (
    (0.38, 0.72, 1.00, 1.0), (1.00, 0.62, 0.25, 1.0), (0.45, 0.88, 0.50, 1.0), (1.00, 0.45, 0.62, 1.0),
    (0.78, 0.58, 1.00, 1.0), (0.95, 0.88, 0.40, 1.0), (0.40, 0.90, 0.88, 1.0), (0.85, 0.85, 0.85, 1.0),
)
THICKNESS = 1.0                 # logical pixels
MARGIN = 2.0                    # room kept above and below, so extremes are not clipped


def clamp(count, span):
    """The inclusive (lo, hi) steps shown of `count` steps: `span` clamped, None the whole."""
    lo, hi = (0, count - 1) if span is None else span
    return max(int(lo), 0), min(int(hi), count - 1)


def reduce(values, columns):
    """(steps, values) to draw: as they are when they fit `columns`, else the min and max of each
    of `columns` equal slices (steps at the slice middle). NaN is ignored inside a slice."""
    count = len(values)
    if count <= columns:
        return np.arange(count, dtype=np.float64), values
    edges = np.linspace(0, count, columns + 1).astype(np.intp)
    starts = edges[:-1]
    low = np.fmin.reduceat(values, starts)
    high = np.fmax.reduceat(values, starts)
    middle = (edges[:-1] + edges[1:] - 1) * 0.5
    return np.repeat(middle, 2), np.column_stack((low, high)).ravel()


def runs(finite):
    """Slices of the True runs of a boolean array."""
    edges = np.flatnonzero(np.diff(np.concatenate(([0], finite.view(np.int8), [0]))))
    return zip(edges[::2], edges[1::2])


@gui(listen=())
def draw_lines(input_value: dict, span=None, width=0.0, height=0.0):
    """Draw each series of `input_value` over the steps of `span` in the whole box."""
    draw_list = imgui.get_window_draw_list()
    inner = height - 2.0 * MARGIN
    if width < 1.0 or inner < 1.0:
        return False, input_value
    # ImGui's antialiased polyline drops segments at the sharp turns of a min and max envelope.
    held = draw_list.flags
    draw_list.flags = held & ~imgui.DRAW_LIST_ANTI_ALIASED_LINES
    for index, values in enumerate(input_value.values()):
        lo, hi = clamp(len(values), span)
        if hi <= lo:
            continue
        shown = np.asarray(values[lo:hi + 1], dtype=np.float64)
        shown[~np.isfinite(shown)] = np.nan
        if np.isnan(shown).all():
            continue
        steps, ys = reduce(shown, int(width))
        floor = np.nanmin(ys)
        scale = np.nanmax(ys) - floor
        down = np.full(len(ys), height * 0.5) if scale == 0.0 else height - MARGIN - (ys - floor) * (inner / scale)
        across = (steps + 0.5) * (width / (hi - lo + 1))
        points = np.column_stack((across, down)).astype(np.float32)
        color = COLORS[index % len(COLORS)]
        for start, end in runs(np.isfinite(ys)):
            if end - start == 1:                                    # a lone point is a dot
                x, y = points[start]
                draw_list.add_line(x, y, x + 1.0, y, color, THICKNESS)
            else:
                draw_list.add_polyline(points[start:end].tolist(), color, 0, THICKNESS)
    draw_list.flags = held
    return False, input_value
