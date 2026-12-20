"""A ruler: ticks and labels under curves, at the x of the steps they show.

    draw_ruler((lo, hi), width=1e8)         # the inclusive span of steps, as draw_lines takes it
    draw_ruler(None)                        # nothing to show, same height

A tick sits on each "nice" step (1, 2 or 5 times a power of ten, whole steps), at least MIN_GAP
pixels apart. x is `lines_view.place`, so ticks line up with the curves. Height wraps to a tick and
one text row unless a height is given. `ticks(span, width)` and `compact(n)` are the helpers.
"""
import math

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.lines_view import INSET, place
from meltygui.view.common.value_view import SLATE, look

MIN_GAP = 70.0                  # least pixels between two ticks
TICK = 5.0                      # length of a tick
TINT = SLATE                    # the tint the colours are made from
UNITS = ('', 'k', 'M', 'G', 'T')


def ticks(span, width):
    """The steps that get a tick: multiples of a nice step, at least MIN_GAP apart in `width`."""
    if not span:
        return []
    lo, hi = int(span[0]), int(span[1])
    if hi <= lo:
        return [lo]
    least = MIN_GAP * (hi - lo) / max(width - 2.0 * INSET, 1e-6)
    power = 10 ** max(math.floor(math.log10(least)), 0)
    step = next(m * power for m in (1, 2, 5, 10) if m * power >= least)
    return list(range(-(-lo // step) * step, hi + 1, step))


def compact(n):
    """'950', '1.5k', '12k', '1.2M'."""
    n = int(n)
    if abs(n) < 1000:
        return str(n)
    for i in range(1, len(UNITS)):
        text = f'{abs(n) / 1000 ** i:.1f}'.rstrip('0').rstrip('.')
        if float(text) < 1000 or i == len(UNITS) - 1:
            return ('-' if n < 0 else '') + text + UNITS[i]


@gui(listen=(), height=None)
def draw_ruler(input_value=None, width=0.0, height=0.0, canvas=None):
    """Draw the ticks of the span `input_value` (lo, hi), or nothing for None."""
    text = imgui.core._box_text().y
    if canvas.height is None:
        height = min(height, TICK + text)
    imgui.dummy(width, height)
    if not input_value:
        return
    table = look(TINT)
    draw_list = imgui.get_window_draw_list()
    draw_list.push_clip_rect(0.0, 0.0, width, height, True)
    right = -1e9                                    # where the last label ended
    for step in ticks(input_value, width):
        x = place(step, input_value, width)
        draw_list.add_line(x, 0.0, x, TICK, table.text, 1.0)
        label = compact(step)
        size = imgui.core._box_text(label).x
        left = min(max(x - size * 0.5, 0.0), max(width - size, 0.0))
        if left > right:
            draw_list.add_text(left, TICK, table.dim, label)
            right = left + size
    draw_list.pop_clip_rect()
