"""Curves over a span of steps, with a cursor at one step.

    changed, step = draw_curves(step, series={'train': (...), 'val': (...)}, span=(lo, hi))

`series` maps names to equal-length tuples, `span` is an inclusive (lo, hi) or None for all steps.
A press or left drag sets the step, Left and Right move it by 1 (Shift 10). The levers: MARGIN,
INSET, WRAP_WIDTH, WRAP_HEIGHT, DENSITY (points per pixel column before min/max reduction), the
colors in `draw_curves`. `tint(name)` is the color a series is drawn in, shared by every view that
shows the series, so a run keeps its color as the selection changes. Change LIGHTNESS and CHROMA to
restyle all of them.
"""
import math
import zlib

import numpy as np

import meltygui_imgui as imgui
import meltygui.core.windowing.window_constants as glfw
from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.hdr_color import linear_to_srgb, oklab_max_chroma, oklab_to_linear
from meltygui.view.common.value_view import ROUND, SLATE, look

LIGHTNESS = .78                  # Oklab lightness of every series color
CHROMA = .26                     # wanted chroma, held inside Rec. 2020 at each hue
GOLDEN = .6180339887             # spreads neighboring hashes around the hue circle
TINTS = {}                       # name -> its color
MARGIN = .06                     # share of the y range left above and below the data
INSET = 5.                       # pixels between the box edge and the first and last step
WRAP_WIDTH, WRAP_HEIGHT = 240., 90.   # size when an axis wraps
DENSITY = 2                      # more points than this per pixel column are reduced to min/max
DOT = 3.5                        # radius of the dots on the cursor
RING = 1.5                       # dark ring around each dot


def tint(name):
    """The extended sRGB color of the series `name`: a Rec. 2020 hue picked by the name's hash,
    with channels below 0 where it leaves sRGB."""
    color = TINTS.get(name)
    if color is None:
        hue = (zlib.crc32(str(name).encode()) * GOLDEN) % 1. * math.tau
        chroma = min(CHROMA, oklab_max_chroma(LIGHTNESS, hue))
        lab = (LIGHTNESS, chroma * math.cos(hue), chroma * math.sin(hue))
        color = TINTS[name] = (*(linear_to_srgb(c) for c in oklab_to_linear(lab)), 1.)
    return color


class Row:
    """One series: its array, its finite extent in a span and its screen lines."""
    def __init__(self, values):
        self.values = values
        self.array = np.asarray(values, dtype=float)
        self.reach = self.extent = self.key = None
        self.lines = []


class Plot:
    """What `draw_curves` keeps between runs: per series the lines for a span, size and y range.
    A scrub reuses them; `builds` counts the series laid out since the start."""
    def __init__(self):
        self.rows = {}
        self.builds = 0
        self.low = 0.
        self.high = 1.
        self.labels = ()

    def fit(self, series, lo, hi, x0, x1, y0, y1):
        """Lay out `series` (cached per series identity, span, size and y range)."""
        rows = {}
        for name, values in series.items():
            row = self.rows.get(name)
            rows[name] = row = row if row is not None and row.values is values else Row(values)
            if row.reach != (lo, hi):
                row.reach = lo, hi
                found = row.array[lo:hi + 1]
                found = found[np.isfinite(found)]
                row.extent = (found.min(), found.max()) if len(found) else None
        self.rows = rows
        spans = [row.extent for row in rows.values() if row.extent]
        low = min((a for a, _ in spans), default=0.)
        high = max((b for _, b in spans), default=1.)
        pad = (high - low) * MARGIN if high > low else max(abs(low) * MARGIN, 1.)
        self.low, self.high = float(low - pad), float(high + pad)
        for row in rows.values():
            key = lo, hi, x0, x1, y0, y1, self.low, self.high
            if row.key != key:
                row.key = key
                row.lines = self.lines(row.array[lo:hi + 1], lo, hi, x0, x1, y0, y1)
                self.builds += 1
        self.labels = (f'{self.high:.4g}', f'{self.low:.4g}', str(lo), str(hi))

    def lines(self, found, lo, hi, x0, x1, y0, y1):
        """The polylines of `found`, a series' values from step `lo`, as lists of points. Non-finite
        values split a line. Past DENSITY points per column, each column is its min and max."""
        count = len(found)
        columns = max(int(x1 - x0) + 1, 1)
        along = (x1 - x0) / (hi - lo) if hi > lo else 0.
        start = x0 if hi > lo else (x0 + x1) / 2
        down = (y1 - y0) / (self.high - self.low)
        if count > DENSITY * columns:
            cuts = np.arange(columns) * count // columns
            clean = np.where(np.isfinite(found), found, np.nan)
            top, bottom = np.fmax.reduceat(clean, cuts), np.fmin.reduceat(clean, cuts)
            xs = np.repeat(x0 + (x1 - x0) * np.arange(columns) / max(columns - 1, 1), 2)
            values = np.column_stack((top, bottom)).ravel()
        else:
            xs = start + np.arange(count) * along
            values = found
        ys = y1 - (values - self.low) * down
        index = np.flatnonzero(np.isfinite(values))
        lines = []
        for run in np.split(index, np.flatnonzero(np.diff(index) > 1) + 1):
            if len(run) == 1:                                     # a lone point is a 1 pixel dash
                lines.append([(xs[run[0]] - .5, ys[run[0]]), (xs[run[0]] + .5, ys[run[0]])])
            elif len(run):
                lines.append(np.column_stack((xs[run], ys[run])).tolist())
        return lines


@gui(cursor=mouse_cursor.RESIZE_EW, no_save=('plot',))
def draw_curves(input_value: int = 0, series=None, span=None, plot: Plot = None, width=0.0, height=0.0,
                canvas=None, event=None, draw_state=None):
    """Loss-style curves of `series` over the inclusive `span`, with a cursor at the step
    `input_value`. Returns (changed, step). A press or a left drag sets the step, Left and Right move
    it by 1 (Shift 10), once the view has the keyboard."""
    pressed = event.left_mouse_down() or event.left_mouse_drag()
    keys = event.keys()
    if plot is None:
        plot = draw_state.plot = Plot()
    if canvas.width is None:
        width = min(width, WRAP_WIDTH)
    if canvas.height is None:
        height = min(height, WRAP_HEIGHT)
    imgui.dummy(width, height)

    series = series or {}
    last = max((len(values) for values in series.values()), default=1) - 1
    lo, hi = (0, last) if span is None else sorted(span)
    lo, hi = min(max(int(lo), 0), last), min(max(int(hi), 0), last)
    x0, x1, y0, y1 = INSET, max(width - INSET, INSET), INSET, max(height - INSET, INSET)

    step = input_value
    if pressed and hi > lo and x1 > x0:
        step = lo + round((event.x - x0) / (x1 - x0) * (hi - lo))
    elif pressed:
        step = lo
    for key, mods in keys:
        move = {glfw.KEY_LEFT: -1, glfw.KEY_RIGHT: 1}.get(key)
        if move:
            step = input_value if step is None else step
            step += move * (10 if mods & glfw.MOD_SHIFT else 1)
    if step != input_value:
        step = int(min(max(step, lo), hi))

    colors = look(SLATE)
    ink = imgui.get_window_draw_list()
    ink.add_rect_filled(0., 0., width, height, colors.field, ROUND)
    ink.push_clip_rect(0., 0., width, height, True)
    if series:
        plot.fit(series, lo, hi, x0, x1, y0, y1)
        for name, row in plot.rows.items():
            color = tint(name)
            for line in row.lines:      # segments: joined add_polyline draws with gaps (examples/polyline_gaps.py)
                for (ax, ay), (bx, by) in zip(line, line[1:]):
                    ink.add_line(ax, ay, bx, by, color, 1.5)
        if lo <= step <= hi:
            x = x0 + (step - lo) / (hi - lo) * (x1 - x0) if hi > lo else (x0 + x1) / 2
            ink.add_line(x, 0., x, height, colors.text, 1.)
            for name, row in plot.rows.items():
                if step < len(row.array) and np.isfinite(row.array[step]):
                    y = y1 - (row.array[step] - plot.low) * (y1 - y0) / (plot.high - plot.low)
                    ink.add_circle_filled(x, float(y), DOT + RING, colors.field)     # a ring that parts it from its line
                    ink.add_circle_filled(x, float(y), DOT, tint(name))
        high, low, first, end = plot.labels
        line = imgui.core._box_text(end).y
        ink.add_text(INSET, 1., colors.dim, high)
        ink.add_text(INSET, height - 2 * line - 1., colors.dim, low)
        ink.add_text(INSET, height - line - 1., colors.dim, first)
        ink.add_text(width - INSET - imgui.core._box_text(end).x, height - line - 1., colors.dim, end)
    ink.pop_clip_rect()
    return step != input_value, step
