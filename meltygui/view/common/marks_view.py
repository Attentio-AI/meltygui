"""A thin strip of marks at chosen steps of the span, and the events worth marking.

    _, state.event = draw_marks(state.event, steps=events(runs.values()), span=(lo, hi), width=1e8)

`steps` are zero-based ints, `input_value` is the chosen one (or None). A press on a mark returns
(True, step). `events(series, count=8, spacing=None)` finds the steps with the biggest jump of any
series, in `series` as a dict name -> floats or an iterable of such sequences.
The levers: `HEIGHT` of the wrapped strip, `SIZE` of a mark, `GRAB` reach of the pointer.
"""
import warnings

import numpy as np

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.lines_view import place
from meltygui.view.common.value_view import SLATE, look

HEIGHT = 14.0                   # wrapped height of the strip
SIZE = 4.5                      # half width of a mark
GRAB = 8.0                      # pixels from a mark the pointer still takes it
CHOSEN = (1.6, 1.45, 0.7, 1.0)  # the chosen mark, brighter than white
TINY = 1e-12                    # guard for a series that never changes


def events(series, count=8, spacing=None):
    """The `count` steps with the biggest jump |v[t] - v[t-1]| in units of each series' median
    absolute jump, at least `spacing` steps apart (default n / (4 count)). Sorted ascending."""
    rows = list(series.values() if hasattr(series, 'values') else series)
    if not rows or count < 1:
        return []
    data = np.asarray(rows, dtype=float)
    if data.ndim != 2 or data.shape[1] < 2:
        return []
    jump = np.abs(np.diff(data, axis=1))
    jump[~np.isfinite(jump)] = np.nan
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')           # an all-NaN series has no scale and no score
        scale = np.nanmedian(jump, axis=1, keepdims=True)
        score = np.nanmax(jump / np.where(scale > TINY, scale, TINY), axis=0)
    score[~(score > 0)] = -np.inf                 # NaN and flat steps are no events
    gap = max(1, data.shape[1] // (4 * count)) if spacing is None else max(1, int(spacing))
    taken = []
    for i in np.argsort(-score, kind='stable'):
        if score[i] == -np.inf or len(taken) == count:
            break
        if all(abs(i - j) >= gap for j in taken):
            taken.append(int(i))
    return sorted(i + 1 for i in taken)


@gui(height=None)
def draw_marks(input_value=None, steps=(), span=None, width=0.0, height=0.0, canvas=None, event=None):
    """Marks at `steps` inside `span`. Returns (changed, step): a press on the mark nearest the
    pointer within GRAB picks it. The mark under the pointer is lit."""
    pressed = event.left_mouse_down()
    event.mouse_moved()
    over = event.is_hovered()
    if canvas.height is None:
        height = min(height, HEIGHT)
    imgui.dummy(width, height)
    if span is None:
        return False, input_value
    lo, hi = span
    shown = [(place(s, span, width), s) for s in steps if lo <= s <= hi]
    near = None
    if shown and (over or pressed):
        gap, near = min((abs(x - event.x), s) for x, s in shown)
        if gap > GRAB:
            near = None
    colors = look(SLATE)
    ink = imgui.get_window_draw_list()
    for x, s in shown:
        if s == input_value:
            color, top = CHOSEN, 1.0
        else:
            color, top = (colors.caret if s == near else colors.dim), 2.0
        ink.add_triangle_filled(x - SIZE, top, x + SIZE, top, x, height - 1.0, color)
    if pressed and near is not None and near != input_value:
        return True, near
    return False, input_value
