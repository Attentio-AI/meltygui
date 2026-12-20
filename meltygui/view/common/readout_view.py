"""The exact value of every series at one step, together.

    draw_readout({'loss': (0.9, 0.5), 'acc': (0.1, 0.4)}, step=1, height=None)

A header 'step 1', then a row per series in the given order: its colour (lines_view.hue), its name and
its value, right-aligned so the numbers line up. `height=None` wraps header and rows (`wrapped(count)`);
a fixed height clips the rows that do not fit. The colours are `look(TINT)`; sizes are the levers below.
"""
import math

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.lines_view import hue
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box_row, look

TINT = SLATE                    # the tint the header and the text are made from
SWATCH = 10.0                   # side of a series' colour square
GAP = 8.0                       # space between swatch, name and value
CUT = '…'                  # what a name that does not fit ends in
LONGEST = '-0.00000000000000000'  # as wide as the values `exact` usually gives
NONE = '-'                      # a value that is missing: a step out of range, None or NaN


def exact(value):
    """The shortest text that gives the value back: repr of a float, str of a stored int. A dash for None, NaN or no number."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        try:
            value = float(value)
        except (TypeError, ValueError):
            return NONE
    if isinstance(value, float) and math.isnan(value):
        return NONE
    return str(value) if isinstance(value, int) else repr(value)


def wrapped(count):
    """The height of the header and `count` rows."""
    return (count + 1) * box_row()


def wide(series):
    """The width that shows every name of `series` and the longest value uncut, at any step."""
    names = max((imgui.core._box_text(str(name)).x for name in series), default=0.0)
    return 2.0 * PAD + SWATCH + 2.0 * GAP + names + imgui.core._box_text(LONGEST).x


def cut(text, room):
    """`text`, or its start and end around CUT when it is wider than `room`: names that share a
    start still differ at the end."""
    if imgui.core._box_text(text).x <= room:
        return text
    short = lambda keep: text[:keep - keep // 2] + CUT + text[len(text) - keep // 2:]
    low, high = 0, len(text)
    while low < high:                               # the most characters that fit
        mid = (low + high + 1) // 2
        if imgui.core._box_text(short(mid)).x <= room:
            low = mid
        else:
            high = mid - 1
    return short(low)


def at(values, step):
    """The value of a series at `step`, or None when the step is None or out of range."""
    if isinstance(step, int) and not isinstance(step, bool) and 0 <= step < len(values or ()):
        return values[step]
    return None


@gui(listen=(), height=None)
def draw_readout(input_value: dict, step=None, width=0.0, height=0.0, canvas=None):
    """Show the values of every series in `input_value` at `step`. Read only."""
    series = input_value or {}
    row = box_row()
    if canvas.height is None:
        height = min(height, wrapped(len(series)))
    imgui.dummy(width, height)
    colors = look(TINT)
    ink = imgui.get_window_draw_list()
    ink.push_clip_rect(0.0, 0.0, width, height, True)

    head = f'step {step}' if step is not None else 'step'
    ink.add_text(PAD, (row - imgui.core._box_text(head).y) * 0.5, colors.dim, head)

    shown = [(name, exact(at(values, step))) for name, values in series.items()]
    column = max((imgui.core._box_text(value).x for _, value in shown), default=0.0)
    right = width - PAD
    for i, (name, value) in enumerate(shown, 1):
        top = i * row
        if top >= height:
            break
        ink.add_rect_filled(PAD, top + (row - SWATCH) * 0.5, PAD + SWATCH, top + (row + SWATCH) * 0.5, hue(name), ROUND)
        left = PAD + SWATCH + GAP
        label = cut(str(name), right - column - GAP - left)
        y = top + (row - imgui.core._box_text(label).y) * 0.5
        ink.add_text(left, y, colors.caret, label)
        ink.add_text(right - imgui.core._box_text(value).x, y, colors.text, value)
    ink.pop_clip_rect()
