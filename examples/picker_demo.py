"""A training-run explorer: find runs among a hundred, shortlist several, change your mind.

    .venv/bin/python examples/picker_demo.py

Type in the search field (`lr3e-4 vit` keeps runs with both terms), press rows to shortlist,
press a chip to drop it, drag across rows to set several at once (drag back to undo).
The shortlist survives any query and a restart (Explorer.pkl here).
`--first` runs the first version of the picker (examples/run_picker_first.py) to compare.
"""
import math
import random
import sys

from meltygui import columns, gui, imgui, os_window, save
from meltygui.rust import draw_run_picker, draw_sparkline
from meltygui.view.common.run_picker_view import scale

if '--first' in sys.argv:
    from run_picker_first import draw_run_picker
from meltygui.view.common.value_view import PAD, SLATE, look, row

STEPS = 400


def curves():
    """100 runs: name -> loss per step. A few diverge, one has a NaN gap."""
    rng = random.Random(7)
    runs = {}
    for arch in ('mlp', 'conv', 'vit', 'rnn'):
        for lr in ('1e-3', '3e-4', '1e-4', '3e-5'):
            for seed in range(6):
                floor, rate = rng.uniform(.2, .9), float(lr) * rng.uniform(15, 40)
                blowup = arch == 'rnn' and lr == '1e-3' and seed % 2
                runs[f'{arch}/lr{lr}/seed{seed}'] = tuple(
                    floor + 2.0 * math.exp(-rate * t) + rng.gauss(0, .03) + (t / STEPS) ** 3 * 4 * blowup
                    for t in range(STEPS))
    for name in ('baseline', 'baseline-long', 'ablation-no-norm', 'ablation-no-warmup'):
        values = [.5 + 2.0 * math.exp(-.02 * t) + rng.gauss(0, .03) for t in range(STEPS)]
        if name == 'ablation-no-norm':
            values[150:170] = [math.nan] * 20
        runs[name] = tuple(values)
    return runs


RUNS = curves()
SPAN = scale(RUNS)


@gui(listen=())
def shortlist(input_value: list, width=0.0, height=0.0):
    """The chosen runs, one labelled curve each, on the picker's scale."""
    line, label = row() * 3.0, row()
    for at, name in enumerate(input_value):
        top = at * (line + label + PAD)
        imgui.get_window_draw_list().add_text(0.0, top, look(SLATE).text, name)
        draw_sparkline(RUNS.get(name, ()), key=name, span=SPAN, left=0.0, top=top + label, width=width, height=line)


@save
class Explorer:
    chosen = []
    split = []


@os_window(name='Runs', app_id='meltygui-picker-demo', width=900, height=640)
def explorer(width=None, height=None):
    with columns(('picker', 'curves'), sizes=Explorer.split or (300, None), padding=8) as panes:
        with panes.cell('picker'):
            draw_run_picker(Explorer.chosen, options=RUNS)
        with panes.cell('curves'):
            shortlist(Explorer.chosen)
        Explorer.split[:] = panes.sizes()
