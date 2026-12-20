"""Training runs: `draw_brush` over the whole history, `draw_curves` of the interval it holds.

    .venv/bin/python examples/brush_demo.py

Pick runs in the tabs (shift-click toggles one). In the strip: drag out an interval around an
event, drag its edges or the interval itself, double click for the whole history. The plot
below shows the interval. The runs are in training_runs.py.
"""
from meltygui import os_window, rows, save
from meltygui.rust import draw_brush, draw_curves, draw_tabs

from training_runs import NAMES, chosen


@save
class Explorer:
    picked = ['baseline', 'warm restart']
    span = None


@os_window
def explorer():
    with rows(('runs', 'brush', 'detail'), fixed=(40, 72, None)) as frame:
        with frame.cell('runs'):
            _, Explorer.picked = draw_tabs(Explorer.picked, options=NAMES)
        picked = chosen(Explorer.picked)
        with frame.cell('brush'):
            _, Explorer.span = draw_brush(Explorer.span, series=picked)
        with frame.cell('detail'):
            draw_curves(picked, span=Explorer.span)
