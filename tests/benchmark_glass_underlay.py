"""Experiment (glass-replay): what each underlay (glass_underlay.py: `MODE`) costs a frame, against the
original isolated window.

    .venv/bin/python tests/benchmark_glass_underlay.py      # needs a display

A 1080 x 704 root of 400 fills and two 430 x 330 windows whose fill reads `behind(p, 14.0)`.
Each case is FRAMES frames ended by glFinish: `still` changes nothing, `move` moves the upper
window every frame, `redraw` runs the root's body every frame.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
FRAMES = 300


def run(mode):
    from OpenGL import GL
    import meltygui_imgui as imgui
    from conftest import _ensure_gl_context
    import test_style_effect as base
    from meltygui import effect, style
    from meltygui.core.rendering import glass_underlay
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    _ensure_gl_context()
    glass_underlay.MODE, Toggles.Rust.auto_cache = mode, True
    stage = base.Stage(RetainedGui(calibration=False))
    stage.cache.melty_colors()
    imgui.forget_styles()
    if mode == 'native' and not hasattr(stage.cache._ensure_gpu(), 'underlay'):
        stage.cache.close()
        return {'not built': 0}
    glass = style(effect=effect('return mix(behind(p + 8.0 * normal(p), 14.0), color, 0.09);'))

    def window(draw_list):
        with glass:
            draw_list.add_rect_filled(0, 0, 430, 330, (0.6, 0.76, 0.98, 1.0), 28.0)
        draw_list.add_rect_filled(14, 230, 416, 316, (0.03, 0.05, 0.12, 0.8), 16.0)
    views = [stage.view(name, window, 430, 330) for name in ('low', 'top')]

    def paint(draw_list):
        for i in range(400):
            x, y = (i % 25) * 43, (i // 25) * 44
            draw_list.add_rect_filled(x, y, x + 40, y + 40, (0.2 + 0.03 * (i % 25), 0.3, 0.9 - 0.02 * (i // 25), 1.0))
        for at, view in enumerate(views):
            view(key=at, melty_window=True, content_offset=(0, 0), initial=dict(left=110 + 300 * at, top=120 + 60 * at))
    stage.show(paint, 1080, 704)
    cache, top, root = stage.cache, stage.nodes['top'], stage.nodes['root']
    result = {}
    for case in ('still', 'move', 'redraw'):
        GL.glFinish()
        start = time.perf_counter()
        for frame in range(FRAMES):
            if case == 'move':
                cache.states[top].left = 300 + frame % 200
            elif case == 'redraw':
                cache.invalidate_id(root)
            stage.frame()
            GL.glFinish()
        result[case] = (time.perf_counter() - start) / FRAMES * 1e3
    result['window passes'] = cache.underlay.renders
    cache.close()
    return result


if __name__ == '__main__':
    for mode in (None, 'quads', 'native'):
        print(mode or 'original', {name: round(value, 3) for name, value in run(mode).items()}, 'ms a frame')
