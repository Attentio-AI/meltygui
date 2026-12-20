"""The explorer of flat_demo.py, with what I wished for after using it.

    .venv/bin/python examples/flat_demo_next.py

1. Select a diverging run (search `3e-3 seed1`): in flat_demo.py its blow-up flattens every other
   curve of the history to a line. Here the history draws each curve in its own range, so the
   spikes of every run stay visible. The main plot keeps the real values.
2. Press a mark in the history: the interval narrows around the event and the step lands on it,
   so the readout shows every run's value at the event at once.
`LOW` and `HIGH` set how much of each curve's range the history shows.
"""
import numpy as np

from flat_runs import RUNS
from meltygui import columns, os_window, rows, save
from meltygui.rust import draw_brush, draw_run_picker, draw_trace

LOW, HIGH = 1.0, 99.0           # percentiles of a curve that span the history's height
SHAPES = {}                     # name -> the curve scaled to its own range, made once
KEPT = {}                       # names -> (curves, shapes), so a pane runs only when they change


@save
class Next:
    chosen = []
    step = 0
    span = None
    mark = None                 # the event last pressed in the history


def shape(name):
    found = SHAPES.get(name)
    if found is None:
        values = np.asarray(RUNS[name])
        low, high = np.nanpercentile(values, (LOW, HIGH))
        found = SHAPES[name] = tuple(np.clip((values - low) / ((high - low) or 1.0), -0.1, 1.1).tolist())
    return found


def chosen():
    names = tuple(name for name in Next.chosen if name in RUNS)
    found = KEPT.get(names)
    if found is None:
        KEPT.clear()
        found = KEPT[names] = ({name: RUNS[name] for name in names}, {name: shape(name) for name in names})
    return found


@os_window(name='Training runs, next', width=1400, height=860)
def explorer(split: list, stack: list):
    series, shapes = chosen()
    with columns(('runs', 'main'), sizes=split or (380, 1020), mins=(220, 400), padding=6) as panes:
        with panes.cell('runs'):
            draw_run_picker(Next.chosen, options=RUNS)
        with panes.cell('main'):
            with rows(('trace', 'brush'), sizes=stack or (660, 200), mins=(200, 90), padding=8) as stacked:
                with stacked.cell('brush'):
                    _, Next.span, brush = draw_brush(Next.span, series=shapes, return_extras=True)
                    if brush.mark is not None and brush.mark != Next.mark:
                        Next.mark = Next.step = brush.mark
                with stacked.cell('trace'):
                    _, Next.step = draw_trace(Next.step, series=series, span=Next.span)
                stack[:] = stacked.sizes()
        split[:] = panes.sizes()
