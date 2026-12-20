"""The exact value of every series at one step, a row each, read only.

    draw_readout(step, series={'loss': (1.5, 1.25), 'val': (2.0, nan)}, width=None)

`width=None` wraps to the swatch, the widest name and the widest value. A fixed width too narrow for
both puts each value on a line under its name, so neither is cut. `height=None` wraps to the lines, a
fixed height stops at its last whole row. Levers: SWATCH and GAP below, `look(SLATE)` for the text and the dash. The swatch is `tint(name)`.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.curves_view import tint
from meltygui.view.common.value_view import ROUND, SLATE, look, row

SWATCH = 8.0      # side of the color square
GAP = 6.0         # space between swatch, name and value
MISSING = '-'     # shown where a series has no value at the step


def shown(values, step):
    """The exact text of `values[step]`, or None where the step is outside."""
    if values is None or not 0 <= step < len(values):
        return None
    return repr(float(values[step]))


@gui(height=None)
def draw_readout(input_value: int = 0, series=None, width=0.0, height=0.0, canvas=None):
    """Names and exact values of `series` (name -> tuple of floats) at step `input_value`."""
    names = list(series or ())
    high = row()
    texts = [shown(series[name], input_value) for name in names]
    size = imgui.core._box_text
    dash = size(MISSING).x
    names_x = [size(str(name)).x for name in names]
    values_x = [dash if text is None else size(text).x for text in texts]
    natural = SWATCH + GAP + max(names_x, default=0.0) + GAP + max(values_x, default=0.0)
    if canvas.width is None:
        width = min(width, natural)
    lines = 1 if width >= natural else 2       # too narrow: the value goes under its name
    if canvas.height is None:
        height = min(height, high * lines * len(names))
    imgui.dummy(width, height)

    colors = look(SLATE)
    ink = imgui.get_window_draw_list()
    ink.push_clip_rect(0.0, 0.0, width, height, True)
    lift = (high - size('M').y) * 0.5
    for i, name in enumerate(names):
        top = i * high * lines
        if top + high * lines > height:
            break
        ink.add_rect_filled(0.0, top + (high - SWATCH) * 0.5, SWATCH, top + (high + SWATCH) * 0.5, tint(name), ROUND / 2)
        ink.push_clip_rect(SWATCH + GAP, top, width - (values_x[i] + GAP if lines == 1 else 0.0), top + high, True)
        ink.add_text(SWATCH + GAP, top + lift, colors.text, str(name))
        ink.pop_clip_rect()
        left = max(0.0, width - values_x[i])
        ink.add_text(left, top + high * (lines - 1) + lift, colors.dim if texts[i] is None else colors.text,
                     texts[i] or MISSING)
    ink.pop_clip_rect()
