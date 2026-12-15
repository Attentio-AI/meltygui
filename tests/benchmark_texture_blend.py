"""What the F14 blend costs (meltygui/core/styling/texture_blend.py): one and five active textures.

Run on a reserved agent desktop with isolated XDG config/state/cache directories:

    .venv/bin/python tests/benchmark_texture_blend.py --frames 300
    .venv/bin/python tests/benchmark_texture_blend.py --frames 300 --card 1000 1000      # 8,000,000 pixels

Each variant is a bare surface (a RetainedGui, as tests/benchmark_style_effect.py draws) whose root
paints 8 cards of 240 by 300 (`--card`): 576,000 pixels under the look. Variants are frame
interleaved. `cpu` is the surface's input pass, its tree and its flush; `finished` is the same
frame with the GPU's work waited for (`glFinish`): the fragment cost is in the difference.

- `plain`: the cards as written. `alone`: one texture as an effect of its own (the stock look).
- `one`, `five`: the blend with one weight of 1, and with five of 0.2. `one, no skip`: one weight
  of 1 with the stages of weight 0 sampled all the same (texture_blend.py: `SKIP` off).
- `redraw` runs the root's body in every frame; `moving` runs no body: the weights are a rule that
  answers anew in every frame, so the rows are asked and the pass is replayed.
"""
import argparse
from statistics import median
from time import perf_counter_ns

CARDS = 8
GREY, DARK = (0.2, 0.2, 0.2, 1.0), (0.1, 0.1, 0.1, 1.0)


class Scene:
    def __init__(self, name, look, redraw, wide, tall):
        import meltygui_imgui as imgui
        from meltygui.core.rendering.retained_gui_prototype import RetainedGui
        self.name, self.redraw, self.runs = name, redraw, 0
        self.cache = cache = RetainedGui(calibration=False)
        cache.melty_colors()
        cache.request_frame = lambda: None

        def body():
            self.runs += 1
            draw_list = imgui.get_window_draw_list()
            for at in range(CARDS):
                x, y = 12 + (at % 4) * (wide + 12), 12 + (at // 4) * (tall + 12)
                if look is None:
                    draw_list.add_rect_filled(x, y, x + wide, y + tall, GREY, 10.0)
                else:
                    with look:
                        draw_list.add_rect_filled(x, y, x + wide, y + tall, GREY, 10.0)
        body.__name__ = body.__qualname__ = f'blend benchmark {name}'
        self.root = cache.gui(width=12 + 4 * (wide + 12), height=12 + 2 * (tall + 12), listen=(), tint=DARK)(body)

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
    parser.add_argument('--card', type=int, nargs=2, default=(240, 300), metavar=('WIDE', 'TALL'))
    args = parser.parse_args()
    from conftest import _ensure_gl_context
    from OpenGL import GL as gl
    from meltygui.core.runtime.toggles import Toggles
    from meltygui.core.styling import effect as effects
    from meltygui.core.styling.relative_style import style
    from meltygui.core.styling.texture_blend import BASE, BASIS, METAL, VALUES, blend
    _ensure_gl_context()
    Toggles.Rust.auto_cache = True
    one, five = (1.0, 0.0, 0.0, 0.0, 0.0), (0.2,) * 5
    all_sampled = tuple(effects.effect(each.body.replace('if (w == 0.0) return color;', ''), **VALUES) for each in BASIS)
    live = [one]
    moving_one = style(effect=blend(lambda: (live[0][0], live[0][1], 0.0, 0.0, 0.0)))
    moving_five = style(effect=blend(lambda: tuple(0.1 + 0.2 * w for w in live[0])))
    scenes = [Scene('plain redraw', None, True, *args.card),
              Scene('alone redraw', style(effect=[BASE(rest=0.0), METAL(w=1.0)]), True, *args.card),
              Scene('one redraw', style(effect=blend(one)), True, *args.card),
              Scene('one, no skip redraw', style(effect=blend(one, all_sampled)), True, *args.card),
              Scene('five redraw', style(effect=blend(five)), True, *args.card),
              Scene('five hot', style(effect=blend(five)), False, *args.card),
              Scene('one moving', moving_one, False, *args.card),
              Scene('five moving', moving_five, False, *args.card)]
    samples = {scene.name: ([], []) for scene in scenes}
    try:
        for frame in range(args.warm + args.frames):
            live[0] = (0.75, 0.25, 0.0, 0.0, 0.0) if frame % 2 else (0.25, 0.75, 0.0, 0.0, 0.0)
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
            p95 = sorted(whole)[int(len(whole) * 0.95)]
            print(f'{name:20} cpu median={median(cpu):7.3f} ms  finished median={median(whole):7.3f} ms  p95={p95:7.3f} ms', flush=True)
        print(f'pixels under the look: {CARDS * args.card[0] * args.card[1]}; programs: {len(effects.PROGRAMS)} '
              f'(alone, the blend, the blend without skip)')
    finally:
        for scene in scenes:
            scene.cache.close()


if __name__ == '__main__':
    main()
