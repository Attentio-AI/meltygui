"""Where something happened in a training history, as marks you can jump to.

    found = events(chosen)                                   # ((step, name), ...): spikes and divergence
    _, state.span = draw_marks(state.span, marks=found, limits=(0, n - 1))

A run has an event at a step where it changes SPIKE times more than it typically does from one
step to the next, and where it stops reporting (the first nan after a finite value). The first
`SETTLE` share of the history is left out: every run falls fast there. Marks stand in the run's
colour above the brush; pointing at one names it, a press centres the span on it at its width
(the whole span narrows to `ZOOM` of the history). Levers: `SPIKE`, `SETTLE`, `APART`, `ZOOM`.
"""
import numpy as np

import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.series_view import array, ink, place
from meltygui.view.common.value_view import PAD, SLATE, high, look

SPIKE = 8.                      # a step change this many times the run's median step change is an event
SETTLE = .02                    # share of the history at the start where nothing counts
APART = 50                      # steps within which one run's events are one
ZOOM = .1                       # share of the history a press narrows the whole span to
REACH = 6.                      # pixels around a mark that a press or the pointer finds it in
MARK = 3.                       # half width of a mark


def events(series):
    """((step, name), ...) in step order: where a run jumps, or stops reporting."""
    found = []
    for name, values in (series or {}).items():
        _, floats, _, _ = array(name, values)
        if floats.size < 3:
            continue
        start = int(floats.size * SETTLE)
        change = np.abs(np.diff(floats))
        typical = np.nanmedian(change) if np.isfinite(change).any() else np.nan
        hits = []
        if typical > 0:
            hits = (np.flatnonzero(change[start:] > SPIKE * typical) + start + 1).tolist()
        gone = np.isnan(floats)
        if gone.any() and not gone.all():
            first = int(np.argmax(~gone))
            later = np.flatnonzero(gone[first:])
            if later.size:
                hits.append(int(later[0] + first))
        last = -APART
        for step in sorted(hits):
            if step - last >= APART:
                found.append((step, name))
                last = step
    return tuple(sorted(found))


class Found:
    """`events` of the series last given, kept while it is the same dict."""

    def __init__(self):
        self.series = None
        self.marks = ()

    def of(self, series):
        if series is not self.series:
            self.series, self.marks = series, events(series)
        return self.marks


def centre(step, span, limits):
    lo, hi = limits
    size = span[1] - span[0] + 1
    if (span[0], span[1]) == (lo, hi):
        size = max(1, round((hi - lo + 1) * ZOOM))
    start = min(max(step - (size - 1) // 2, lo), hi - size + 1)     # the middle of the span is the step
    return start, start + size - 1


@gui(height=None, cursor=mouse_cursor.HAND, no_save=('over',))
def draw_marks(input_value: object = None, marks=(), limits=(0, 0), over=None, width=0., height=0.,
               canvas=None, draw_state=None, event=None):
    """Returns (changed, span): the span centred on a pressed mark, else `input_value` as given.
    As high as a line of text unless given a height."""
    height = high(height, canvas)
    pressed = event.left_mouse_down()
    event.mouse_moved()
    hot = event.is_hovered()
    xs = [place(step, limits, width) for step, _ in marks]
    near = None
    if hot or pressed:
        gaps = [abs(x - event.x) for x in xs]
        if gaps and min(gaps) <= REACH:
            near = gaps.index(min(gaps))
    if near != over:
        draw_state.over = near
    event.reach(*((0., 0., width, height) if near is not None else (0., 0., 0., 0.)))
    changed, span = False, input_value
    if pressed and near is not None:
        now = tuple(input_value) if input_value is not None else limits
        span = centre(marks[near][0], now, limits)
        changed = span != now

    draw = imgui.get_window_draw_list()
    colors = look(SLATE)
    for i, ((step, name), x) in enumerate(zip(marks, xs)):
        wide = MARK + 1. if i == near else MARK
        draw.add_triangle_filled(x - wide, 1., x + wide, 1., x, height - 2., ink(name, 1. if i == near else .8))
    if near is not None:
        step, name = marks[near]
        text = f'{name}  step {step}'
        size = imgui.core._box_text(text)
        x = min(max(xs[near] + REACH, 0.), max(width - size.x - PAD, 0.))
        if xs[near] + REACH + size.x > width:
            x = max(xs[near] - REACH - size.x, 0.)
        draw.add_rect_filled(x - 2., 0., x + size.x + 2., height, (*colors.field[:3], .9), 3.)
        draw.add_text(x, (height - size.y) * .5, colors.text, text)
    return changed, span
