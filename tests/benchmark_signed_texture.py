"""A7 evidence. Run from A7/run with an isolated working directory."""
import csv
from pathlib import Path
from time import perf_counter_ns

import numpy as np
from OpenGL import GL as gl

from conftest import _ensure_gl_context
from benchmark_style_effect import Scene
from test_style_effect import Stage, RetainedGui
from meltygui import style
from meltygui.core.styling import relative_style
from meltygui.core.styling.texture import TEST_BASIS, Palette, generator

basis = TEST_BASIS[:5]
zero = (0.,) * 5
code = (0., 0., .4, 0., 0.)
palette = [code]


def scope(mode):
    if mode == 'split':
        sample = generator(basis)
        return style(effect=sample(w0=lambda parent: parent + palette[0][:4], w1=lambda parent: parent + palette[0][4]))
    return style(textures=Palette(basis, soft=mode == 'soft'), texture=lambda parent, delta: parent + delta + palette[0])


def probe(mode):
    stage = Stage(RetainedGui(calibration=False))
    stage.cache.melty_colors()
    rule = scope(mode)

    def paint(draw):
        with rule:
            for i, tone in enumerate((.2, .5, .9)):
                draw.add_rect_filled(4 + 160*i, 4, 160 + 160*i, 100, (tone, tone, tone, 1.))

    stage.root = stage.view('root', paint, 484, 104)
    palette[0] = code
    names = ['first', 'rest', 'fresh', 'overshoot', 'return', 'negative', 'reverse', 'settled',
             'zero', '80-20', '160-40', 'negative-metal', 'all']
    route = [code]*3 + [(0.,0.,2.,0.,0.), code, (0.,0.,-.8,0.,0.), code, code,
                        zero, (.8,.2,0.,0.,0.), (1.6,.4,0.,0.,0.), (-1.,0.,0.,0.,0.), (.2,)*5]
    held = {}
    with Path(mode+'.csv').open('w') as f:
        w = csv.writer(f)
        w.writerow(('frame','requested','in_row','bodies','programs','base_srgb','min','max','outside_0_1_pct','mean_abs_delta','alpha'))
        for name, value in zip(names, route):
            palette[0] = value
            calls = stage.frame()
            buf = stage.cache.captures[stage.nodes['root']].rows()
            actual = tuple(round(float(x), 5) for x in np.frombuffer(buf, np.float32)[13:18])
            held[name] = stage.image()
            for i, tone in enumerate((.2,.5,.9)):
                image = held[name][6:98, 6+160*i:158+160*i]
                rgb = image[:,:,:3]
                base = ((tone+.055)/1.055)**2.4
                w.writerow((name, value, actual, len(calls), len(stage.cache.levels.programs), tone,
                            rgb.min(), rgb.max(), ((rgb < 0) | (rgb > 1)).any(axis=2).mean()*100,
                            abs(rgb-base).mean(), image[:,:,3].min()))
        assert not calls and not stage.frame() and not stage.asked
    for name in ('first','rest','return','reverse','settled'):
        print(mode, name, 'max linear difference from fresh', np.max(abs(held[name] - held['fresh'])))
    for name, picture in held.items():
        np.save(f'{mode}-{name}.npy', picture)
    stage.cache.close()


def speed():
    scenes = [Scene(name, scope(name), once=True) for name in ('split','signed','soft')]
    try:
        for active in (1,5):
            samples = {s.name:[] for s in scenes}
            for frame in range(64):
                palette[0] = (.2 + .01 * (frame % 2),)*active + (0.,)*(5-active)
                for scene in scenes:
                    gl.glFinish()
                    calls = scene.runs
                    t = perf_counter_ns()
                    scene.frame()
                    cpu = perf_counter_ns()
                    gl.glFinish()
                    if frame >= 8:
                        samples[scene.name].append([(cpu-t)/1e6,(perf_counter_ns()-t)/1e6])
                        assert calls == scene.runs
            for name, times in samples.items():
                print(name, 'active', active, '512 moving fills, median app / finished ms', np.median(times, axis=0))
    finally:
        for scene in scenes:
            scene.cache.close()


if __name__ == '__main__':
    _ensure_gl_context()
    print(gl.glGetString(gl.GL_RENDERER), gl.glGetString(gl.GL_VERSION))
    relative_style.STYLES['fixture'] = dict(relative_style.NOTHING)
    for method in ('split','signed','soft'):
        probe(method)
    speed()
