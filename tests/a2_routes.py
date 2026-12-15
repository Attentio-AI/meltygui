"""A2 direct, hosted and wrapped caller checks, each mode run in its own process."""
import sys
from pathlib import Path

from a2_sweep import Host, Watch, load, setup, stops

from meltygui import gui, gui_module, imgui, style
from meltygui.core.styling.content_fit import Fit
from meltygui.rust import draw_any


def check(number, mode, out):
    module = load(int(number))
    setup('DejaVu Sans', [module])
    watch = Watch(imgui)
    module.imgui = watch
    if mode == 'direct':
        guest = gui(module.draw)
    else:
        out.mkdir(exist_ok=True, parents=True)
        file = out / Path(module.__file__).name
        loop = '\nimport glfw\nwhile True:\n    glfw.wait_events()\n    imgui.new_frame()\n    draw()\n'
        file.write_text(Path(module.__file__).read_text() + loop)
        guest = gui_module(file, background=False, live=False)
        if mode == 'counted':
            from meltygui.core.rendering.gui_module import Imgui
            begin = Imgui.begin_child
            class Opened:
                def __init__(self, shim, *args, **kw):
                    self.shim = shim
                    self.open = begin(shim, *args, **kw)
                def __enter__(self):
                    return self.open
                def __exit__(self, *exc):
                    self.shim.end_child()
            Imgui.begin_child = lambda shim, *a, **kw: Opened(shim, *a, **kw)

    def root(k):
        with style(font_size=stops(k), font=['DejaVu Sans'] * 4):
            guest(name='guest', width=module.SIZE[0], height=module.SIZE[1])

    host = Host(root, k=1.0)
    try:
        node, = [n for n, (_, _, fn) in host.cache.records.items() if fn is guest.__gui_definition__[0]]
        capture = host.cache.captures[node]
        if mode != 'direct':
            app = next(iter(host.cache.bindings.values())).state.app
            if app.error:
                print(mode, str(app.error)[-400:])
                return
            watch.api = app.namespace['imgui']
            app.namespace['imgui'] = watch
            if mode == 'counted':
                app.namespace['draw'] = Fit(app.namespace['draw'])
        for k in [1.001, 1.08, 0.88, 1.08, 1.0]:
            watch.log.clear()
            host.frame(k=k)
            print(mode, number, k, type(capture.font_size).__name__,
                  getattr(capture.fit, 'enabled', None),
                  [x for x in watch.log if x[1] in ('##mail0','note','Front door unlocke')])
        if mode == 'direct':
            module.STATE['items' if number == '121' else 'rooms'].clear()
            host.frame(k=0.94)
            print('empty', module.TITLE, len(watch.log))
    finally:
        host.close()


def dictionary():
    setup('DejaVu Sans', [])
    data = {'Studio': {'Lighting': {'Power': True, 'Level': 70}}, 'Hall': {'Level': 40}}
    def root(k, empty=False):
        with style(font_size=stops(k), font=['DejaVu Sans'] * 4):
            draw_any({} if empty else data, expand=4, name='dict', width=390, height=None)
    host = Host(root, k=1)
    try:
        for k in [1, 0.88, 1.08, 1.18, 0.88, 1.0]:
            host.frame(k=k)
            print('dict', k, len(host.cache.records), [host.cache.graph.rect(n) for n in host.cache.root_ids])
        host.frame(k=1, empty=True)
        print('empty', len(host.cache.records))
    finally:
        host.close()


if __name__ == '__main__':
    if sys.argv[1] == 'dict':
        dictionary()
    else:
        check(sys.argv[2], sys.argv[1], Path(sys.argv[3]))
