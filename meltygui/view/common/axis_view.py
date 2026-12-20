"""The step axis of a training-run explorer: integer ticks and compact labels under a curve.

    draw_axis((lo, hi))                    # inclusive step span; None keeps the row, draws nothing
    steps = ticks(span, width, label_width)   # integer steps, e.g. for grid lines
    short(1200)                            # '1.2k'

Ticks sit at 1, 2 or 5 x 10^k steps, the smallest whose labels (each `label_width` wide, kept inside the
box, at least GAP apart) do not overlap. Levers: GAP, TICK, UNITS and the digits in `short`.
"""
import math

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.series_view import place
from meltygui.view.common.value_view import SLATE, look

GAP = 8.0            # least space between two labels
TICK = 4.0           # length of a tick mark, and the room between it and its label
UNITS = (('', 1), ('k', 10 ** 3), ('M', 10 ** 6), ('B', 10 ** 9))


def short(step):
    """The label of a step: 999 -> '999', 1200 -> '1.2k', 3000000 -> '3M'."""
    n = abs(step)
    i = max((i for i, (_, size) in enumerate(UNITS) if n >= size), default=0)
    shown = round(n / UNITS[i][1], 2)
    if shown >= 1000 and i < len(UNITS) - 1:
        i += 1
        shown = round(n / UNITS[i][1], 2)
    text = f'{shown:.2f}'.rstrip('0').rstrip('.') if i else str(int(shown))
    return ('-' if step < 0 else '') + text + UNITS[i][0]


def centre(x, label_width, width):
    """Where a label centred on `x` is centred once kept inside the box."""
    return min(max(x, label_width * .5), width - label_width * .5)


def ticks(span, width, label_width):
    """The integer steps of `span` to label in a box `width` wide, labels `label_width` wide."""
    lo, hi = span
    if hi <= lo or label_width + GAP >= width:
        return [lo]
    need = label_width + GAP
    for power in range(max(1, len(str(hi - lo)) + 1)):
        for mantissa in (1, 2, 5):
            step = mantissa * 10 ** power
            if (hi - lo) / step * need > width:      # too many to fit, skip the exact check
                continue
            steps = list(range(-(-lo // step) * step, hi + 1, step))
            xs = [centre(place(s, span, width), label_width, width) for s in steps]
            if all(b - a >= need for a, b in zip(xs, xs[1:])):
                return steps or [lo]
    return [lo]


@gui(listen=(), height=None)
def draw_axis(input_value: object = None, width=0.0, height=0.0, canvas=None):
    """Tick marks and step labels for an inclusive (lo, hi) span. Fills across, wraps its height."""
    text = imgui.core._box_text('0').y
    if canvas.height is None:
        height = min(height, text + TICK)
    imgui.dummy(width, height)
    if input_value is None:
        return
    span = tuple(input_value)
    lo, hi = span
    colors = look(SLATE)
    ink = imgui.get_window_draw_list()
    size = max(imgui.core._box_text(short(s)).x for s in (lo, hi))
    steps = ticks(span, width, size)
    size = max(size, *(imgui.core._box_text(short(s)).x for s in steps))      # a tick may be wider than the ends
    steps = ticks(span, width, size)
    ink.push_clip_rect(0.0, 0.0, width, height, True)
    for s in steps:
        x = place(s, span, width)
        ink.add_line(x, 0.0, x, TICK - 1.0, colors.dim)
        label = short(s)
        wide = imgui.core._box_text(label).x
        ink.add_text(centre(x, wide, width) - wide * .5, TICK, colors.dim, label)
    ink.pop_clip_rect()
