"""Curves: several equal-length float sequences drawn over an inclusive step span.

    draw_curves(runs, span=(lo, hi))                 # fills its box, fits the values in the span
    draw_curves(runs, span=(lo, hi), extent=(0., 1.))  # a fixed value range

The shared levers for views that draw over curves (draw_trace, draw_readout):
- `ink(name)`: a series' colour, the same for a name in every view and process.
- `extent(series, lo, hi)`: the value range the curves fit, finite values only.
- `Plot`: step and value to pixel and back, inside INSET of the view.
"""
import math
import zlib

INSET = 8.                      # pixels between the view's edge and the plot, so a dot at an end shows
GOLDEN = .618033988749895       # hue turn from one name to the next hash
CHROMA = .16                    # OKLCh chroma of a series colour: past sRGB, inside Rec. 2020
LIGHT = .74                     # OKLCh lightness of a series colour

# OKLab LMS -> linear Rec. 2020 (Ottosson's matrices composed with sRGB -> Rec. 2020), then -> linear sRGB.
_LMS = ((4.0767416621, -3.3077115913, .2309699292),
        (-1.2684380046, 2.6097574011, -.3413193965),
        (-.0041960863, -.7034186147, 1.7076147010))


def ink(name):
    """Extended sRGB (r, g, b, 1.) of a series: an OKLCh hue from the name's CRC. Channels may be
    negative or above 1 (Rec. 2020 colours outside sRGB); the draw list keeps them."""
    hue = 2. * math.pi * ((zlib.crc32(str(name).encode()) * GOLDEN) % 1.)
    a, b = CHROMA * math.cos(hue), CHROMA * math.sin(hue)
    l_ = LIGHT + .3963377774 * a + .2158037573 * b
    m_ = LIGHT - .1055613458 * a - .0638541728 * b
    s_ = LIGHT - .0894841775 * a - 1.2914855480 * b
    lms = (l_ ** 3, m_ ** 3, s_ ** 3)
    linear = [sum(c * v for c, v in zip(row, lms)) for row in _LMS]
    return (*(math.copysign(_encode(abs(v)), v) for v in linear), 1.)


def _encode(v):
    return 12.92 * v if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055


def bounds(series, span=None):
    """The inclusive (lo, hi) actually shown: `span` clamped to the longest series, ends in order.
    (0, -1) when there are no steps."""
    count = max((len(values) for values in series.values()), default=0) if series else 0
    if count == 0:
        return 0, -1
    lo, hi = (0, count - 1) if span is None else (int(span[0]), int(span[1]))
    if lo > hi:
        lo, hi = hi, lo
    return max(0, min(lo, count - 1)), max(0, min(hi, count - 1))


def extent(series, lo, hi):
    """(bottom, top) of the finite values in steps lo..hi of every series. A flat or empty span
    gets a unit of room so it still has a height."""
    from numpy import asarray, isfinite
    low, high = math.inf, -math.inf
    for values in (series or {}).values():
        part = asarray(values[lo:hi + 1], dtype=float)
        part = part[isfinite(part)]
        if part.size:
            low, high = min(low, float(part.min())), max(high, float(part.max()))
    if low > high:
        return 0., 1.
    if low == high:
        room = abs(low) * .5 or .5
        return low - room, high + room
    return low, high


class Plot:
    """The mapping of one view's box: steps lo..hi across, values bottom..top up."""
    __slots__ = ('lo', 'hi', 'bottom', 'top', 'x0', 'y0', 'x1', 'y1')

    def __init__(self, width, height, lo, hi, bottom, top):
        self.lo, self.hi, self.bottom, self.top = lo, hi, bottom, top
        self.x0, self.y0 = INSET, INSET
        self.x1, self.y1 = max(INSET, width - INSET), max(INSET, height - INSET)

    def x(self, step):
        if self.hi == self.lo:
            return (self.x0 + self.x1) * .5
        return self.x0 + (step - self.lo) / (self.hi - self.lo) * (self.x1 - self.x0)

    def y(self, value):
        if self.top == self.bottom:
            return (self.y0 + self.y1) * .5
        return self.y1 - (value - self.bottom) / (self.top - self.bottom) * (self.y1 - self.y0)

    def step(self, x):
        """The integer step nearest to pixel x, within lo..hi."""
        if self.hi == self.lo or self.x1 == self.x0:
            return self.lo
        at = self.lo + (x - self.x0) / (self.x1 - self.x0) * (self.hi - self.lo)
        return max(self.lo, min(self.hi, int(math.floor(at + .5))))


import meltygui_imgui as imgui
import numpy as np

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import SLATE, look

_extent = extent                # the `extent=` parameter of draw_curves shadows the helper
THICK = 1.5                     # line width in pixels
DOT = 2.5                       # radius of a lone point
FRAME = .35                     # the frame's share of the dim text alpha


class Arrays:
    """Float arrays of the sequences passed, kept by identity; entries not passed again are dropped."""

    def __init__(self):
        self.kept = {}          # id(sequence) -> (sequence, array)

    def get(self, series):
        kept, fresh = self.kept, {}
        for values in series.values():
            entry = kept.get(id(values))
            if entry is None or entry[0] is not values:
                entry = (values, np.asarray(values, dtype=float))
            fresh[id(values)] = entry
        self.kept = fresh
        return {name: fresh[id(values)][1] for name, values in series.items()}


def decimate(values, lo, hi, columns):
    """Per pixel column (min, max) of the finite `values[lo..hi]` (inclusive), steps split evenly over
    `columns`; NaN where a column has no finite value or no step. Needs hi - lo + 1 >= columns."""
    count = hi - lo + 1
    low, high = np.full(columns, np.nan), np.full(columns, np.nan)
    part = values[lo:hi + 1]
    if part.size == 0:
        return low, high
    starts = -((-np.arange(columns) * count) // columns)         # ceil(c * count / columns)
    starts = starts[starts < part.size]
    mins, maxs = np.minimum.reduceat(part, starts), np.maximum.reduceat(part, starts)
    seen = np.isfinite(mins) & np.isfinite(maxs)
    if not seen.all():                  # a NaN or inf in a column: redo those with the finite values only
        finite = np.isfinite(part)
        mins = np.minimum.reduceat(np.where(finite, part, np.inf), starts)
        maxs = np.maximum.reduceat(np.where(finite, part, -np.inf), starts)
        seen = np.logical_or.reduceat(finite, starts)
    low[:starts.size] = np.where(seen, mins, np.nan)
    high[:starts.size] = np.where(seen, maxs, np.nan)
    return low, high


def _runs(ok):
    """(start, stop) of each stretch of True in a bool array."""
    at = np.flatnonzero(ok)
    if at.size == 0:
        return []
    cut = np.flatnonzero(np.diff(at) > 1) + 1
    return [(int(a[0]), int(a[-1]) + 1) for a in np.split(at, cut)]


@gui(listen=(), no_save=('arrays',))
def draw_curves(input_value: dict = None, span=None, extent=None, arrays=None, width=0., height=0., canvas=None,
                draw_state=None):
    """Each sequence of `input_value` as a line over steps `span` (inclusive, None: all), values
    `extent` (bottom, top; None: fit the span). Read only."""
    series = {name: values for name, values in (input_value or {}).items()}
    if arrays is None:
        arrays = draw_state.arrays = Arrays()
    imgui.dummy(width, height)
    draw = imgui.get_window_draw_list()
    table = look(SLATE)
    dim = table.dim
    lo, hi = bounds(series, span)
    if width < 1. or height < 1.:
        return
    plot = Plot(width, height, lo, hi, 0., 1.)
    draw.push_clip_rect(0, 0, width, height, True)
    draw.add_rect(plot.x0, plot.y0, plot.x1, plot.y1, (*dim[:3], dim[3] * FRAME))
    if hi >= lo:
        data = arrays.get(series)
        bottom, top = _extent(data, lo, hi) if extent is None else extent
        plot = Plot(width, height, lo, hi, bottom, top)
        columns = max(1, int(plot.x1 - plot.x0))
        for name, values in data.items():
            _line(draw, plot, values, lo, hi, columns, ink(name))
        row = imgui.core._box_text('0').y
        end = '%.6g' % hi
        draw.add_text(2., 0., dim, '%.6g' % top)
        draw.add_text(2., height - 2. * row, dim, '%.6g' % bottom)
        draw.add_text(2., height - row, dim, '%.6g' % lo)
        draw.add_text(max(2., width - imgui.core._box_text(end).x - 2.), height - row, dim, end)
    draw.pop_clip_rect()


def _line(draw, plot, values, lo, hi, columns, colour):
    """One series: per step points, or a min/max envelope when the span outruns the pixel columns."""
    top = min(hi, values.size - 1)
    if top < lo:
        return
    if hi - lo + 1 > columns:
        low, high = decimate(values, lo, hi, columns)
        xs = plot.x0 + (np.arange(columns) + .5) * ((plot.x1 - plot.x0) / columns)
        ys = np.stack((low, high), 1)
    else:
        xs = plot.x0 + (np.arange(lo, top + 1) - lo) * ((plot.x1 - plot.x0) / max(1, hi - lo)) if hi > lo \
            else np.array([(plot.x0 + plot.x1) * .5])
        ys = values[lo:top + 1, None]
    ys = plot.y1 - (ys - plot.bottom) * ((plot.y1 - plot.y0) / (plot.top - plot.bottom))
    smooth = draw.flags
    if ys.shape[1] == 2:            # an envelope turns back on itself each column: antialiased joins tear there
        draw.flags = smooth & ~(imgui.DRAW_LIST_ANTI_ALIASED_LINES | imgui.DRAW_LIST_ANTI_ALIASED_LINES_USE_TEX)
    for a, b in _runs(np.isfinite(ys).all(1)):
        if b - a == 1 and ys.shape[1] == 1:
            draw.add_circle_filled(float(xs[a]), float(ys[a, 0]), DOT, colour)
            continue
        points = np.column_stack((np.repeat(xs[a:b], ys.shape[1]), ys[a:b].ravel()))
        draw.add_polyline(points.tolist(), colour, 0, THICK)
    draw.flags = smooth
