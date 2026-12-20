"""A training-run explorer over a hundred synthetic runs.

    .venv/bin/python examples/flat_demo.py

Search and shortlist runs on the left, scrub the chosen curves in the main pane, narrow the
interval in the strip under it (double-click or Whole to see every step again). The choices,
interval, step and pane sizes are kept in Explorer.pkl beside this file.
"""
import math
import random

from meltygui import columns, os_window, rows, save
from meltygui.rust import draw_brush, draw_run_picker, draw_trace

STEPS = 2000                    # length of every run
SIDE = 300                      # the picker pane's starting width
STRIP = 130                     # the brush pane's height


def curve(seed):
    """A loss curve: a decay to a floor, noise, a warm restart and the odd spike."""
    rng = random.Random(seed)
    start, floor, pace = rng.uniform(2., 4.), rng.uniform(.05, .6), rng.uniform(150., 700.)
    restart = rng.randrange(600, STEPS - 200)
    spikes = {rng.randrange(STEPS): rng.uniform(.5, 2.) for _ in range(rng.randrange(4))}
    values, kick = [], 0.
    for step in range(STEPS):
        kick = kick * .9 + spikes.get(step, 0.)
        since = step if step < restart else (step - restart) * 1.6 + 120
        values.append(floor + (start - floor) * math.exp(-since / pace) + kick + rng.gauss(0., .015))
    return tuple(values)


def runs():
    names = {}
    for index in range(100):
        rng = random.Random(index)
        lr = rng.choice(('1e-3', '3e-4', '1e-4', '3e-5'))
        batch = rng.choice((32, 64, 128, 256))
        model = rng.choice(('tiny', 'small', 'base', 'large'))
        names[f'{model}-lr{lr}-bs{batch}-s{index}'] = curve(index)
    return names


RUNS = runs()
PICKED = {}                     # tuple(selection) -> the chosen dict, so its identity holds while unchanged


@save
class Explorer:
    selection = []
    span = None
    step = 0
    split = []


def chosen():
    key = tuple(Explorer.selection)
    if key not in PICKED:
        PICKED.clear()
        PICKED[key] = {name: RUNS[name] for name in key if name in RUNS}
    return PICKED[key]


@os_window(name='Training runs', app_id='meltygui-flat-demo', width=1400, height=860)
def explorer():
    series = chosen()
    with columns(('runs', 'main'), sizes=Explorer.split or (SIDE, None), padding=8) as panes:
        with panes.cell('runs'):
            draw_run_picker(Explorer.selection, options=RUNS)
        with panes.cell('main'):
            with rows(('trace', 'brush'), fixed=(None, STRIP), padding=4) as stack:
                with stack.cell('trace'):
                    _, Explorer.step = draw_trace(Explorer.step, series=series, span=Explorer.span)
                with stack.cell('brush'):
                    _, Explorer.span = draw_brush(Explorer.span, series=series)
        Explorer.split = panes.sizes()
