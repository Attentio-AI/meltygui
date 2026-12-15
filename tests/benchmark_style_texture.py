"""What `style(textures=, texture=)` costs (trial F13): one view that paints 512 levels.

Run on a reserved agent desktop with isolated XDG config/state/cache directories:

    .venv/bin/python tests/benchmark_style_texture.py --frames 300

As tests/benchmark_style_effect.py: each variant is a bare surface whose root paints 512 opaque
fills of 12 by 6 pixels in one block, variants are frame-interleaved, `cpu` is submission and
`finished` the same frame with the GPU's work waited for.

- `plain`, `effect`: the fills as written, and under one stock effect with one value.
- `one`, `five`: under a vector with one coordinate of five active, and with all five.
- `nested`: the same count as 64 stacks of 8 fills, each on the one before: 8 states, not one.
- `moving`: `one`, with a rule whose amount is another one in every frame (a dragged dial): a
  new chain and its answers each frame, the same program.
- `hot`: `five` with no body run, which is what an idle frame costs.
- `large plain`, `large one`, `large five`: one fill of 512 by 248 pixels, for what the shader
  costs a pixel (read `finished`).
"""
import argparse
from statistics import median
from time import perf_counter_ns

COLUMNS, ROWS = 32, 16
GREY, DARK = (0.2, 0.2, 0.2, 1.0), (0.1, 0.1, 0.1, 1.0)
DIM = 'return vec4(color.rgb * level, color.a);'


class Scene:
    def __init__(self, name, look, redraw=True, nested=False, large=False):
        import meltygui_imgui as imgui
        from meltygui.core.rendering.retained_gui_prototype import RetainedGui
        self.name, self.redraw, self.runs = name, redraw, 0
        self.cache = cache = RetainedGui(calibration=False)
        cache.melty_colors()
        cache.request_frame = lambda: None

        def body():
            self.runs += 1
            draw_list = imgui.get_window_draw_list()
            with look():
                if large:
                    draw_list.add_rect_filled(4, 4, 516, 252, GREY)
                for at in range(0 if large else COLUMNS * ROWS):
                    x, y = 4 + 16 * (at % COLUMNS), 4 + 14 * (at // COLUMNS)
                    if nested:
                        stack, inset = at // 8, (at % 8) * 0.5
                        x, y = 4 + 16 * (stack % COLUMNS), 4 + 112 * (stack // COLUMNS)
                        draw_list.add_rect_filled(x + inset, y + inset, x + 12 - inset, y + 108 - inset, GREY)
                    else:
                        draw_list.add_rect_filled(x, y, x + 12, y + 6, GREY)
        body.__name__ = body.__qualname__ = f'texture benchmark {name}'
        self.root = cache.gui(width=520, height=256, listen=(), tint=DARK)(body)

    def frame(self):
        cache = self.cache
        if self.redraw and cache.root_ids:
            cache.invalidate_id(next(iter(cache.root_ids)))
        cache._take_later()
        cache.flush()
        with cache.frame():
            self.root()
        cache.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--frames', type=int, default=300)
    parser.add_argument('--warm', type=int, default=20)
    args = parser.parse_args()
    from conftest import _ensure_gl_context
    from OpenGL import GL as gl
    import meltygui
    from meltygui.core.runtime.toggles import Toggles
    from meltygui.core.styling import relative_style, texture
    from meltygui.core.styling.relative_style import style
    from meltygui.core.styling.texture import DISK, GLASS, MEMORY, METAL, SOURCE_CODE
    _ensure_gl_context()
    Toggles.Rust.auto_cache = True
    palette = (METAL, GLASS, SOURCE_CODE, DISK, MEMORY)
    live = [0.0]
    fixed = style(effect=meltygui.effect(DIM, level=0.5))
    one, five = style(textures=palette, texture=(0, 0, 0.4, 0, 0)), style(textures=palette, texture=(0.2, 0.2, 0.2, 0.2, 0.2))
    step = style(textures=palette, texture=lambda parent, delta: parent + delta + (0, 0, 0.1, 0, 0))

    def moving():
        amount = live[0]
        return style(textures=palette, texture=lambda parent, delta: parent + delta + (0, 0, amount, 0, 0))
    scenes = [Scene('plain', lambda: style(inside={})), Scene('effect', lambda: fixed), Scene('one', lambda: one),
              Scene('five', lambda: five), Scene('nested', lambda: step, nested=True), Scene('moving', moving),
              Scene('plain hot', lambda: style(inside={}), redraw=False), Scene('hot', lambda: five, redraw=False),
              Scene('large plain', lambda: style(inside={}), large=True), Scene('large one', lambda: one, large=True),
              Scene('large five', lambda: five, large=True)]
    samples = {scene.name: ([], []) for scene in scenes}
    try:
        for frame in range(args.warm + args.frames):
            live[0] = (frame % 200) / 200
            for scene in scenes:
                gl.glFinish()
                before = scene.runs
                start = perf_counter_ns()
                scene.frame()
                submitted = perf_counter_ns()
                gl.glFinish()
                finished = perf_counter_ns()
                if frame >= args.warm:
                    assert scene.runs - before == (1 if scene.redraw else 0), (scene.name, scene.runs - before)
                    samples[scene.name][0].append((submitted - start) / 1e6)
                    samples[scene.name][1].append((finished - start) / 1e6)
        for name, (cpu, whole) in samples.items():
            ordered = sorted(cpu)
            print(f'{name:11} cpu median={median(cpu):7.3f} ms  p95={ordered[int(len(ordered) * 0.95)]:7.3f} ms  '
                  f'finished median={median(whole):7.3f} ms', flush=True)
        print(f'programs: {len(relative_style.effects.PROGRAMS)}; chains alive: {len(texture.CHAINS)}; '
              f'states alive: {len(texture.STATES)}; state numbers used: {texture.SERIAL[0]}')
    finally:
        for scene in scenes:
            scene.cache.close()


if __name__ == '__main__':
    main()
