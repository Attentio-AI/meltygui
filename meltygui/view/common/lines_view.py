"""Curves of named series over an inclusive interval of zero-based steps, and the geometry the
views drawn over them share (`draw_trace`, `draw_brush`, `draw_ruler`, `draw_marks`).

    draw_lines(chosen, span=(lo, hi), width=1e8, height=1e8)
    draw_cursor(step, series=chosen, span=(lo, hi), left=0.0, top=0.0, width=w, height=h)   # over it

`series` is a dict name -> sequence of floats of equal length. The levers: `INSET` keeps the end
points off the edge, `LIGHTNESS` and `CHROMA` set the series colours, `hue(name)` picks one per
name, a golden angle from the last name's, so a run keeps its colour in every view.
"""
import math

import meltygui_imgui as imgui
import numpy as np

from meltygui import hdr_color
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import PAD, ROUND, SLATE, look

INSET = 6.0                     # pixels between the box and the first and last step
LIGHTNESS = 0.78                # Oklab lightness of a series colour
CHROMA = 0.92                   # share of the Rec. 2020 edge a series colour reaches
GOLDEN = 0.381966              # turns between the hues of names asked one after another
HUES = {}                       # name -> colour, in the order first asked
NEUTRAL = (0.62, 0.66, 0.72, 1.0)   # the colour of the name None: a curve that is no one's yet
LAST = [None, None, None]       # series, span, limits: the y range a cursor shares with its curves
MARGIN = 0.06                   # share of the y range added above and below the curves
TICKS = 4                       # about this many gridlines
GRID = 0.3                      # alpha of a gridline
GRIDDED = 60.0                  # a box lower than this has no gridlines: a sparkline
CURSOR = 0.7                    # alpha of the cursor line
WIDTH = 1.5                     # line width of a curve
DOT = 3.5                       # radius of the dot on a curve at the cursor


def hue(name):
    """The colour of the series `name`: an extended sRGB tuple out to Rec. 2020. Names asked one after
    another (the runs as they are picked) get hues far apart; a name keeps its hue for the session."""
    if name is None:
        return NEUTRAL
    found = HUES.get(name)
    if found is None:
        angle = 2.0 * math.pi * (0.1 + len(HUES) * GOLDEN)
        chroma = CHROMA * hdr_color.oklab_max_chroma(LIGHTNESS, angle)
        linear = hdr_color.oklab_to_linear((LIGHTNESS, chroma * math.cos(angle), chroma * math.sin(angle)))
        found = HUES[name] = (*(hdr_color.linear_to_srgb(c) for c in linear), 1.0)
    return found


def whole(series):
    """The inclusive interval of every step, (0, n - 1), or None when there is no step."""
    n = max((len(values) for values in series.values()), default=0)
    return (0, n - 1) if n else None


def place(step, span, width):
    """The x of `step` in a box `width` wide that shows the inclusive `span`."""
    lo, hi = span
    if hi <= lo:
        return width * 0.5
    return INSET + (step - lo) / (hi - lo) * (width - 2.0 * INSET)


def step_at(x, span, width):
    """The step nearest to `x`, kept inside `span`."""
    lo, hi = span
    if hi <= lo:
        return lo
    step = lo + (x - INSET) / max(width - 2.0 * INSET, 1.0) * (hi - lo)
    return int(min(max(round(step), lo), hi))


def y_of(value, limits, height):
    """The y of `value` in a box `height` high that shows `limits` = (low, high), high at the top."""
    low, high = limits
    return INSET + (high - value) / (high - low) * (height - 2.0 * INSET)


def _cut(values, span):
    """`values` over the inclusive `span` as floats, NaN where the series has no step."""
    lo, hi = span
    out = np.full(max(hi - lo + 1, 0), np.nan)
    first, last = max(lo, 0), min(hi, len(values) - 1)
    if last >= first:
        out[first - lo:last - lo + 1] = values[first:last + 1]
    return out


def _range(cuts):
    """(low, high) of the finite values of the arrays `cuts`, padded; never empty."""
    found = [(a[ok].min(), a[ok].max()) for a in cuts if (ok := np.isfinite(a)).any()]
    if not found:
        return 0.0, 1.0
    low, high = min(f[0] for f in found), max(f[1] for f in found)
    pad = (high - low) * MARGIN or max(abs(high) * MARGIN, 1.0)
    return float(low - pad), float(high + pad)


def bounds(series, span):
    """`fit` of the series and span drawn last, kept: a cursor moving over the same curves asks again."""
    if LAST[0] is not series or LAST[1] != span:
        LAST[:] = series, span, fit(series, span)
    return LAST[2]


def fit(series, span):
    """(low, high): the y range of the finite values of every series over the inclusive `span`
    (None: all steps), padded by MARGIN. A flat or empty range still has room."""
    span = span or whole(series)
    return _range([_cut(v, span) for v in series.values()] if span else [])


def _nice(low, high):
    """Gridline values: about TICKS of them at 1, 2 or 5 times a power of ten."""
    raw = (high - low) / TICKS
    scale = 10.0 ** math.floor(math.log10(raw))
    step = next(m * scale for m in (1, 2, 5, 10) if m * scale >= raw * 0.9)
    first = math.ceil(low / step)
    return [k * step for k in range(first, math.floor(high / step) + 1)]


def _points(a, span, width):
    """(x, y-less) columns of one curve: per step, or per pixel column as min and max when the
    steps outnumber the pixel columns. Returns (x, values, finite)."""
    lo, hi = span
    n, room = len(a), max(width - 2.0 * INSET, 1.0)
    cols = int(room)
    if n > cols:
        starts = (np.arange(cols) * n + cols - 1) // cols
        ok = np.isfinite(a)
        low = np.minimum.reduceat(np.where(ok, a, np.inf), starts)
        high = np.maximum.reduceat(np.where(ok, a, -np.inf), starts)
        mid = lo + (starts + np.append(starts[1:], n) - 1) * 0.5
        values = np.column_stack((low, high)).ravel()
        steps = np.repeat(mid, 2)
    else:
        values, steps = a, np.arange(lo, lo + n, dtype=float)
    x = INSET + (steps - lo) / max(hi - lo, 1) * room if hi > lo else np.full(len(steps), width * 0.5)
    return x, values, np.isfinite(values)


@gui(listen=())
def draw_lines(input_value: dict, span=None, step=None, width=0.0, height=0.0, canvas=None):
    """Draw the series of `input_value` over the inclusive `span` (None: all steps), with a cursor
    and a dot per series at `step` when it is inside the span. Fills by default. A view whose step
    moves often draws `draw_cursor` over this instead, so the curves are not drawn again."""
    imgui.dummy(width, height)
    table = look(SLATE)
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(0.0, 0.0, width, height, table.field, ROUND)
    draw_list.add_rect(0.5, 0.5, width - 0.5, height - 0.5, table.outline, ROUND)
    span = span or whole(input_value)
    if not input_value or span is None or span[1] < span[0] or height <= 2.0 * INSET:
        return
    cuts = {name: _cut(v, span) for name, v in input_value.items()}
    limits = _range(cuts.values())
    LAST[:] = input_value, span, limits
    draw_list.push_clip_rect(0.0, 0.0, width, height, True)
    grid = (*table.outline[:3], GRID)
    line = imgui.get_text_line_height()
    for value in _nice(*limits) if height >= GRIDDED else ():
        y = y_of(value, limits, height)
        draw_list.add_line(0.0, y, width, y, grid)
        draw_list.add_text(PAD, y - line, table.dim, format(value, '.4g'))
    for name, a in cuts.items():
        x, values, ok = _points(a, span, width)
        y = y_of(values, limits, height)
        colour = hue(name)
        if len(a) > int(width - 2.0 * INSET):
            # One bar per pixel column from its min to its max: a polyline folding back on itself
            # at every column loses its segments in ImGui's joins.
            half = max((width - 2.0 * INSET) / (len(x) // 2), WIDTH) * 0.5
            pairs = ok[0::2] & ok[1::2]
            for at, top, bottom in zip(x[0::2][pairs].tolist(), y[1::2][pairs].tolist(), y[0::2][pairs].tolist()):
                draw_list.add_rect_filled(at - half, top - WIDTH * 0.5, at + half, bottom + WIDTH * 0.5, colour)
            continue
        # A segment per step: a polyline loses its segments at sharp turns in ImGui's joins.
        both = ok[:-1] & ok[1:]
        lone = ok & ~np.concatenate(([False], both)) & ~np.concatenate((both, [False]))
        for x0, y0, x1, y1 in zip(x[:-1][both].tolist(), y[:-1][both].tolist(), x[1:][both].tolist(), y[1:][both].tolist()):
            draw_list.add_line(x0, y0, x1, y1, colour, WIDTH)
        for at, level in zip(x[lone].tolist(), y[lone].tolist()):
            draw_list.add_circle_filled(at, level, WIDTH, colour)
    draw_list.pop_clip_rect()
    if step is not None:
        draw_cursor(step, name='cursor', series=input_value, span=span, left=0.0, top=0.0, width=width, height=height)


@gui(listen=())
def draw_cursor(input_value=None, series=None, span=None, width=0.0, height=0.0):
    """A line at the step `input_value` and a dot on each curve of `series` there, laid over a
    `draw_lines` of the same series and span in a box of the same size. Nothing outside the span."""
    series = series or {}
    span = span or whole(series)
    if input_value is None or span is None or not span[0] <= input_value <= span[1] or height <= 2.0 * INSET:
        return
    limits = bounds(series, span)
    x = place(input_value, span, width)
    draw_list = imgui.get_window_draw_list()
    draw_list.add_line(x, 0.0, x, height, (*look(SLATE).text[:3], CURSOR))
    for name, values in series.items():
        value = values[input_value] if input_value < len(values) else math.nan
        if value is not None and math.isfinite(value):
            draw_list.add_circle_filled(x, float(y_of(value, limits, height)), DOT, hue(name))
