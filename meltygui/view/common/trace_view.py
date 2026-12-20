"""Compare curves over a span of steps and read their exact values at one step.

    _, state.step = draw_trace(state.step, series=chosen, span=(lo, hi))

`series` is {name: equal-length sequence of floats}, steps are zero-based and `span` is inclusive.
The plot (plot_view.py) and the scrubber (scrub_view.py) share one box, so a press or drag on the
curves scrubs; the readout under them flows the step and each value, `repr` exact, onto as many
lines as the width needs. The sizes and colours are the levers below.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.plot_view import colors, draw_plot
from meltygui.view.common.scrub_view import draw_scrub
from meltygui.view.common.value_view import PAD, SLATE, box_row, look

GAP = 6.0                       # between the plot and the readout, and between readout chips
SWATCH = 8.0                    # side of a series' colour square in the readout
LOWEST = 48.0                   # the plot keeps at least this height when the readout is tall
EMPTY = {}


def chips(series, step):
    """The readout's entries: (colour or None, text)."""
    found, tints = [(None, f'step {step}')], colors(series)
    for name, values in series.items():
        value = values[step] if 0 <= step < len(values) else None
        found.append((tints[name], f'{name}  {"none" if value is None else repr(value)}'))
    return found


def flow(entries, width, line):
    """Place entries left to right, wrapping at width. Returns [(x, y, text width)] and the height."""
    places, x, y = [], 0.0, 0.0
    for tint, text in entries:
        wide = imgui.core._box_text(text).x + (SWATCH + PAD if tint else 0.0)
        if x and x + wide > width:
            x, y = 0.0, y + line
        places.append((x, y, wide))
        x += wide + 2 * GAP
    return places, (y + line if entries else 0.0)


def bounds(series, span):
    """The inclusive span clamped to the data, keeping the caller's tuple when it already fits."""
    last = max((len(values) for values in series.values()), default=0) - 1
    if span is None:
        return (0, last)
    lo, hi = max(span[0], 0), min(span[1], last)
    return span if (lo, hi) == tuple(span) else (lo, hi)


@gui
def draw_trace(input_value: int, series=None, span=None, width=0.0, height=0.0, canvas=None):
    """Curves of {name: floats} over the inclusive steps span=(lo, hi) (default: all), a scrubber over
    them and the exact value of each at the step. Returns (changed, step)."""
    series = EMPTY if series is None else series
    span = bounds(series, span)
    lo, hi = span
    step = input_value if isinstance(input_value, int) else lo
    shown = min(hi, max(lo, step)) if lo <= hi else step

    line = box_row()
    entries = chips(series, shown)
    places, below = flow(entries, width, line)
    tall = max(LOWEST, height - below - GAP) if canvas.height is not None else 160.0

    draw_plot(series, name='plot', span=span, mark=shown, left=0.0, top=0.0, width=width, height=tall)
    changed, step = draw_scrub(input_value, name='scrub', span=span, left=0.0, top=0.0, width=width, height=tall)

    top = tall + GAP
    imgui.dummy(width, top + below)
    table = look(SLATE)
    ink = imgui.get_window_draw_list()
    ink.push_clip_rect(0.0, top, width, top + below, True)
    for (tint, text), (x, y, _) in zip(entries, places):
        y += top
        if tint:
            middle = y + line * 0.5
            ink.add_rect_filled(x, middle - SWATCH * 0.5, x + SWATCH, middle + SWATCH * 0.5, (*tint, 1.0), 2.0)
            x += SWATCH + PAD
        ink.add_text(x, y + (line - imgui.core._box_text(text).y) * 0.5, table.text if tint else table.dim, text)
    ink.pop_clip_rect()
    return changed, step
