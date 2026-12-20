"""Curves of several series over a span of steps, as one picture.

    draw_plot({'loss': losses, 'val': vals}, span=(lo, hi), mark=step, width=800, height=300)

Read only: it paints and takes no input, so a press falls through to what is under it (a scrubber
overlaid with the same span lines up, both place a step with `column`). `colors(names)` gives the
series their colours, for swatches elsewhere. The curves are a child view of their own, so a change
of `mark` alone repaints only the dots. Past one step per pixel a curve is a bar per pixel column from
its min to its max, joined to the next column. Curves are drawn as separate lines and bars because
an ImGui polyline loses segments at sharp turns.
"""
import colorsys
import zlib
from collections import namedtuple

import numpy as np

import meltygui_imgui as imgui
from meltygui.core.rendering.gui_prototype import gui
from meltygui.hdr_color import p3
from meltygui.view.common.scrub_view import column
from meltygui.view.common.value_view import SLATE, look

MARGIN = 8.0                    # pixels kept free above and below the curves
WRAPPED = 160.0                 # height of a view that wraps (width wraps to at most WRAPPED * 2)
BACK_ALPHA = 0.35               # the fill behind the curves
LINE = 1.5                      # curve thickness
DOT = 4.0                       # radius of a mark dot
RING = 2.0                      # dark ring around a mark dot, so it shows on its own curve
RING_COLOR = (0.02, 0.02, 0.03, 1.0)
LABEL = '%.4g'                  # how the y range is written
LABELLED = 4                    # lines of text a plot must be high for its range labels
SATURATION, VALUE = 0.85, 1.0   # of the P3 hues of `colors`
HUES = 12                       # evenly spaced hues a series name can land on

# lines: [(name, [run of (x, y) points], [(x0, y0, x1, y1) bars])]; tints: {name: colour}
Found = namedtuple('Found', 'lo hi top bottom lines tints')
EMPTY = Found(0, -1, 0.0, 0.0, (), {})


def colors(names):
    """{name: P3 colour}: each name keeps its own hue (crc32, the same across runs) unless an
    earlier name took it, then the next free one, so the curves shown together differ."""
    taken, out = set(), {}
    for name in names:
        slot = zlib.crc32(str(name).encode()) % HUES
        for _ in range(HUES):
            if slot not in taken:
                break
            slot = (slot + 5) % HUES          # 5 is coprime to 12: visits every hue, far from the last
        taken.add(slot)
        out[name] = p3(*colorsys.hsv_to_rgb(slot / HUES, SATURATION, VALUE))
    return out


def y_of(value, top, bottom, height):
    """y of a value in a plot that shows top (up) to bottom (down); a flat range is centred."""
    if top <= bottom:
        return height * 0.5
    return MARGIN + (top - value) / (top - bottom) * (height - 2.0 * MARGIN)


def curve(values, lo, hi, width):
    """(xs, vs) of one series over steps lo..hi: every step when they fit the pixels, else the
    min and max of each pixel column (so a spike survives). Non-finite values are nan in vs."""
    count = hi - lo + 1
    pixels = max(1, int(width))
    a = np.asarray(values[lo:hi + 1], dtype=float)
    finite = np.isfinite(a)
    if count <= pixels:
        return column(np.arange(lo, lo + len(a)), lo, hi, width), np.where(finite, a, np.nan)
    starts = -(-np.arange(pixels) * count // pixels)
    ends = np.append(starts[1:], count)
    with np.errstate(invalid='ignore'):
        low = np.minimum.reduceat(np.where(finite, a, np.inf), starts)
        high = np.maximum.reduceat(np.where(finite, a, -np.inf), starts)
    x = (column(lo + starts, lo, hi, width) + column(lo + ends - 1, lo, hi, width)) * 0.5
    empty = ~np.isfinite(low)
    low[empty] = high[empty] = np.nan
    return x, np.column_stack((low, high))


def bars(x, ys, width, pixels):
    """[(x0, y0, x1, y1)] of the pixel columns with values: each spans its min to max and reaches
    the previous column, so the curve stays joined on a slope."""
    up, down = np.fmin(ys[:, 0], ys[:, 1]), np.fmax(ys[:, 0], ys[:, 1])
    prev_up, prev_down = np.roll(up, 1), np.roll(down, 1)
    prev_up[0] = prev_down[0] = np.nan
    joined = np.isfinite(prev_up)
    top = np.where(joined, np.fmin(up, prev_down), up)
    bottom = np.where(joined, np.fmax(down, prev_up), down)
    bottom = np.maximum(bottom, top + LINE)
    left = np.floor(x - max(0.5, width / pixels * 0.5))            # whole pixels: a thin spike keeps its colour
    keep = np.isfinite(up)
    return np.column_stack((left, top, left + 1.0, bottom))[keep].tolist()


def compute(series, span, width, height):
    """Everything a frame draws, from the series: the one place the data is walked."""
    size = max((len(v) for v in series.values()), default=0)
    lo, hi = (0, size - 1) if span is None else (max(int(span[0]), 0), min(int(span[1]), size - 1))
    if size == 0 or lo > hi:
        return EMPTY
    curves = [(name, *curve(v, lo, hi, width)) for name, v in series.items()]
    ys = [v[np.isfinite(v)] for _, _, v in curves]
    ys = np.concatenate(ys) if ys else np.empty(0)
    top, bottom = (float(ys.max()), float(ys.min())) if ys.size else (0.0, 0.0)
    lines = []
    for name, x, v in curves:
        y = y_of(v, top, bottom, height) if top > bottom else np.where(np.isfinite(v), height * 0.5, np.nan)
        if y.ndim == 2:
            found = bars(x, y, width, max(1, int(width)))
            if found:
                lines.append((name, [], found))
            continue
        keep = np.flatnonzero(np.isfinite(y))
        if not keep.size:
            continue
        points = np.column_stack((x, y))
        runs = np.split(keep, np.flatnonzero(np.diff(keep) > 1) + 1)
        lines.append((name, [points[run].tolist() for run in runs], []))
    return Found(lo, hi, top, bottom, lines, colors(series))


def dots(found, series, mark, width, height):
    """[(name, x, y)] of the mark step on each curve that has a finite value there."""
    if mark is None or not found.lo <= mark <= found.hi:
        return []
    x = column(mark, found.lo, found.hi, width)
    out = []
    for name, values in series.items():
        if mark < len(values) and np.isfinite(values[mark]):
            out.append((name, x, y_of(values[mark], found.top, found.bottom, height)))
    return out


class Plot:
    """The last computed points, and the sequences they came from (kept so their ids stay theirs)."""

    def __init__(self):
        self.key = None
        self.held = ()
        self.found = EMPTY
        self.computes = 0

    def get(self, series, span, width, height):
        key = (tuple(series), tuple(map(id, series.values())), span, width, height)
        if key != self.key:
            self.found = compute(series, span, width, height)
            self.key, self.held = key, tuple(series.values())
            self.computes += 1
        return self.found


@gui(listen=())
def curves(input_value: Found, width=0.0, height=0.0):
    """The computed curves and the y range labels: runs again only for new points or a new size."""
    table = look(SLATE)
    ink = imgui.get_window_draw_list()
    ink.push_clip_rect(0.0, 0.0, width, height, True)
    for name, runs, columns in input_value.lines:
        tint = input_value.tints[name]
        for run in runs:
            if len(run) == 1:
                ink.add_circle_filled(run[0][0], run[0][1], LINE, tint)
            for (x0, y0), (x1, y1) in zip(run, run[1:]):     # lines, not a polyline: its joints drop sharp turns
                ink.add_line(x0, y0, x1, y1, tint, LINE)
        for x0, y0, x1, y1 in columns:
            ink.add_rect_filled(x0, y0, x1, y1, tint)
    if input_value.lines and height >= LABELLED * imgui.core._box_text('0').y:
        ink.add_text(2.0, 0.0, table.dim, LABEL % input_value.top)
        ink.add_text(2.0, height - imgui.core._box_text('0').y, table.dim, LABEL % input_value.bottom)
    ink.pop_clip_rect()


@gui(listen=())
def marks(input_value: tuple, tints=None, width=0.0, height=0.0):
    """The dots at the mark step, over the curves."""
    ink = imgui.get_window_draw_list()
    ink.push_clip_rect(0.0, 0.0, width, height, True)
    for name, x, y in input_value:
        ink.add_circle_filled(x, y, DOT + RING, RING_COLOR)
        ink.add_circle_filled(x, y, DOT, tints[name])
    ink.pop_clip_rect()


@gui(listen=(), no_save=('plot',))
def draw_plot(input_value: dict, plot: Plot, span=None, mark=None, width=0.0, height=0.0, canvas=None):
    """Curves of a {name: sequence of floats} dict over the inclusive steps span=(lo, hi) (default: all).
    mark=step puts a dot on each curve at that step."""
    series = input_value or {}
    if canvas.width is None:
        width = min(width, WRAPPED * 2.0)
    if canvas.height is None:
        height = min(height, WRAPPED)
    imgui.dummy(width, height)
    table = look(SLATE)
    ink = imgui.get_window_draw_list()
    ink.push_clip_rect(0.0, 0.0, width, height, True)
    ink.add_rect_filled(0.0, 0.0, width, height, (*table.field[:3], BACK_ALPHA))
    ink.pop_clip_rect()
    found = plot.get(series, None if span is None else tuple(span), width, height)
    curves(found, name='curves', left=0.0, top=0.0, width=width, height=height)
    marks(tuple(dots(found, series, mark, width, height)), name='marks', tints=found.tints,
          left=0.0, top=0.0, width=width, height=height)
