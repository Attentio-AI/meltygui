"""Compare training runs: pick runs, set the span, scrub the curves.

    .venv/bin/python examples/trace_demo.py

Tabs pick the runs (shift-click adds or removes one), the two numbers are the inclusive span, and a
press or drag on the curves sets the step; Left/Right, Shift for 10, Home and End move it too.
The runs are made up here; RUNS is the lever for real data.
"""
import math
import random

from meltygui import os_window, save
from meltygui import imgui
from meltygui.rust import draw_int, draw_tabs, draw_trace

STEPS = 3000


def run(seed, rate, floor):
    """A noisy decaying loss, with the odd spike."""
    rng = random.Random(seed)
    return tuple(floor + 2.5 * math.exp(-rate * s) + 0.05 * rng.random() + (0.8 if rng.random() < 0.002 else 0.0)
                 for s in range(STEPS))


RUNS = {name: run(i, rate, floor) for i, (name, rate, floor) in enumerate((
    ('lr 3e-4', 0.0020, 0.30), ('lr 1e-3', 0.0035, 0.26), ('lr 3e-3', 0.0050, 0.34), ('cosine', 0.0028, 0.22)))}
NAMES = tuple(RUNS)


@save
class Explorer:
    chosen = ['lr 3e-4', 'lr 1e-3']
    lo = 0
    hi = STEPS - 1
    step = 500


PICKED = {}                     # (names) -> {name: run}: one dict per selection, so the trace reruns only on change


def picked(names):
    key = tuple(names)
    if key not in PICKED:
        PICKED.clear()
        PICKED[key] = {name: RUNS[name] for name in key if name in RUNS}
    return PICKED[key]


SPANS = {}


def span(lo, hi):
    return SPANS.setdefault((lo, hi), (lo, hi))


@os_window
def trace_demo():
    _, Explorer.chosen = draw_tabs(Explorer.chosen, options=NAMES, name='runs', width=None)
    imgui.same_line()
    _, Explorer.lo = draw_int(Explorer.lo, name='lo', width=80.0)
    imgui.same_line()
    _, Explorer.hi = draw_int(Explorer.hi, name='hi', width=80.0)
    _, Explorer.step = draw_trace(Explorer.step, series=picked(Explorer.chosen), span=span(Explorer.lo, Explorer.hi))

