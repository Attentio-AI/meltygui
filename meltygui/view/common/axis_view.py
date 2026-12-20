"""A step ruler: integer step labels under a brush or a detail plot of the same inclusive span.

    draw_axis((0, 199999))          # the span the plot above shows; step i is cell i - first of `count`

Step i occupies x in [(i - first) * width / count, (i - first + 1) * width / count) and its tick is
at the centre of that cell. Levers: TINT (the colour family, drawn dim), GAP (least space between labels),
TICK (tick length), STEPS (the nice step mantissas).
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import SLATE, look, row

TINT = SLATE                     # tick and label colour are `look(TINT).dim`
GAP = 8.0                        # least space between two labels, in pixels
TICK = 3.0                       # tick length, in pixels
STEPS = (1, 2, 5)                # nice steps: these times 10^k


def label(step, every=None):
    """Compact but exact: 1200 is 1.2k, 3000000 is 3M, 12345 stays 12345. With `every`, the tick
    spacing, a unit is used only if every tick of the axis is exact in it, so one axis has one format."""
    size = abs(step)
    for scale, unit in ((1_000_000, 'M'), (1000, 'k')):
        if size >= scale and (every or step) % (scale // 10) == 0:
            tenths = step // (scale // 10)
            whole, part = divmod(abs(tenths), 10)
            return f"{'-' if step < 0 else ''}{whole}{'.' + str(part) if part else ''}{unit}"
    return str(step)


def nice(floor):
    """The nice steps (1, 2, 5 x 10^k) from the first at or above `floor`, upward."""
    power = 1
    while power * 10 < floor:
        power *= 10
    while True:
        for mantissa in STEPS:
            if mantissa * power >= floor:
                yield mantissa * power
        power *= 10


def ticks(first, last, width, measure):
    """[(step, x, label)] at nice integer steps of the inclusive span, x the centre of the step's
    cell, labels that never overlap (each at least GAP apart once clamped inside 0..width).
    `measure(text)` is the text's width in the font that draws it."""
    try:
        first, last = int(first), int(last)
    except (TypeError, ValueError, OverflowError):
        return []
    if first > last:
        first, last = last, first
    if not width or width <= 0:
        return []
    count = last - first + 1
    cell = width / count
    floor = max(1, int((measure('0') + GAP) / cell))
    for step in nice(floor):
        if step > 10 * max(count, abs(first), abs(last)):
            break
        start = -(-first // step) * step
        if (last - start) // step + 1 > 2 * width / (GAP + 1.0):
            continue
        found, edge = [], -1e300
        for at in range(start, last + 1, step):
            text = label(at, step)
            size = measure(text)
            if size > width:
                found = None
                break
            x = (at - first + 0.5) * cell
            left = min(max(x - size * 0.5, 0.0), width - size)
            if left < edge + GAP:
                found = None
                break
            edge = left + size
            found.append((at, x, text))
        if found is not None:
            return found
    return []


@gui(listen=(), height=None)
def draw_axis(span, width=0.0, height=0.0):
    """Step labels for the inclusive (first, last) span; draws nothing for None or (). Fills the
    width and wraps to one text row."""
    height = row()
    imgui.dummy(width, height)
    try:
        first, last = span
        int(first), int(last)
    except (TypeError, ValueError):
        return
    ink = look(TINT).dim
    draw_list = imgui.get_window_draw_list()
    draw_list.push_clip_rect(0.0, 0.0, width, height, True)
    for step, x, text in ticks(first, last, width, lambda s: imgui.core._box_text(s).x):
        size = imgui.core._box_text(text).x
        draw_list.add_line(x, 0.0, x, TICK, ink, 1.0)
        draw_list.add_text(min(max(x - size * 0.5, 0.0), width - size), TICK, ink, text)
    draw_list.pop_clip_rect()
