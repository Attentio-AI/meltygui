"""Drive the actual demo root inside Melty's test GL host. No wall-clock scrolling."""
import json
import runpy
import sys
from pathlib import Path
from statistics import median
from time import perf_counter
from types import SimpleNamespace

import meltygui
from meltygui import Source, imgui
from meltygui.core.melty import Melty
from meltygui.core.runtime import app
from meltygui.core.rendering.gui_window_prototype import _GuiWindow
from meltygui.core.styling.style_core import ImGuiStyleManager
from meltygui.core.runtime.toggles import Toggles
from benchmark_gui_overhead import Graphics
from meltygui.editor import syntax
from meltygui.state.editor_state import EditorState
import other_inputs
import scroll_sample


def main():
    _, path, mode, output = sys.argv
    sys.argv = [path]
    path = str(Path(path).resolve())
    if mode in ('boundary', 'repeated', 'sparse', 'deep', 'empty', 'equal'):
        scroll_sample.revisions = getattr(other_inputs, mode)
    original = scroll_sample.revisions()
    for content in original:
        compile(content, 'comparison.py', 'exec')
    start = perf_counter()
    with app.embedded_imports():
        local = runpy.run_path(path, run_name='__main__')
    setup = (perf_counter() - start) * 1000
    roots = [(key, item) for key, item in local.items() if getattr(item, '__gui_definition__', None)
             and getattr(item, '__module__', None) == '__main__']
    key, root = roots[-1]
    print('launch', key, mode, meltygui.__file__, flush=True)
    syntax.tools()
    app._state['app_id'] = 'melty-scroll-test'
    Melty.style_manager = ImGuiStyleManager()
    Melty.root_fill = (800., 480., 0.)
    Toggles.developer_mode = True
    graphics = Graphics()
    win = _GuiWindow()
    cache, io = win.cache, imgui.get_io()
    wake = []
    surface = SimpleNamespace(impl=SimpleNamespace(drag_mouse_pos=None), request_frame=lambda: wake.append(1))
    data = dict(root=key, mode=mode, file=path, package=meltygui.__file__, gpu=graphics.renderer_name,
                setup_ms=setup, doubles=[], trace=[])
    panes = []

    def frame(side=0, wheel=0):
        x, y = 195. + 400 * side, 224.
        if len(panes) == 2:
            node = panes[side][0]
            left, top, width, height = cache.window_rect(node)
            x, y = left + width * .48, top + height * .54
        io.mouse_pos = (x, y)
        io.mouse_wheel = wheel
        graphics.gl.glFinish()
        imgui.new_frame()
        imgui.set_next_window_position(0, 0)
        imgui.set_next_window_size(800, 480)
        imgui.begin('paired', flags=imgui.WINDOW_NO_TITLE_BAR | imgui.WINDOW_NO_RESIZE |
                    imgui.WINDOW_NO_MOVE | imgui.WINDOW_NO_SCROLLBAR | imgui.WINDOW_NO_SAVED_SETTINGS)
        imgui.set_cursor_screen_pos((0., 0.))
        imgui.get_window_draw_list().push_clip_rect(0, 0, 800, 480, False)
        markers = dict(cache.doubled)
        begin = perf_counter()
        win.draw(surface, root, {})
        graphics.submit()
        dt = round((perf_counter() - begin) * 1000, 4)
        for n, mark in cache.doubled.items():
            if markers.get(n) != mark:
                data['doubles'].append((len(data['trace']), n, cache.records[n][2].__name__ if n in cache.records else 'retired'))
        panes[:] = sorted(((n, s.editor) for n, obj in cache.states.items()
                            if cache.graph.visible(n) and isinstance(s := getattr(obj,'state',None), EditorState)
                            and s.editor is not None),
                          key=lambda item: cache.position(item[0])[0])
        result = []
        for n, ed in panes:
            h = cache.graph.rect(n)[3]
            t = ed.pane.scroll_offset[1]
            b = t + h
            def at(pixel):
                return ed.rows.line(int(pixel // ed.lh))
            blocks = [(r, r+cnt) for _, _, r, cnt in ed.shown]
            lo = min((r for r,_ in blocks), default=0)
            hi = max((r for _,r in blocks), default=0)
            last = at(b - 1)
            if ed.rows.row(last) > (b-1)//ed.lh:
                last -= 1
            result.append([t, at(t), last, at((t+b)*.5), h, ed.lh, ed.rows.count, lo, hi])
        return result, dt

    def step(side, wheel, phase):
        moved, dt = frame(side, wheel)
        settled, _ = frame(side)
        assert len(moved) == len(settled) == 2, (phase, moved)
        data['trace'].append(dict(which=phase, side=side, step=wheel, first=moved, end=settled, ms=dt))
        return tuple(s[0] for s in settled)

    def sweep(side, direction, phase):
        last = None
        same = 0
        for i in range(295 if mode != 'sparse' else 265):
            pos = step(side, direction, phase)
            same = same + 1 if pos == last else 0
            last = pos
            if same == 6:
                break

    try:
        first, data['first_ms'] = frame()
        assert len(panes) == 2, (list(cache.editors), list(local))
        for n, ed in panes:
            ed.source.settle()
        for i in range(20):
            frame()
        data['line_counts'] = [ed.doc.lines for _,ed in panes]
        data['inputs'] = [ed.source.text==txt for (_, ed),txt in zip(panes, original)]
        data['initial'] = frame()[0]
        side = int(mode=='other')
        if mode == 'fine':
            for step_n in range(22):
                step(0, -1., 'approach')
            for direction, phase in ((-1, 'forward'), (1, 'back')):
                for i in range(80):
                    step(i % 2, direction*0.375/40, phase)
        elif mode == 'deep':
            for i, side in enumerate((0,1,0,1)):
                step(side, -183., 'jump')
                step(1-side, 183., 'back')
                step(0, 9999., 'home')
                step(1, 9999., 'home')
        elif mode == 'sparse':
            for i in range(36):
                step(0, -1., 'near')
            step(1, -925., 'jump')
            for i in range(32):
                step(1, 1., 'far')
            # Single source edit after a jump. No file writes or sleeps.
            src = panes[1][1].source
            data['edit_around'] = [ed.handle.scroll[1] for _, ed in panes]
            start = perf_counter()
            src.splice(0, 0, 'calibration = 0.85\n')
            data['splice_ms'] = round((perf_counter()-start)*1000, 4)
            seq = [frame(1)[1] for _ in range(8)]
            src.settle()
            seq.extend(frame(1)[1] for _ in range(8))
            data['edit_frames'] = seq
            data['after_edit'] = [ed.handle.scroll[1] for _, ed in panes]
        else:
            if mode in ('base', 'other'):
                for i in range(22):
                    step(side, -1., 'lead')
                for i in range(7):
                    step(side, -1., 'in')
                for i in range(7):
                    step(1 - side, 1., 'out')
                for i in range(22):
                    step(side, 1., 'return')
                for i in range(2):
                    step(i, 999., 'home')
            sweep(side, -1., 'down')
            for i in (0, 1):
                step(i, -999., 'bottom')
            sweep(1 - side, 1., 'up')
            for i in (1, 0):
                step(i, 999., 'top')
        for i in range(7):
            frame()
        start_runs = cache.executor.runs
        wake.clear()
        for i in range(10):
            frame()
        data['rest'] = [cache.executor.runs - start_runs, len(wake)]
        for _, ed in panes:
            ed.source.settle()
        for _ in range(12):
            frame()
        start_runs = cache.executor.runs
        wake.clear()
        for _ in range(10):
            frame()
        data['settled_rest'] = [cache.executor.runs - start_runs, len(wake)]
        print('result', data['line_counts'], data['inputs'], data['initial'], data['rest'], len(data['doubles']),
              median(t['ms'] for t in data['trace']), flush=True)
        Path(output).write_text(json.dumps(data))
    finally:
        live = list(panes)
        win.close()
        for _, ed in live:
            ed.source.close()
        graphics.close()


if __name__ == '__main__':
    main()
