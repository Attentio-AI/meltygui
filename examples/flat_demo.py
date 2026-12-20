"""A training-run explorer: pick runs at the left, compare and scrub them in the middle, choose
the interval below.

    .venv/bin/python examples/flat_demo.py

Search the runs (try `3e-3 seed1`), tick a few, then search again: the ticked ones stay as chips.
Drag on the curves to scrub; Left and Right step. In the history at the bottom, drag to mark an
interval, press a mark to narrow around that event, double click or press All for the whole.
The made-up runs are flat_runs.py.
"""
from flat_runs import RUNS
from meltygui import columns, os_window, rows, save
from meltygui.rust import draw_brush, draw_run_picker, draw_trace


@save
class Explorer:
    chosen = []                 # names of the selected runs
    step = 0
    span = None                 # inclusive (lo, hi), None: the whole


KEPT = {}                       # names -> the dict of their curves, so a pane runs only when they change


def chosen():
    names = tuple(name for name in Explorer.chosen if name in RUNS)
    found = KEPT.get(names)
    if found is None:
        KEPT.clear()
        found = KEPT[names] = {name: RUNS[name] for name in names}
    return found


@os_window(name='Training runs', width=1400, height=860)
def explorer(split: list, stack: list):
    series = chosen()
    with columns(('runs', 'main'), sizes=split or (380, 1020), mins=(220, 400), padding=6) as panes:
        with panes.cell('runs'):
            draw_run_picker(Explorer.chosen, options=RUNS)
        with panes.cell('main'):
            with rows(('trace', 'brush'), sizes=stack or (660, 200), mins=(200, 90), padding=8) as stacked:
                with stacked.cell('trace'):
                    _, Explorer.step = draw_trace(Explorer.step, series=series, span=Explorer.span)
                with stacked.cell('brush'):
                    _, Explorer.span = draw_brush(Explorer.span, series=series)
                stack[:] = stacked.sizes()
        split[:] = panes.sizes()

