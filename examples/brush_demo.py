"""A training-run explorer: pick runs, brush an interval of the whole history, read it in detail.

    .venv/bin/python examples/brush_demo.py

Pick runs in the tabs (shift-click toggles one). In the shallow overview sweep across an event to
narrow the interval, drag the band or an edge to adjust it, double-click to get back to the whole.
The large plot below is the brushed interval. Runs, selection and interval are kept in Explorer.pkl
beside this file.
"""
from functools import lru_cache

from meltygui import os_window, rows, save
from meltygui.rust import draw_brush, draw_lines, draw_tabs
from training_runs import NAMES, RUNS


@save
class Explorer:
    picked = ['spike', 'restart']
    span = None


@lru_cache(maxsize=32)
def chosen(names):
    """The selected subset as one dict per selection: a stable object keeps the plots idle."""
    return {name: RUNS[name] for name in names if name in RUNS}


@os_window(name='Brush demo', width=1200, height=640)
def brush_demo():
    series = chosen(tuple(Explorer.picked))
    with rows(('runs', 'brush', 'detail'), fixed=(34, 80, None), padding=6) as layout:
        with layout.cell('runs'):
            draw_tabs(Explorer.picked, options=NAMES, width=None)
        with layout.cell('brush'):
            _, Explorer.span = draw_brush(Explorer.span, series=series)
        with layout.cell('detail'):
            draw_lines(series, span=Explorer.span)
