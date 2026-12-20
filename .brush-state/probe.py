"""Probe: noisy 20000-step loss in a short and a tall box, and 4000 steps in a tall box."""
import numpy as np
from meltygui import os_window
from meltygui.rust import draw_lines

rng = np.random.default_rng(3)
t = np.arange(20000)
loss = 2.5 * np.exp(-t / 3000.0) + 0.4 + rng.normal(0, 0.02, 20000)
LONG = {'a': tuple(loss.tolist())}
SHORT = {'a': tuple(loss[:1100].tolist())}

@os_window(name='probe', width=1200, height=640)
def probe():
    draw_lines(LONG, name='short_box', left=0, top=0, width=1200, height=100)
    draw_lines(LONG, name='tall_box', left=0, top=110, width=590, height=500)
    draw_lines(SHORT, name='tall_direct', left=600, top=110, width=590, height=500)
