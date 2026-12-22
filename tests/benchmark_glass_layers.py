"""What the layers cost (experiment, core/rendering/gui_layers.py). Run on a reserved desktop:

    .venv/bin/python tests/benchmark_glass_layers.py

A root of 1080 by 704 under a glass window of 430 by 326, with `fills` fills of its own over the
glass. Each frame the root is drawn again (as a pattern that moves is), so the window is replayed:
its commands, with no body run. The same with the layers off is the behaviour before. glFinish
ends each frame, so the time is the GPU's too.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import meltygui_imgui as imgui
from OpenGL import GL as gl

from conftest import _ensure_gl_context
from meltygui import effect, style
from meltygui.core.rendering import gui_layers
from meltygui.core.rendering.retained_gui_prototype import RetainedGui

GLASS = effect('return mix(behind(p, blur), color, 0.1);', blur=14.)
FRAMES = 300


def run(layers, fills, moving):
    gui_layers.LAYERS = layers
    cache, nodes = RetainedGui(calibration=False), {}
    cache.melty_colors()
    cache.request_frame = lambda: None

    def pane():
        nodes['pane'] = cache.current
        draw_list = imgui.get_window_draw_list()
        with style(effect=GLASS):
            draw_list.add_rect_filled(0, 0, 430, 326, (0.6, 0.76, 0.98, 1.0), 28.)
        for at in range(fills):
            draw_list.add_rect_filled(10 + at % 40 * 10, 10 + at // 40 * 10, 18 + at % 40 * 10, 18 + at // 40 * 10, (0.1, 0.1, 0.2, 0.8))
    pane = cache.gui(width=430, height=326, listen=())(pane)

    def root():
        nodes['root'] = cache.current
        draw_list = imgui.get_window_draw_list()
        for x in range(0, 1080, 40):
            draw_list.add_rect_filled(x, 0, x + 20, 704, (0.2, 0.4, 0.9, 1.0))
        pane(melty_window=True, content_offset=(0, 0), initial=dict(left=110, top=119))
    root = cache.gui(width=1080, height=704, listen=(), tint=(0.1, 0.1, 0.1, 1.0))(root)

    def frame():
        cache._take_later()
        cache.flush()
        with cache.frame():
            root()
        cache.flush()
    for _ in range(6):
        frame()
    gl.glFinish()
    started = time.perf_counter()
    for _ in range(FRAMES):
        if moving:
            cache.graph.request_composition(nodes['root'])
        frame()
        gl.glFinish()
    spent = (time.perf_counter() - started) / FRAMES * 1e3
    replays = cache.layers.replays if cache.layers else 0
    cache.close()
    return spent, replays


if __name__ == '__main__':
    _ensure_gl_context()
    print(gl.glGetString(gl.GL_RENDERER).decode())
    for fills in (0, 1200):
        for moving in (True, False):
            before, _ = run(False, fills, moving)
            after, replays = run(True, fills, moving)
            print(f'{fills:5} fills over the glass, root {"drawn again each frame" if moving else "at rest"}: '
                  f'before {before:.3f} ms, layers {after:.3f} ms a frame ({replays} window replays in {FRAMES} frames)')
