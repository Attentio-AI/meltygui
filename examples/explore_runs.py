"""Compare synthetic training runs. Pick several runs, brush a region and scrub the curves.

Run .venv/bin/python examples/training_runs.py from the worktree root.
"""
from functools import lru_cache
from math import exp, sin
from random import Random

from meltygui import columns, gui, imgui, os_window, rows, save
from meltygui.rust import draw_brush, draw_button, draw_run_picker, draw_tabs, draw_trace

STEPS = 241
SWEEP = ('Cedar', 'Juniper', 'Spruce', 'Maple')
METRICS = ('Loss', 'Step change', 'Smoothed')
DEFAULT = ['Cedar 01', 'Juniper 02', 'Spruce 03']


def loss(seed):
    rng = Random(seed)
    floor = rng.uniform(.18, .48)
    decay = rng.uniform(38, 105)
    bump = rng.randrange(70, 196)
    amplitude = rng.uniform(.28, 1.3)
    width = rng.uniform(2, 11)
    for step in range(STEPS):
        noise = .028 * sin(step / 4 + seed) + rng.gauss(0, .018)
        excursion = amplitude * exp(-.5 * ((step - bump) / width) ** 2)
        yield floor + 1.5 * exp(-step / decay) + excursion + noise


RUNS = {f'{family} {trial:02}': tuple(loss(100 * group + trial))
        for trial in range(1, 26) for group, family in enumerate(SWEEP)}


def transform(values, metric):
    if metric == 'Step change':
        return (0.,) + tuple(b - a for a, b in zip(values, values[1:]))
    if metric == 'Smoothed':
        return tuple(sum(values[max(0, i-8):i+1]) / min(9, i+1) for i in range(len(values)))
    return values


@lru_cache(maxsize=12)
def series(names, metric):
    return {name: transform(RUNS[name], metric) for name in names if name in RUNS}


@save
class Study:
    names = DEFAULT.copy()
    metric = METRICS[0]
    span = (0, STEPS-1)
    step = 107
    widths = []
    heights = []


@gui
def tools(input_value: Study, active=0):
    study = input_value
    before = study.metric, study.step, study.span
    _, study.metric = draw_tabs(study.metric, options=METRICS, width=None)
    imgui.same_line(spacing=20)
    peak = False
    if active:
        peak, _ = draw_button('Peak gap' if active > 1 else 'Peak', width=None, name='peak')
        imgui.same_line()
    whole, _ = draw_button('Full run', width=None, name='whole')
    imgui.same_line(spacing=20)
    imgui.text(f'{active} of {len(RUNS)} runs')
    if whole:
        study.span = (0, STEPS-1)
    elif peak:
        curves = series(tuple(study.names), study.metric)

        def gap(i):
            points = [curve[i] for curve in curves.values()]
            return max(points) - min(points) if len(points) > 1 else points[0]

        step = max(range(STEPS), key=gap)
        study.step = step
        study.span = (max(0, step-20), min(STEPS-1, step+20))
    return before != (study.metric, study.step, study.span), study


@os_window(name='Training runs', width=1120, height=720, min_width=760, min_height=470)
def explorer():
    with rows(('tools', 'data'), fixed=(44, None), padding=8) as frame:
        with frame.cell('tools'):
            tools(Study, active=len(Study.names))
        with frame.cell('data'):
            with columns(('runs', 'curves'), sizes=Study.widths or (294, None),
                         mins=(175, 370), padding=6) as panes:
                with panes.cell('runs'):
                    _, Study.names = draw_run_picker(Study.names, options=RUNS)
                with panes.cell('curves'):
                    chosen = series(tuple(Study.names), Study.metric)
                    with rows(('focus', 'history'), key='plots', sizes=Study.heights or (None, 158),
                              mins=(164, 88), padding=4) as plots:
                        with plots.cell('history'):
                            _, Study.span = draw_brush(Study.span, series=chosen)
                        with plots.cell('focus'):
                            lo, hi = Study.span
                            step = min(hi, max(lo, Study.step))
                            _, Study.step = draw_trace(step, series=chosen, span=Study.span)
                        Study.heights[:] = plots.sizes()
                Study.widths[:] = panes.sizes()
