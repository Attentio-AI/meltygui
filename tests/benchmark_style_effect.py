"""What `style(effect=...)` costs: one view that paints 512 levels, with and without an effect.

Run on a reserved agent desktop with isolated XDG config/state/cache directories:

    .venv/bin/python tests/benchmark_style_effect.py --frames 300

Each variant is a bare surface (a RetainedGui, as tests/test_style_effect.py draws) whose root
paints 512 opaque fills of 12 by 6 pixels. Variants are frame-interleaved. A frame is the
surface's input pass, its tree and its flush; the time is CPU submission (`glFinish` is outside
the timer), and `finished` is the same frame with the GPU's work waited for.

- `plain`, `effect`: every fill as written, or under one effect with a value, each in a block of
  its own (512 blocks: what a block costs). `redraw` runs the root's body in every frame; `hot`
  runs nothing.
- `plain once`, `effect once`: the same fills in one block around them all (what a level costs).
- `behind once`: as `effect once`, with an effect that reads what is behind each fill: the pass
  is copied for each of the 512 (its `finished` time is the one to read: the copies are the GPU's).
- `moving all`: the effect's value is a rule that answers anew in every frame: no body runs, the
  512 rows are asked and written again and the pass is replayed.
- `moving one`: as `effect`, with one more level whose value is such a rule: 512 levels each with
  an effect, one moving value.
"""
import argparse
from statistics import median
from time import perf_counter_ns

COLUMNS, ROWS = 32, 16
GREY, DARK = (0.2, 0.2, 0.2, 1.0), (0.1, 0.1, 0.1, 1.0)
DIM = 'return vec4(color.rgb * level, color.a);'


class Scene:
    def __init__(self, name, look, moving=None, redraw=False, once=False):
        import meltygui_imgui as imgui
        from meltygui.core.rendering.retained_gui_prototype import RetainedGui
        from meltygui.core.styling.relative_style import style
        self.name, self.redraw, self.runs = name, redraw, 0
        self.cache = cache = RetainedGui(calibration=False)
        cache.melty_colors()
        cache.request_frame = lambda: None

        def body():
            self.runs += 1
            draw_list = imgui.get_window_draw_list()
            if moving is not None:
                with style(effect=moving):
                    draw_list.add_rect_filled(4, 232, 500, 250, GREY)
            if once:
                with look:
                    for at in range(COLUMNS * ROWS):
                        x, y = 4 + 16 * (at % COLUMNS), 4 + 14 * (at // COLUMNS)
                        draw_list.add_rect_filled(x, y, x + 12, y + 6, GREY)
                return
            for at in range(COLUMNS * ROWS):
                x, y = 4 + 16 * (at % COLUMNS), 4 + 14 * (at // COLUMNS)
                if look is None:
                    draw_list.add_rect_filled(x, y, x + 12, y + 6, GREY)
                else:
                    with look:
                        draw_list.add_rect_filled(x, y, x + 12, y + 6, GREY)
        body.__name__ = body.__qualname__ = f'effect benchmark {name}'
        self.node = None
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
    from meltygui.core.styling import relative_style
    from meltygui.core.styling.relative_style import style
    _ensure_gl_context()
    Toggles.Rust.auto_cache = True
    live = [0.5]
    fixed = meltygui.effect(DIM, level=0.5)
    moves = fixed(level=lambda: live[0])
    # One block style for all the fills of a scene, as a body that names its look once would write it.
    scenes = [Scene('plain redraw', style(inside={}), redraw=True), Scene('effect redraw', style(effect=fixed), redraw=True),
              Scene('plain once', style(inside={}), redraw=True, once=True),
              Scene('effect once', style(effect=fixed), redraw=True, once=True),
              Scene('behind once', style(effect=meltygui.effect('return behind(p) * level;', level=0.5)), redraw=True, once=True),
              Scene('plain hot', style(inside={})), Scene('effect hot', style(effect=fixed)),
              Scene('moving all', style(effect=moves)), Scene('moving one', style(effect=fixed), moving=moves)]
    samples = {scene.name: ([], []) for scene in scenes}
    try:
        for frame in range(args.warm + args.frames):
            live[0] = 0.25 + 0.5 * (frame % 2)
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
            print(f'{name:14} cpu median={median(cpu):7.3f} ms  finished median={median(whole):7.3f} ms', flush=True)
        print(f'rows asked of a rule in a frame of "moving all": {COLUMNS * ROWS}; programs: {len(relative_style.effects.PROGRAMS)}')
    finally:
        for scene in scenes:
            scene.cache.close()


if __name__ == '__main__':
    main()
