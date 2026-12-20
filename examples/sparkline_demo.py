"""Sparklines: `draw_sparkline` (meltygui/view/common/sparkline_view.py).

    .venv/bin/python examples/sparkline_demo.py

Rows: rising, falling, noisy, empty, and two curves that share one `span` so their heights compare.
"""
import math
import random

from meltygui import os_window
from meltygui.view.common.sparkline_view import draw_sparkline

PAD = 12.0
GAP = 34.0                              # distance between rows
WIDTH = 220.0
random.seed(1)
SERIES = (
    ('rising', tuple(i / 99 for i in range(100)), None),
    ('falling', tuple(math.exp(-i / 20) for i in range(100)), None),
    ('noisy', tuple(random.gauss(0, 1) for _ in range(5000)), None),
    ('empty', (), None),
    ('shared a', tuple(math.exp(-i / 20) for i in range(100)), (0.0, 2.0)),
    ('shared b', tuple(2 * math.exp(-i / 40) for i in range(100)), (0.0, 2.0)),
)


@os_window(name='Sparklines', app_id='meltygui-sparkline', width=PAD * 2 + WIDTH, height=PAD * 2 + GAP * len(SERIES),
           use_cache=False)
def app(width=None, height=None):
    for row, (name, values, span) in enumerate(SERIES):
        draw_sparkline(values, span=span, name=name, left=PAD, top=PAD + row * GAP, width=WIDTH, height=GAP - 8.0)
