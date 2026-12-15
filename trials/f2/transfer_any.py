"""F2 fit trial, transfer: a nested `draw_any` dictionary under the Type sweep, fit pass off against on.

    HOME=$OUT/home PYOPENGL_PLATFORM=osmesa .venv/bin/python -B trials/f2/transfer_any.py $OUT/transfer/any

Melty's own views measure their labels at the font of the fill they are drawn on (`_box_text`), so the pass
leaves them alone (`Style::fit_aware`): the two must draw the same vertices. Writes any.json.
"""
import ctypes
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import glfw

glfw.init_hint(glfw.PLATFORM, glfw.PLATFORM_NULL)
assert glfw.init()
glfw.window_hint(glfw.CONTEXT_CREATION_API, glfw.OSMESA_CONTEXT_API)
from tests.gauntlet import gauntlet

imgui = gauntlet.imgui
conftest = sys.modules['conftest'] = gauntlet.load(ROOT / 'tests/conftest.py')
Host = gauntlet.load(ROOT / 'tests/editor_host.py').Host

from meltygui import style
from meltygui.core.melty import Melty
from meltygui.core.styling import fonts
from meltygui.rust import draw_any

FACE, BASE, STOPS = 'DejaVu Sans', 18, 4
DATA = {'Camera': {'Exposure': 0.5, 'Lens': {'Aperture': 2.8, 'Focus': {'Distance': 3.0, 'Auto': True}}, 'Name': 'Main'},
        'Enabled': True, 'Count': 3, 'Note': 'a nested dictionary'}


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    window, renderer = conftest._ensure_gl_context()
    io = imgui.get_io()
    io.ini_file_name = None
    io.display_size = 480, 520
    manager = Melty.font_mgr = fonts.FontManager(io)
    family = fonts.family(FACE)
    for named in fonts._NAMED:
        named.take(fonts.lookup(named.name))
    manager.prewarm()
    for half in range(16, 56):
        manager.sized(family, half / 2, 400)
    manager._bake(manager._loaded | manager._pending)
    manager.booting = False
    params = {}

    def app():
        with style(**params):
            return draw_any(DATA, name='data', left=0, top=0, width=440, height=480)
    host = Host(app)

    def digest():
        found = hashlib.md5()
        for node in sorted(host.cache.captures, key=str):
            for dl in host.cache.captures[node].draw_lists:
                if dl.vtx_buffer_size:
                    found.update(ctypes.string_at(dl.vtx_buffer_data, dl.vtx_buffer_size * imgui.VERTEX_SIZE))
        return found.hexdigest()
    result = {'binding': imgui.core.__file__, 'views': len(host.cache.captures), 'k': {}}
    imgui.core.style_fit_report()
    for k in (0.88, 1.0, 1.08, 1.16, 1.24):
        seen = {}
        for mode in ('off', 'anchor'):
            imgui.core.style_fit(mode)
            params.clear()
            params.update(font=[FACE] * STOPS, font_size=[BASE * (k ** i - 1) + (0.001 if mode == 'anchor' else 0.0) for i in range(STOPS)])
            for _ in range(4):
                host.frame()
            seen[mode] = digest()
            seen[mode + ' rows'] = len(imgui.core.style_fit_report())
        result['k'][f'{k:.3f}'] = {'same vertices': seen['off'] == seen['anchor'], 'fit rows off': seen['off rows'], 'fit rows anchor': seen['anchor rows'],
                                   'digest': seen['off'][:8]}
        print(k, result['k'][f'{k:.3f}'], flush=True)
    (out / 'any.json').write_text(json.dumps(result, indent=1))
    host.close()


if __name__ == '__main__':
    main()
