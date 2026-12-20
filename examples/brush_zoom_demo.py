"""The training-run explorer of brush_demo.py with a detail you can zoom: wheel around the pointer,
drag to pan, and the band in the strip follows.

    .venv/bin/python examples/brush_zoom_demo.py

Pick runs in the tabs (shift-click for several). The strip is brush_demo.py's. In the detail: the
wheel narrows or widens around the pointer, a drag pans, a double click shows the whole.
"""
import math
import random

from meltygui import os_window, rows, save
from meltygui.rust import draw_brush, draw_tabs, draw_zoom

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
class ZoomExplorer:
    picked = ['base', 'grad norm']
    span = None


def subset(names, cache={}):
    """The chosen runs as one dict while the selection holds: views compare it by identity."""
    key = tuple(names)
    if key not in cache:
        cache.clear()
        cache[key] = {name: RUNS[name] for name in names if name in RUNS}
    return cache[key]


@os_window(name='Runs', app_id='meltygui-brush-zoom', width=960, height=520, min_width=320, min_height=240)
def app():
    with rows(('tabs', 'strip', 'detail'), fixed=(TABS, STRIP, None), padding=PAD) as frame:
        with frame.cell('tabs'):
            draw_tabs(ZoomExplorer.picked, options=NAMES)
        chosen = subset(ZoomExplorer.picked)
        with frame.cell('strip'):
            _, ZoomExplorer.span = draw_brush(ZoomExplorer.span, series=chosen)
        with frame.cell('detail'):
            _, ZoomExplorer.span = draw_zoom(ZoomExplorer.span, series=chosen)
