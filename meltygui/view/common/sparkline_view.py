"""A sparkline: a series of floats as a small line, read only.

    draw_sparkline(losses, name='loss', width=120.0)
    draw_sparkline(losses, span=(0.0, 4.0), name='loss')    # rows that share one vertical scale

Fills the width, wraps the height to a row, a fixed height is kept. Values outside `span` clip
to its edges. NaN and inf break the line. A series longer than `2 * BUCKETS` keeps the lowest and
highest value of each of `BUCKETS` stretches, so a spike stays visible. Colour is `look(TINT)` of the
value views (value_view.py).
"""
from itertools import groupby
from math import isfinite

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import SLATE, box_row, look

TINT = SLATE                    # the tint the line's colour is made from
INSET = 2.0                     # space above and below the line
THICKNESS = 1.5                 # line width in pixels
BUCKETS = 256                   # a longer series keeps the lowest and highest of this many stretches


def runs(values):
    """(start, finite values) for each unbroken stretch of `values`."""
    if isfinite(sum(values)):               # one C call that says nothing needs filtering
        return [(0, values)] if values else []
    found, at = [], 0
    for finite, group in groupby(values, isfinite):
        group = list(group)
        if finite:
            found.append((at, group))
        at += len(group)
    return found


def shape(values, low, high, height):
    """The line of `values` as runs of (x from 0 to 1, y in pixels): a point per value, or the
    lowest and highest of each of `BUCKETS` stretches, in order, so a spike stays visible."""
    total = len(values)
    scale = (height - 2.0 * INSET) / (high - low) if high > low else 0.0
    bottom, mid = height - INSET, height * .5
    across = 1.0 / (total - 1) if total > 1 else 0.0

    def y(value):
        return bottom - (min(max(value, low), high) - low) * scale if scale else mid
    found = []
    for start, run in runs(values):
        if len(run) <= 2 * BUCKETS:
            line = [((start + i) * across if total > 1 else .5, y(v)) for i, v in enumerate(run)]
        else:
            line, end = [], start + len(run)
            for bucket in range(BUCKETS):
                a = max(start, bucket * total // BUCKETS)
                b = min(end, -(-(bucket + 1) * total // BUCKETS))
                if a >= b:
                    continue
                part = run[a - start:b - start]
                lo, hi = part.index(min(part)), part.index(max(part))
                for i in sorted({lo, hi}):
                    line.append(((a + i) * across, y(part[i])))
        found.append(line)
    return found


@gui(listen=(), height=None, no_save=('drawn',))
def draw_sparkline(input_value: tuple = (), span=None, drawn=None, width=0.0, height=0.0, canvas=None, draw_state=None):
    """Draw `input_value` as a line across the width. `span=(low, high)` fixes the vertical
    scale, None uses the values' own lowest and highest. The shape is kept while the values,
    `span` and the height stay: a new width only stretches it."""
    if canvas.height is None:
        height = min(height, box_row())
    imgui.dummy(width, height)                  # the line is a draw list shape: this is what a wrapping size measures
    values = input_value
    if not values or width < 1.0 or height <= 2.0 * INSET:
        return
    if drawn is None or drawn[0] is not values or drawn[1:3] != (span, height):
        drawn = draw_state.drawn = (values, span, height, outline(values, span, height))
    left = .5 * min(width, 1.0)
    reach = width - 2.0 * left
    colour = look(TINT).text
    draw_list = imgui.get_window_draw_list()
    for line in drawn[3]:
        if len(line) == 1:
            ((x, y),) = line
            x = left + x * reach
            draw_list.add_line(x - .5, y, x + .5, y, colour, THICKNESS)
        else:
            draw_list.add_polyline([(left + x * reach, y) for x, y in line], colour, imgui.DRAW_NONE, THICKNESS)


def outline(values, span, height):
    """`shape` of `values` on `span`, or on their own lowest and highest."""
    if span is None:
        finite = values if isfinite(sum(values)) else [v for v in values if isfinite(v)]
        if not finite:
            return []
        span = min(finite), max(finite)
    return shape(values, span[0], span[1], height)
