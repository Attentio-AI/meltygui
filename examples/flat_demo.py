"""A training-run explorer: find runs, compare them over an interval, read them at a step.

    .venv/bin/python examples/flat_demo.py

Type in the search field on the left (`lr3e-4 seed1`), press rows to shortlist runs, shift-press for
a range. Clearing the search keeps the shortlist. Drag over the curves to scrub; the column on the
right reads every chosen run at that step. In the strip at the bottom drag the window, its edges or
sweep a new one; the wheel zooms, a double-click returns to the whole history.
The state is `Explorer`, kept in Explorer.pkl beside this file. The runs are made in flat_runs.py.
"""
from flat_runs import make
from meltygui import columns, os_window, rows, save
from meltygui.rust import draw_brush, draw_run_picker, draw_trace

runs = make()


@save
class Explorer:
    chosen = []                 # names, in the order they were shortlisted
    step = 0
    span = None                 # the inclusive (lo, hi) the trace shows; None is the whole history
    sides = []                  # the picker's and the main pane's widths
    stack = []                  # the trace's and the brush's heights


class Picked:
    """{name: values} of the chosen runs, the same dict while the choice is unchanged."""

    def __init__(self):
        self.names = None
        self.series = {}

    def of(self, chosen):
        names = tuple(chosen)
        if names != self.names:
            self.names = names
            self.series = {name: runs[name] for name in names if name in runs}
        return self.series


picked = Picked()


@os_window(name='Runs', app_id='meltygui-flat-demo', width=1400, height=820)
def explorer():
    chosen = picked.of(Explorer.chosen)
    with columns(('runs', 'main'), sizes=Explorer.sides or (300, None), mins=(180, 360), padding=8) as panes:
        with panes.cell('runs'):
            draw_run_picker(Explorer.chosen, options=runs)
        with panes.cell('main'):
            with rows(('trace', 'brush'), sizes=Explorer.stack or (None, 130), mins=(160, 70), padding=4) as stack:
                with stack.cell('trace'):
                    _, Explorer.step = draw_trace(Explorer.step, series=chosen, span=Explorer.span)
                with stack.cell('brush'):
                    _, Explorer.span = draw_brush(Explorer.span, series=chosen)
                Explorer.stack[:] = stack.sizes()
        Explorer.sides[:] = panes.sizes()

