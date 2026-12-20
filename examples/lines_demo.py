"""Training curves with `draw_lines` (meltygui/view/common/lines_view.py).

    .venv/bin/python examples/lines_demo.py

Top: the whole history of three synthetic runs, each scaled to its own range. Bottom: steps
`SPAN` of the same series, so the loss spike near step 3000 is the detail of the interval.
"""
import math

from meltygui import gui, os_window
from meltygui.view.common.lines_view import draw_lines

# Levers: history length, the detail interval, margins in logical pixels.
STEPS = 6000
SPAN = (2900, 3100)
PAD = 12.0

loss = tuple(2.5 * math.exp(-i / 1200.0) + 0.1 + (1.2 if i == 3000 else 0.0) for i in range(STEPS))
rate = tuple(3e-4 * min(1.0, i / 800.0) * (0.5 + 0.5 * math.cos(math.pi * i / STEPS)) for i in range(STEPS))
grad = tuple(1.0 + 0.3 * math.sin(i / 37.0) + (4.0 if i == 3000 else 0.0) for i in range(STEPS))
RUNS = {'loss': loss, 'lr': rate, 'grad norm': grad}


@os_window(name='Lines', app_id='meltygui-lines', width=720, height=420, min_width=240, min_height=160, use_cache=False)
def app(width=None, height=None):
    half = (height - 3.0 * PAD) * 0.5
    draw_lines(RUNS, name='history', left=PAD, top=PAD, width=width - 2.0 * PAD, height=half)
    draw_lines(RUNS, SPAN, name='detail', left=PAD, top=2.0 * PAD + half, width=width - 2.0 * PAD, height=half)
