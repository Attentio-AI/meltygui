"""A training-run explorer: shortlist runs in the side pane, see their curves beside it.

    .venv/bin/python examples/picker_demo.py

Type in the search ("adam 3e-4"), press rows to shortlist, search again: the shortlist on top
keeps every choice. Its close marks drop one. The choices are kept in Explorer.pkl beside this file.
"""
import math
import random

from meltygui import columns, gui, imgui, os_window, save
from meltygui.rust import draw_run_picker, draw_sparkline

STEPS = 200
CURVE = 96.0                    # height of a shortlisted run's curve in the right pane


def make_runs(count=100):
    """{name: loss by step}: a made-up sweep, the same on every launch."""
    runs = {}
    rng = random.Random(7)
    for i in range(count):
        lr = rng.choice(('1e-4', '3e-4', '1e-3', '3e-3'))
        optimizer = rng.choice(('adam', 'sgd', 'lion'))
        batch = rng.choice((32, 64, 128))
        rate, floor = float(lr) * 900, rng.uniform(.2, .9)
        runs[f'{optimizer}_lr{lr}_bs{batch}_s{i}'] = tuple(
            floor + 2.5 * math.exp(-rate * step / STEPS) + rng.gauss(0, .03) for step in range(STEPS))
    return runs


RUNS = make_runs()


@save
class Explorer:
    chosen = []


@gui(scroll=True)
def curves(input_value: list, options=None, width=0.0):
    """The shortlisted runs, each a name over a large curve."""
    step = imgui.get_text_line_height() + CURVE + 12.0
    for at, name in enumerate(input_value):
        imgui.get_window_draw_list().add_text(0.0, at * step, (.8, .85, .9, 1.), name)
        draw_sparkline(options[name], key=name, left=0.0, top=at * step + step - CURVE - 8.0, width=width,
                       height=CURVE)


@os_window(width=1100, height=760)
def picker_demo(split: list):
    with columns(('runs', 'curves'), sizes=split or (360, None)) as panes:
        with panes.cell('runs'):
            draw_run_picker(Explorer.chosen, options=RUNS)
        with panes.cell('curves'):
            curves(Explorer.chosen, options=RUNS)
        split[:] = panes.sizes()
