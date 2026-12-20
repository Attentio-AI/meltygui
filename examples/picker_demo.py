"""A training-run explorer: find runs among a hundred in the side pane, compare the chosen ones.

    .venv/bin/python examples/picker_demo.py

Type words of a name into the search ("adam 3e-4", "seed1 bs256"), press rows to shortlist them,
search again: the chips keep what was chosen. The chosen runs and the pane split are kept in
Explorer.pkl beside this file.
"""
import math
import random

from meltygui import columns, gui, os_window, save
from meltygui.rust import draw_run_picker, draw_sparkline

STEPS = 400
# Wide-gamut hues, a little above white so they read on HDR displays. Lever: the palette of the chart.
PALETTE = ((1.6, .45, .3, 1.), (.3, 1.3, .55, 1.), (.35, .6, 1.7, 1.), (1.4, 1.1, .25, 1.), (1.1, .4, 1.5, 1.))


def simulate():
    """{name: losses}: a hundred runs over the same steps, lower learning rates slower and smoother."""
    runs = {}
    rng = random.Random(7)
    for model in ('resnet18', 'resnet50', 'vit-s', 'vit-b', 'mlp'):
        for optimizer in ('adam', 'sgd'):
            for lr in ('1e-3', '3e-4'):
                for seed in range(5):
                    rate = float(lr) * (900 if optimizer == 'adam' else 400) * rng.uniform(.7, 1.3)
                    floor = rng.uniform(.05, .6)
                    noise = rng.uniform(.01, .08)
                    losses = tuple(floor + 2.3 * math.exp(-rate * step / STEPS * 10) + rng.gauss(0, noise)
                                   for step in range(STEPS))
                    runs[f'{model}-{optimizer}-lr{lr}-seed{seed}'] = losses
    return runs


RUNS = simulate()
SPAN = (min(map(min, RUNS.values())), max(map(max, RUNS.values())))


@save
class Explorer:
    chosen = []
    split = []


@gui
def chart(input_value: list, runs=None, span=None):
    """The chosen runs over each other on one scale."""
    for at, name in enumerate(input_value):
        if name in runs:
            draw_sparkline(runs[name], key=name, span=span, color=PALETTE[at % len(PALETTE)],
                           left=0.0, top=0.0, height=1e8)


@os_window(name='Training runs', app_id='meltygui-picker-demo', width=1100, height=760)
def app():
    with columns(('runs', 'chart'), sizes=Explorer.split or (380, None)) as panes:
        with panes.cell('runs'):
            draw_run_picker(Explorer.chosen, options=RUNS)
        with panes.cell('chart'):
            chart(Explorer.chosen, runs=RUNS, span=SPAN)
        Explorer.split[:] = panes.sizes()
