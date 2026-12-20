"""A readout: the exact value of each series at one step, a row per series in dict order.

    draw_readout(chosen, step=step)                 # swatch in ink(name), name, value right-aligned
    draw_readout(chosen, step=step, width=None)     # as wide as its widest row
    draw_readout(chosen, step=step, against=pin)    # and each value's change since step `pin`

A long name is cut at the right edge; the value stays. The levers are SWATCH, GAP and MISSING.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.curves_view import ink
from meltygui.view.common.value_view import PAD, SLATE, look, row

SWATCH = 10.                    # side of a series' colour square
GAP = 12.                       # space between a name and its value
MISSING = 'missing'             # shown for a step a series does not have
DELTA = '+.6g'                  # how a change since `against` is written


def exact(value):
    """The shortest text that round-trips the float ('nan', 'inf', '-inf' included)."""
    return repr(float(value))


def _text(text):
    return imgui.core._box_text(text).x


def change(values, step, against):
    """values[step] - values[against] as signed text, '' where either is missing."""
    if not (0 <= step < len(values) and 0 <= against < len(values)):
        return ''
    return format(float(values[step]) - float(values[against]), DELTA)


@gui(height=None, listen=())
def draw_readout(input_value: dict = None, step=0, against=None, width=0., height=0., canvas=None):
    """Read only. Height wraps to rows x row(); `width=None` wraps to the widest row. With `against`
    a step, a last column shows each change since it."""
    if not input_value:
        return
    table = look(SLATE)
    line = row()
    rows = []                                   # (name, ink, text, is_missing, change)
    for name, values in input_value.items():
        shown = exact(values[step]) if 0 <= step < len(values) else None
        moved = '' if against is None else change(values, step, against)
        rows.append((str(name), ink(name), shown or MISSING, shown is None, moved))
    side = max(_text(d) for *_, d in rows) + GAP if against is not None else 0.
    if canvas.width is None:
        width = min(width, max(PAD + SWATCH + 4. + _text(n) + GAP + _text(v) + side + PAD for n, _, v, _, _ in rows))
    if canvas.height is None:
        height = min(height, line * len(rows))
    imgui.dummy(width, height)
    draw_list = imgui.get_window_draw_list()
    top = max(0., (line - imgui.core._box_text('').y) * .5)
    for i, (name, color, value, missing, moved) in enumerate(rows):
        y = i * line
        if y >= height:
            break
        s = y + (line - SWATCH) * .5
        draw_list.add_rect_filled(PAD, s, PAD + SWATCH, s + SWATCH, color)
        if moved:
            draw_list.add_text(width - PAD - _text(moved), y + top, table.dim, moved)
        right = width - PAD - side - _text(value)
        x = PAD + SWATCH + 4.
        draw_list.push_clip_rect(x, y, max(x, right - GAP), y + line, True)     # the name gives way to the value
        draw_list.add_text(x, y + top, table.text, name)
        draw_list.pop_clip_rect()
        draw_list.add_text(max(right, x), y + top, table.dim if missing else table.text, value)
