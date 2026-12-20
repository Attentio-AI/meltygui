"""The explorer with the span steered on an overview instead of typed.

    .venv/bin/python examples/trace_span_demo.py

The strip under the runs shows every step. Drag inside its window to pan, drag an edge to move one
end, press elsewhere to jump, turn the wheel to zoom, double-click for all steps. Scrub the plot
below as in trace_demo.py. `Zoomed` (Zoomed.pkl beside this file) keeps the selection, span and step.
"""
from meltygui import os_window, save
from meltygui.rust import draw_trace_span, draw_tabs, draw_trace
from trace_runs import RUNS, STEPS


@save
class Zoomed:
    chosen = ['lr=0.0003', 'lr=0.001', 'lr=0.003']
    span = (0, STEPS - 1)
    step = 4000


picked = {}                      # the chosen subset, rebuilt only when the selection changes


def subset(names):
    key = tuple(names)
    if picked.get('key') != key:
        picked.update(key=key, runs={name: RUNS[name] for name in names if name in RUNS})
    return picked['runs']


@os_window(name='Trace span', app_id='meltygui-trace-span-demo', width=1100, height=700)
def trace_span_demo():
    chosen = subset(Zoomed.chosen)
    _, Zoomed.chosen = draw_tabs(Zoomed.chosen, options=tuple(RUNS))
    _, Zoomed.span = draw_trace_span(Zoomed.span, series=chosen)
    _, Zoomed.step = draw_trace(Zoomed.step, series=chosen, span=Zoomed.span)
