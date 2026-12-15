"""F2 fit trial: one gauntlet screen hosted under the Type sweep, drawn offscreen (OSMesa) per fit mode and k.

    cd ~/Desktop/meltygui-w1-f2
    HOME=$OUT/home .venv/bin/python -B trials/f2/sweep.py 169 $OUT/169 --modes plain,stock,hold,center --k 0.88,1,1.08

`plain` is no style at all, `stock` the style with the fit pass off, `hold` and `center` the two F2 policies.
A binding without the fit pass (the shared one on PYTHONPATH) runs `plain` and `stock` only.
Levers: FACE, BASE, STOPS (the Type sweep of docs/GUI_STYLING_TRIALS.md), MODES (the binding's fit modes).
"""
import argparse
import hashlib
import json
import sys
import ctypes
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import glfw

glfw.init_hint(glfw.PLATFORM, glfw.PLATFORM_NULL)
assert glfw.init()
glfw.window_hint(glfw.CONTEXT_CREATION_API, glfw.OSMESA_CONTEXT_API)
from tests.gauntlet import readout

gauntlet = readout.gauntlet
imgui = gauntlet.imgui
conftest = sys.modules['conftest'] = gauntlet.load(ROOT / 'tests/conftest.py')
Host = gauntlet.load(ROOT / 'tests/editor_host.py').Host
from OpenGL import GL as gl
from PIL import Image

from meltygui import gui_module, hdr_color, style
from meltygui.core.melty import Melty
from meltygui.core.styling import fonts
from meltygui_imgui.integrations.opengl import ProgrammablePipelineRenderer as GLRenderer

FACE, BASE, STOPS = 'DejaVu Sans', 18, 4
MODES = {'stock': 0, 'hold': 1, 'center': 2, 'anchor': 3}
FIT = getattr(imgui.core, 'style_fit', None)        # the candidate binding's switch; None on the shared binding


def stops(k, only=None, by=2.0):
    """The Type sweep's signed offsets. `only`: one stop alone moved by `by` points, to find the owner of a text."""
    if only is not None:
        return [by if i == only else 0.0 for i in range(STOPS)]
    return [BASE * (k ** i - 1) for i in range(STOPS)]


class Screen:
    def __init__(self, number, out, face=FACE):
        self.name = next(n for n in gauntlet.names() if int(n.split('_')[0]) == number)
        self.width, self.height = gauntlet.target(self.name)['size']
        self.out = Path(out)
        self.out.mkdir(parents=True, exist_ok=True)
        path = self.out / f'{self.name}.py'
        path.write_text((gauntlet.SCREENS / f'{self.name}.py').read_text() + readout.LOOP)
        # Melty packs wide colours into the vertex colour: unpack them for a plain GL framebuffer.
        rng, octaves = hdr_color._curve_params()
        GLRenderer.VERTEX_SHADER_SRC = GLRenderer.VERTEX_SHADER_SRC.replace('Frag_Color = Color;', f'''
            vec4 v = floor(255.0 * Color + .5);
            vec3 rgb = Color.rgb;
            if (v.a < 128.0) {{
                vec3 p = step(vec3(.5), v.rgb) * {float(rng)} * exp2({float(octaves)} * ((v.rgb - 1.)/254. - 1.));
                vec3 s = max(mat3(1.6604909,-.1245504,-.0181507, -.5876409,1.1328998,-.1005789, -.0728499,-.0083494,1.1187296) * p, vec3(0.));
                rgb = mix(12.92*s,1.055*pow(s,vec3(1./2.4))-.055,step(vec3(.0031308),s));
            }}
            Frag_Color = vec4(clamp(rgb,0.,1.),mod(v.a,128.)/127.0);''')
        self.window, self.renderer = conftest._ensure_gl_context()
        glfw.set_window_size(self.window, self.width, self.height)
        glfw.make_context_current(self.window)
        io = imgui.get_io()
        io.ini_file_name = None
        io.display_size = self.width, self.height
        io.display_fb_scale = 1, 1
        manager = Melty.font_mgr = fonts.FontManager(io)
        family = fonts.family(face)
        for named in fonts._NAMED:
            named.take(fonts.lookup(named.name))
        manager.prewarm()
        for half in range(16, 56):
            manager.sized(family, half / 2, 400)
        manager._bake(manager._loaded | manager._pending)
        assert not manager._broken
        manager.booting = False
        self.asked = set()
        sized = manager.sized

        def tapped(family, size, weight):
            self.asked.add(round(size, 2))
            return sized(family, size, weight)
        manager.sized = tapped
        self.renderer.refresh_font_texture()
        self.guest = gui_module(path, background=False, live=False)
        self.params, self.face, self.rows = None, face, []
        self.children = readout.counted_children()
        self.children.__enter__()
        self.host = Host(self.app)
        self.node, = [n for n, (_, _, f) in self.host.cache.records.items() if f is self.guest.__gui_definition__[0]]
        self.module = next(iter(self.host.cache.bindings.values())).state.app

    def app(self):
        call = dict(name='guest', left=0, top=0, width=self.width, height=self.height)
        if self.params is None:
            return self.guest(**call)
        with style(**self.params):
            return self.guest(**call)

    def set(self, mode, k=1.0, only=None, by=2.0):
        """`plain`: no style. Else the sweep at `k` under the binding's fit mode."""
        if FIT:
            FIT(MODES.get(mode, 0))
        elif mode in ('hold', 'center', 'anchor'):
            raise SystemExit(f'this binding has no fit pass: {imgui.core.__file__}')
        self.params = None if mode == 'plain' else dict(font=[self.face] * STOPS, font_size=stops(k, only, by))

    def draw(self, force=False, **input):
        """One host frame. The guest runs when its caller's style or the input asks for it, as in an app:
        `force` marks it first (a diagnostic, it delays a font edit by a frame)."""
        self.asked.clear()
        if force:
            self.host.cache.graph.invalidate_node(self.node)
        self.host.frame(**input)
        if self.module.error:
            raise RuntimeError(self.module.error)
        rows = self.report()
        if rows:
            self.rows = rows
        return self.digest()

    @property
    def state(self):
        return self.module.namespace['STATE']

    def lists(self):
        return [dl for dl in self.host.cache.captures[self.node].draw_lists if dl.vtx_buffer_size]

    def digest(self):
        return hashlib.md5(b''.join(ctypes.string_at(dl.vtx_buffer_data, dl.vtx_buffer_size * imgui.VERTEX_SIZE)
                                    for dl in self.lists())).hexdigest()

    def picture(self):
        gl.glViewport(0, 0, self.width, self.height)
        gl.glClearColor(.072, .082, .11, 1)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT)
        lists = [NS(commands=[NS(clip_rect=tuple(c.clip_rect), texture_id=self.renderer._font_texture, elem_count=c.elem_count)
                              for c in dl.commands],
                    vtx_buffer_size=dl.vtx_buffer_size, vtx_buffer_data=dl.vtx_buffer_data,
                    idx_buffer_size=dl.idx_buffer_size, idx_buffer_data=dl.idx_buffer_data) for dl in self.lists()]
        self.renderer.render(NS(commands_lists=lists, scale_clip_rects=lambda *a: None))
        pixels = gl.glReadPixels(0, 0, self.width, self.height, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE)
        return Image.frombytes('RGBA', (self.width, self.height), pixels, 'raw', 'RGBA', 0, -1).convert('RGB')

    def report(self):
        """What the fit pass did in the last submission: one row per box that had text to place."""
        read = getattr(imgui.core, 'style_fit_report', None)
        return read() if read else []

    def close(self):
        self.host.close()
        self.children.__exit__(None, None, None)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('number', type=int)
    parser.add_argument('out')
    parser.add_argument('--modes', default='plain,stock,hold,center,anchor')
    parser.add_argument('--k', default='0.88,1,1.08')
    parser.add_argument('--face', default=FACE)
    parser.add_argument('--settle', type=int, default=4)
    args = parser.parse_args()
    screen = Screen(args.number, args.out, args.face)
    modes = [m for m in args.modes.split(',') if FIT or m in ('plain', 'stock')]
    found = {'binding': imgui.core.__file__, 'python': sys.executable, 'screen': screen.name, 'frames': {}}
    for mode in modes:
        for k in [1.0] if mode == 'plain' else map(float, args.k.split(',')):
            screen.set(mode, k)
            screen.rows = []
            digests = [screen.draw() for _ in range(args.settle)]
            key = f'{mode}-{k:.3f}'
            screen.picture().save(screen.out / f'{key}.png')
            settles = next(i for i, d in enumerate(digests) if d == digests[-1])
            found['frames'][key] = {'digest': digests[-1], 'settled': digests[-1] == digests[-2],
                                    'frames_to_settle': settles, 'fit': screen.rows}
            print(key, digests[-1][:8], 'settled' if digests[-1] == digests[-2] else 'MOVING', f'after {settles} more frame(s)', flush=True)
    (screen.out / 'sweep.json').write_text(json.dumps(found, indent=1))
    screen.close()


if __name__ == '__main__':
    main()
