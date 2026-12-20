"""Lines: one curve per series, over an inclusive span of steps. Read-only and passive.

    draw_lines({'loss': losses, 'lr': rates}, span=(1200, 4800), width=None, height=160.0)

`span` is `(first, last)` in zero-based steps, None for all of them. Step i sits at the centre of its cell
`[(i - first) * width / count, (i - first + 1) * width / count)`, with `count = last - first + 1`: the
mapping a brush over the same steps uses. Each series is scaled to its own finite range over the span.
More steps than pixel columns are reduced to a min/max envelope per column, so a one-step spike stays.
Ragged series each end at their own length, the span is clamped to the longest. NaN and inf are skipped
and the line bridges the gap.
"""
from math import isfinite

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.hdr_color import p3

# Levers: colours by position in the dict (repeat after the last), stroke and inset in logical pixels.
PALETTE = (p3(0.35, 0.75, 1.00, 1.4), p3(1.00, 0.55, 0.20, 1.4), p3(0.45, 1.00, 0.45, 1.3),
           p3(1.00, 0.35, 0.65, 1.4), p3(0.80, 0.60, 1.00, 1.5), p3(1.00, 0.90, 0.30, 1.4),
           p3(0.30, 1.00, 0.85, 1.3), p3(1.00, 0.45, 0.40, 1.5))
THICKNESS = 1.5
INSET = 3.0                             # room above and below the extremes so the stroke is not clipped


def steps(series, span):
    """The inclusive (first, last) steps to show, ordered and clamped to the longest series, or None."""
    n = max((len(v) for v in series.values() if hasattr(v, '__len__')), default=0)
    if n == 0:
        return None
    try:
        first, last = (0, n - 1) if span is None else sorted(int(s) for s in span)
    except (TypeError, ValueError, OverflowError):
        first, last = 0, n - 1
    return max(0, min(first, n - 1)), max(0, min(last, n - 1))


def curve(values, first, last, width, height):
    """Points (x, y) of one series over steps first..last in a box of width x height.

    At most one pair per pixel column (its min, then its max, nearer end first); one point per step
    when they fit. Empty when nothing finite is in view."""
    count = last - first + 1
    shown = values[first:last + 1]
    if not len(shown):
        return []
    clean = isfinite(sum(shown))        # one C pass; the slow path below only for NaN, inf or overflow
    cols = max(1, int(width))
    if count <= cols:                   # one point per step, at the centre of its cell
        cell = width / count
        pairs = [((i + 0.5) * cell, v) for i, v in enumerate(shown) if clean or isfinite(v)]
        boxes = [(x, v, v) for x, v in pairs]
    else:                               # one envelope per column
        cell = width / cols
        boxes = []
        for c in range(cols):
            chunk = shown[-(-c * count // cols):-(-(c + 1) * count // cols)]
            if not clean:
                chunk = [v for v in chunk if isfinite(v)]
            if len(chunk):
                boxes.append(((c + 0.5) * cell, min(chunk), max(chunk)))
    if not boxes:
        return []
    low, high = min(b[1] for b in boxes), max(b[2] for b in boxes)
    top, span = INSET, max(height - 2.0 * INSET, 0.0)
    scale = span / (high - low) if high > low else 0.0
    mid = height * 0.5
    points, previous = [], mid
    for x, lo, hi in boxes:
        y_lo = top + (high - lo) * scale if scale else mid
        y_hi = top + (high - hi) * scale if scale else mid
        if abs(previous - y_hi) < abs(previous - y_lo):
            y_lo, y_hi = y_hi, y_lo     # enter at the end nearest the line so far
        points.append((x, y_lo))
        if y_hi != y_lo:
            points.append((x, y_hi))
        previous = y_hi
    return points


@gui(listen=())
def draw_lines(series, span=None, width=0.0, height=0.0):
    """Draw each series of `{name: floats}` over `span`, one colour by position in the dict."""
    shown = steps(series, span) if isinstance(series, dict) else None
    if shown is None or width <= 0.0 or height <= 0.0:
        return
    draw_list = imgui.get_window_draw_list()
    draw_list.push_clip_rect(0.0, 0.0, width, height, True)
    smooth = draw_list.flags
    for k, values in enumerate(series.values()):
        try:
            points = curve(values, *shown, width, height)
        except (TypeError, ValueError, OverflowError):
            continue                    # not numbers: that series is skipped
        if len(points) > 1:
            # ImGui's smooth polyline loses width at sharp turns (noisy curves): the plain one under it,
            # a quad per segment, fills those joins.
            colour = PALETTE[k % len(PALETTE)]
            draw_list.flags = smooth & ~imgui.DRAW_LIST_ANTI_ALIASED_LINES
            draw_list.add_polyline(points, colour, 0, THICKNESS)
            draw_list.flags = smooth
            draw_list.add_polyline(points, colour, 0, THICKNESS)
        elif points:                    # a single point: a dot
            draw_list.add_circle_filled(*points[0], THICKNESS, PALETTE[k % len(PALETTE)])
    draw_list.pop_clip_rect()
