"""Read a matched A2 sweep on the retained graphics test host."""
import json
import sys
from pathlib import Path
from statistics import median
from time import perf_counter

from conftest import _ensure_gl_context
from editor_host import Host

from examples.a2.cases import FACES, equip, load, stops, submit
from meltygui import imgui
from meltygui.core.melty import Melty
from meltygui.core.styling import fonts, relative_style


def metrics(x, y):
    if not hasattr(imgui.core, '_fit_text'):
        return []
    return list(imgui.core._fit_text('', -1, 0, x, y)[1:])


class Paint:
    def __init__(self, draw, log):
        self.draw, self.log = draw, log

    def __getattr__(self, key):
        return getattr(self.draw, key)

    def add_rect_filled(self, x, y, r, b, *args, **kw):
        self.log.append(['fill', x, y, r, b])
        return self.draw.add_rect_filled(x, y, r, b, *args, **kw)

    def add_text(self, x, y, color, text, *args, **kw):
        self.log.append(['ink', text[:18], x, y, *metrics(x, y)])
        return self.draw.add_text(x, y, color, text, *args, **kw)


class Watch:
    def __init__(self, api):
        self.api = api
        self.log = []

    def __getattr__(self, key):
        return getattr(self.api, key)

    def begin_child(self, key, *args, **kw):
        opened = self.api.begin_child(key, *args, **kw)
        x, y = imgui.get_cursor_screen_pos()
        self.log.append(['child', key, *imgui.get_window_position(), *imgui.get_window_size(),
                         *metrics(x, y)])
        return opened

    def get_window_draw_list(self):
        return Paint(self.api.get_window_draw_list(), self.log)

    def item(self, key, label, *args, **kw):
        value = getattr(self.api, key)(label, *args, **kw)
        x, y = imgui.get_item_rect_min()
        self.log.append([key, label[:18], x, y, *imgui.get_item_rect_size(), *metrics(x, y)])
        return value

    def text_wrapped(self, *args, **kw):
        return self.item('text_wrapped', *args, **kw)

    def slider_int(self, *args, **kw):
        return self.item('slider_int', *args, **kw)

    def checkbox(self, *args, **kw):
        return self.item('checkbox', *args, **kw)

    def selectable(self, *args, **kw):
        return self.item('selectable', *args, **kw)


def setup(face, modules):
    _, impl = _ensure_gl_context()
    io = imgui.get_io()
    io.display_size = (1240, 900)
    io.ini_file_name = None
    manager = Melty.font_mgr = fonts.FontManager(io)
    number = int(relative_style.faced(face))
    if number >= len(fonts._FAMILIES):
        fonts._NAMED[number - len(fonts._FAMILIES)].take(fonts.lookup(face))
    for half in range(22, 53):
        manager.sized(number, half * 0.5, 400)
    for module in modules:
        equip(module)
    manager._loaded |= manager._pending
    manager._pending.clear()
    manager.prewarm()
    impl.refresh_font_texture()
    manager.booting = False
    for module in modules:
        equip(module)
    print(face, number, len(manager._handles), manager.bakes)
    return manager


def sweep(module, mode, face, full):
    watch = Watch(imgui)
    module.imgui = watch
    draw = module.draw
    if mode in ('fit', 'grow'):
        from meltygui.core.styling.content_fit import Fit
        draw = Fit(draw, grow_only=mode == 'grow')
    calls = 0
    def body():
        nonlocal calls
        calls += 1
        watch.log.clear()
        draw()

    def view(offsets=None):
        submit(body, module.SIZE, offsets, face, left=0, top=0, name='target')

    host = Host(view)
    rows = []

    def sample(label, offsets, **options):
        before = calls
        start = perf_counter()
        host.frame(offsets=offsets, **options)
        cost = (perf_counter() - start) * 1000
        assert calls - before <= 1
        rows.append({'at': label, 'stops': offsets, 'ran': calls-before, 'ms': cost, 'marks': list(watch.log)})

    try:
        sample('plain', None)
        sample('enter', stops(1))
        for i in range(4):
            for d in (-2, 2):
                sample(f'stop{i}{d:+d}', [d if j == i else 0 for j in range(4)])
        points = [1, 0.88, 1, 1.08, 0.94, 1, 1.18, 0.94, 1, 1]
        if full:
            slow = list(range(880, 1081, 2))
            points = [i/1000 for i in slow + slow[-2::-1] + [902,904,934,1000,1000,1040,1080,940,1000,1180,940,1000,1000]]
        for k in points:
            sample(k, stops(k))
        sample('removed', None)
        sample('idle', None)
        if not full:
            for row in rows:
                print(row['at'], row['ran'], [x for x in row['marks'] if x[1] in
                      ('room0','note','Front door unlocke','##mail0','Work','Urgent','@lukas can you tak')][:6])
        print(module.TITLE, mode, len(rows), 'median', round(median(r['ms'] for r in rows),3), 'idle', rows[-1]['ran'])
        return rows
    finally:
        host.close()


if __name__ == '__main__':
    out, face, mode, kind, *ids = sys.argv[1:]
    folder = Path(out)
    folder.mkdir(exist_ok=True, parents=True)
    cases = [load(int(n)) for n in ids]
    manager = setup(FACES[int(face)], cases)
    for n, case in zip(ids, cases):
        rows = sweep(case, mode, FACES[int(face)], kind == 'full')
        (folder / f'{n}.json').write_text(json.dumps(rows))
