"""Curves: training runs (name -> loss per step) drawn over a span of steps, each run on its own scale.

    draw_overview(runs, span=(2000, 2600), name='curves')     # span=None: the whole history

A column of pixels that holds many steps draws their min to max, so a one step spike stays. A nan or inf
step is a gap with a tick at the bottom edge. The colours are PALETTE (a name keeps its colour), the
looks are WIDTH, TICK and GAP below.
"""
from zlib import crc32

import numpy as np

import meltygui_imgui as imgui
from meltygui.core.rendering.gui_prototype import gui

PALETTE = (                     # Rec. 2020 values, a run takes the one its name hashes to
    (1.00, 0.30, 0.25), (0.20, 0.85, 0.35), (0.25, 0.55, 1.00), (1.00, 0.80, 0.15),
    (0.85, 0.35, 1.00), (0.10, 0.90, 0.90), (1.00, 0.55, 0.15), (0.75, 0.95, 0.30))
WIDTH = 1.25                    # line width in pixels
TICK = 4.0                      # height of the mark of a nan or inf step
GAP = 0.08                      # share of the height kept free above and below a curve


def colour(name):
    return (*PALETTE[crc32(str(name).encode()) % len(PALETTE)], 1.0)


def reduce(values, columns):
    """`values` (n > columns) as per column (low, high, bad): the min and max of the finite steps
    of each column (inf, -inf if it has none) and how many of its steps are not finite."""
    edges = np.arange(columns) * len(values) // columns
    good = np.isfinite(values)
    low = np.minimum.reduceat(np.where(good, values, np.inf), edges)
    high = np.maximum.reduceat(np.where(good, values, -np.inf), edges)
    bad = np.add.reduceat(~good, edges)
    return low, high, bad


class Runs:
    """The series of the last call as arrays, rebuilt only for a tuple that is not the one held."""
    def __init__(self):
        self.held = {}

    def arrays(self, series):
        held = self.held
        for name in [name for name in held if name not in series]:
            del held[name]
        for name, values in series.items():
            if name not in held or held[name][0] is not values:
                held[name] = (values, np.asarray(values, dtype=np.float64))
        return {name: held[name][1] for name in sorted(series)}


def steps(count, span):
    """The inclusive span clamped to `count` steps, as (first, last) or None when nothing is shown."""
    first, last = (0, count - 1) if span is None else sorted((int(span[0]), int(span[1])))
    first, last = max(first, 0), min(last, count - 1)
    return (first, last) if count and last > first else None


def runs_of(good):
    """The (start, stop) of each stretch of True in `good`."""
    edge = np.diff(np.concatenate(([0], good.view(np.int8), [0])))
    return zip(np.flatnonzero(edge == 1).tolist(), np.flatnonzero(edge == -1).tolist())


def stroke(draw_list, xs, ys, good, tint):
    for start, stop in runs_of(good):
        x, y = xs[start:stop], ys[start:stop]
        if stop - start == 1:           # a lone step between gaps: a dot
            x, y = np.append(x, x + 1.0), np.append(y, y)
        draw_list.add_polyline(np.stack((x, y), 1).tolist(), tint, 0, WIDTH)


@gui(listen=(), no_save=('runs',))
def draw_overview(input_value: dict, runs: Runs, span=None, width=0.0, height=0.0):
    """The runs `input_value` (name -> tuple of floats, all as long) over the inclusive `span` of steps.
    It takes no input: a brush drawn over it gets the pointer."""
    imgui.dummy(width, height)
    series = runs.arrays(input_value) if input_value else {}
    count = len(next(iter(series.values()), ()))
    shown = steps(count, span)
    columns = int(width)
    if not shown or columns < 2 or height < 1.0:
        return
    first, last = shown
    length = last - first + 1
    draw_list = imgui.get_window_draw_list()
    draw_list.push_clip_rect(0.0, 0.0, width, height, True)
    pad = height * GAP
    for name, values in series.items():
        tint = colour(name)
        part = values[first:last + 1]
        if length > columns:
            low, high, bad = reduce(part, columns)
            good = low <= high
            xs = np.arange(columns) + 0.5
            marks = xs[bad > 0]
            lo, hi = low[good], high[good]
        else:
            good = np.isfinite(part)
            xs = np.arange(length) * ((width - 1.0) / (length - 1)) + 0.5
            marks = xs[~good]
            lo = hi = part[good]
        if good.any():
            bottom, top = lo.min(), hi.max()
            scale, base = 0.0, height * 0.5         # a constant run: flat, at mid height
            if top > bottom:
                scale, base = (height - 2.0 * pad) / (top - bottom), height - pad
            if length > columns:
                # a column is one vertical stroke: low to high, then high to low, so the polyline stays joined
                flip = (np.arange(columns) & 1).astype(bool)
                lows = base - (np.where(good, low, bottom) - bottom) * scale
                highs = base - (np.where(good, high, bottom) - bottom) * scale
                ys = np.stack((np.where(flip, highs, lows), np.where(flip, lows, highs)), 1).ravel()
                stroke(draw_list, np.repeat(xs, 2), ys, np.repeat(good, 2), tint)
            else:
                ys = np.zeros(length)
                ys[good] = base - (part[good] - bottom) * scale
                stroke(draw_list, xs, ys, good, tint)
        for x in marks.tolist():
            draw_list.add_line(x, height - TICK, x, height, tint, WIDTH)
    draw_list.pop_clip_rect()
