"""trace_demo.py with the span chosen on an overview of the whole run.

    .venv/bin/python examples/trace_span_demo.py

The strip under the tabs shows every step: drag across it for a new span, inside the band to slide
it, at an edge to move that edge; a double click shows everything. Below, scrub the span's curves.
"""
import math
import random

from meltygui import gui, os_window, save
from meltygui.rust import draw_plot, draw_span, draw_tabs, draw_trace

STEPS = 3000
EXTENT = (0, STEPS - 1)
OVERVIEW = 64.0                 # height of the whole-run strip, GAP of it below the strip
GAP = 8.0


def run(seed, rate, floor):
    """A noisy decaying loss, with the odd spike."""
    rng = random.Random(seed)
    return tuple(floor + 2.5 * math.exp(-rate * s) + 0.05 * rng.random() + (0.8 if rng.random() < 0.002 else 0.0)
                 for s in range(STEPS))


RUNS = {name: run(i, rate, floor) for i, (name, rate, floor) in enumerate((
    ('lr 3e-4', 0.0020, 0.30), ('lr 1e-3', 0.0035, 0.26), ('lr 3e-3', 0.0050, 0.34), ('cosine', 0.0028, 0.22)))}
NAMES = tuple(RUNS)
PICKED = {}


def picked(names):
    key = tuple(names)
    if key not in PICKED:
        PICKED.clear()
        PICKED[key] = {name: RUNS[name] for name in key if name in RUNS}
    return PICKED[key]


@save
class Zoom:
    chosen = ['lr 3e-4', 'lr 1e-3']
    span = (0, STEPS - 1)
    step = 500


@gui
def overview(input_value: tuple, series=None, width=0.0, height=0.0):
    """The whole run under a span selector on the same axis."""
    strip = height - GAP
    draw_plot(series, name='whole', left=0.0, top=0.0, width=width, height=strip)
    return draw_span(input_value, name='span', extent=EXTENT, left=0.0, top=0.0, width=width, height=strip)


@os_window
def trace_span_demo():
    _, Zoom.chosen = draw_tabs(Zoom.chosen, options=NAMES, name='runs', width=None)
    series = picked(Zoom.chosen)
    _, Zoom.span = overview(Zoom.span, name='overview', series=series, height=OVERVIEW)
    _, Zoom.step = draw_trace(Zoom.step, series=series, span=Zoom.span)
