"""Compare chosen curves over an inclusive step interval, scrub to a step and read their exact
values there together.

    changed, step = draw_trace(step, series=chosen, span=(lo, hi))

`series` is name -> equal-length sequence of floats; `span=None` shows every step. The plot is
`draw_lines`, the scrub is `draw_cursor` over it, the values are `draw_readout` beside it (below
it when the pane is narrower than `NARROW`). A press or drag on the plot moves the step; after a
press the arrows step through it.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.cursor_view import draw_cursor
from meltygui.view.common.lines_view import draw_lines
from meltygui.view.common.readout_view import draw_readout
from meltygui.view.common.steps import whole
from meltygui.view.common.value_view import row

SIDE = 400.                     # width of the values column
NARROW = 3 * SIDE               # below this pane width the values go under the plot
GAP = 8.


def values(series, step):
    """name -> the value at `step`, None where a series has none."""
    return {name: (curve[step] if 0 <= step < len(curve) else None) for name, curve in series.items()}


class Probe:
    """The step under the pointer, written by draw_cursor; None while it is away."""
    def __init__(self):
        self.step = None


@gui(listen=(), height=None)
def readings(input_value: Probe, series=None, step=0, width=0.):
    """The values at the hovered step, else at `step`. Runs when the probe moves, not the plot."""
    shown = step if input_value.step is None else input_value.step
    draw_readout(values(series, shown), name='values', width=width)


@gui(no_save=('probe',))
def draw_trace(input_value: int, probe: Probe, series=None, span=None, width=0., height=0.):
    """Returns (changed, step) with an int step."""
    series = series or {}
    span = tuple(span) if span is not None else whole(series)
    step = int(input_value)
    beside = width >= NARROW
    if beside:
        wide, tall = width - SIDE - GAP, height
    else:
        wide, tall = width, max(height - len(series) * row() - GAP, 0.)
    draw_lines(series, name='plot', span=span, left=0., top=0., width=wide, height=tall)
    changed, step = draw_cursor(step, name='cursor', span=span, probe=probe, left=0., top=0., width=wide, height=tall)
    if beside:
        readings(probe, name='values', series=series, step=step, left=wide + GAP, top=0., width=SIDE)
    else:
        readings(probe, name='values', series=series, step=step, left=0., top=tall + GAP, width=width)
    return changed, step
