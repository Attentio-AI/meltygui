"""A training-run explorer: pick runs, set the span, scrub the step.

    .venv/bin/python examples/trace_demo.py

Click a run to show it alone, Shift-click to add or drop one. Drag the lo and hi numbers to change
the span, then press or drag in the plot (or use the arrows) and read every value at that step.
`Explorer` (Explorer.pkl beside this file) keeps the selection, span and step.
"""
from meltygui import imgui, os_window, save
from meltygui.rust import draw_int, draw_tabs, draw_trace
from trace_runs import RUNS, STEPS

FIELD = 110.                     # width of the lo and hi fields


@save
class Explorer:
    chosen = ['lr=0.0003', 'lr=0.001', 'lr=0.003']
    lo = 0
    hi = STEPS - 1
    step = 4000


picked = {}                      # the chosen subset, rebuilt only when the selection changes


def subset(names):
    key = tuple(names)
    if picked.get('key') != key:
        picked.update(key=key, runs={name: RUNS[name] for name in names if name in RUNS})
    return picked['runs']


@os_window(name='Trace', app_id='meltygui-trace-demo', width=1100, height=640)
def trace_demo():
    _, Explorer.chosen = draw_tabs(Explorer.chosen, options=tuple(RUNS))
    _, Explorer.lo = draw_int(Explorer.lo, name='lo', width=FIELD, height=None)
    imgui.same_line()
    _, Explorer.hi = draw_int(Explorer.hi, name='hi', width=FIELD, height=None)
    _, Explorer.step = draw_trace(Explorer.step, series=subset(Explorer.chosen), span=(Explorer.lo, Explorer.hi))
