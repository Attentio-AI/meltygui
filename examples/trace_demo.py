"""A training-run explorer: pick runs, set a step span, scrub the curves and read the values.

    .venv/bin/python examples/trace_demo.py

Click run names to choose them (Shift-click adds or removes one). Drag on the curves to scrub,
or click them and use Left and Right. The step, the choice and the span are kept in Explorer.pkl
beside this file.
"""
import numpy as np

from meltygui import columns, gui, os_window, save
from meltygui.rust import draw_int, draw_tabs, draw_trace

STEPS = 5000                    # steps per run
NAMES = ('baseline', 'lr=3e-4', 'lr=1e-3', 'lr=3e-3', 'wd=0.1', 'warmup=500', 'batch=2x', 'diverged')


def make_runs():
    """Loss curves: a decay per run with noise, one that blows up halfway."""
    rng = np.random.default_rng(7)
    t = np.arange(STEPS, dtype=float)
    runs = {}
    for i, name in enumerate(NAMES):
        rate = 1.5e-3 * (1. + .35 * i)
        floor = .35 + .04 * ((i * 5) % 7)
        loss = floor + 2.2 * np.exp(-rate * t) + .03 * rng.standard_normal(STEPS) * np.exp(-t / 3000.)
        if name == 'diverged':
            loss[STEPS // 2:] += np.cumsum(rng.random(STEPS - STEPS // 2)) * 2e-3
            loss[-200:] = np.nan
        runs[name] = tuple(loss.tolist())
    return runs


RUNS = make_runs()


@save
class Explorer:
    step = 0
    picked = ['baseline', 'lr=1e-3', 'wd=0.1']
    lo = 0
    hi = STEPS - 1


@gui
def sidebar(input_value: type):
    """The choice and the span: one view, since every view called in a cell takes the whole cell.
    It edits the model in place and says so, which runs the root that builds `chosen`."""
    picked, input_value.picked = draw_tabs(input_value.picked, options=NAMES)
    lo, input_value.lo = draw_int(input_value.lo, name='lo')
    hi, input_value.hi = draw_int(input_value.hi, name='hi')
    return picked or lo or hi, input_value


@os_window(name='Training runs', app_id='meltygui-trace-demo', width=1200, height=720)
def explorer(split: list):
    with columns(('runs', 'trace'), sizes=split or (230, None), mins=(150, 300)) as panes:
        with panes.cell('runs'):
            sidebar(Explorer)
        with panes.cell('trace'):
            chosen = {name: RUNS[name] for name in Explorer.picked}
            _, Explorer.step = draw_trace(Explorer.step, series=chosen, span=(Explorer.lo, Explorer.hi))
        split[:] = panes.sizes()

