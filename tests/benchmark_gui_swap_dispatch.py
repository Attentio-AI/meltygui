"""Parent-only redraw of one root over N children, plain and with every child swapped by a style.

    .venv/bin/python tests/benchmark_gui_swap_dispatch.py [children] [frames]

Headless (no GL): what is timed is the call path of each child, not drawing.
"""
import sys
from statistics import median
from time import perf_counter_ns
from types import SimpleNamespace

from meltygui import gui, style
from meltygui.core.melty import Melty
from meltygui.core.rendering.gui_window_prototype import _GuiWindow

COUNT = int(sys.argv[1]) if len(sys.argv) > 1 else 512
FRAMES = int(sys.argv[2]) if len(sys.argv) > 2 else 400
Melty.root_fill = (400., 250., 30.)


def scene(swapped):
    @gui(height=1)
    def child(value):
        pass

    @gui(height=1)
    def other(value):
        pass

    table = style(inside={child: style(view=other)})

    @gui
    def root():
        if swapped:
            with table:
                for at in range(COUNT):
                    child(at, key=at)
        else:
            for at in range(COUNT):
                child(at, key=at)

    window = _GuiWindow(graphics=False)
    window.cache.process_host_input = lambda **kwargs: None
    window.cache.present = lambda origin: None
    surface = SimpleNamespace(_gui_prototype=window, request_frame=lambda: None)

    def frame():
        window.cache.invalidate(root)
        start = perf_counter_ns()
        with window.cache.capture_frame():
            window.cache._take_later()
            window.draw(surface, root, {})
        return (perf_counter_ns() - start) / 1e6
    return frame, window


results = {}
frames = {name: scene(name == 'swapped') for name in ('plain', 'swapped')}
samples = {name: [] for name in frames}
for at in range(FRAMES + 30):
    for name, (frame, _) in frames.items():
        cost = frame()
        if at >= 30:
            samples[name].append(cost)
for name, costs in samples.items():
    costs.sort()
    print(f'{name:8} {COUNT} children  median {median(costs):.3f} ms  p95 {costs[int(len(costs) * .95)]:.3f} ms')
for _, window in frames.values():
    window.close()
