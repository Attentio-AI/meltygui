"""A training-run explorer: brush an interval of the whole history, read its detail below.

    .venv/bin/python examples/brush_demo.py

Pick runs in the tabs (shift-click for several). In the strip: drag to sweep out an interval, drag
the band to move it, its edges to resize, click to centre it, double click for the whole and back.
"""
import math
import random

from meltygui import os_window, rows, save
from meltygui.rust import draw_axis, draw_brush, draw_lines, draw_tabs
from meltygui.view.common.value_view import row

# Levers: history length, the brush strip's height, margins in logical pixels.
STEPS = 20000
TABS = 36.0
STRIP = 96.0
PAD = 8.0


def run(seed, spike, drop):
    """A loss curve with a warmup, a learning-rate drop at `drop` and one bad batch at `spike`."""
    noise = random.Random(seed)
    loss = []
    for i in range(STEPS):
        value = 2.4 * math.exp(-i / (2500 + 300 * seed)) + 0.35 + 0.03 * noise.random()
        value -= 0.12 if i >= drop else 0.0
        value += 1.5 * math.exp(-abs(i - spike) / 12.0)
        loss.append(value)
    return tuple(loss)


RUNS = {
    'base': run(0, 7300, 12000),
    'wide': run(1, 4100, 12000),
    'long warmup': run(2, 15800, 14000),
    'grad norm': tuple(1.0 + 0.2 * math.sin(i / 50.0) + (6.0 if i in (4100, 7300, 15800) else 0.0)
                       for i in range(STEPS)),
}


NAMES = tuple(RUNS)


@save
class Explorer:
    picked = ['base', 'grad norm']
    span = None


def subset(names, cache={}):
    """The chosen runs as one dict while the selection holds: views compare it by identity."""
    key = tuple(names)
    if key not in cache:
        cache.clear()
        cache[key] = {name: RUNS[name] for name in names if name in RUNS}
    return cache[key]


@os_window(name='Runs', app_id='meltygui-brush', width=960, height=520, min_width=320, min_height=240)
def app():
    with rows(('tabs', 'strip', 'detail'), fixed=(TABS, STRIP, None), padding=PAD) as frame:
        with frame.cell('tabs'):
            draw_tabs(Explorer.picked, options=NAMES)
        chosen = subset(Explorer.picked)
        with frame.cell('strip'):
            _, Explorer.span = draw_brush(Explorer.span, series=chosen)
        with frame.cell('detail'):
            with rows(('plot', 'ruler'), key='detail', fixed=(None, row()), padding=0) as detail:
                with detail.cell('plot'):
                    draw_lines(chosen, span=Explorer.span, name='detail')
                with detail.cell('ruler'):
                    draw_axis(Explorer.span, name='detail axis')
