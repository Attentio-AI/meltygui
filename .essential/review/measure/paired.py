"""CPU time submitting a small editor and inspector, including presentation."""
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns
from types import SimpleNamespace

from benchmark_gui_overhead import Graphics
import meltygui
from meltygui import Source, gui, imgui
from meltygui.rust import draw_any, draw_editor
from meltygui.core.melty import Melty
from meltygui.core.rendering.gui_window_prototype import _GuiWindow
from meltygui.core.runtime.app import _state
from meltygui.core.styling.style_core import ImGuiStyleManager

SOURCE = '\n'.join(f'BAND_{i:02} = {i % 7}' for i in range(72)) + '\n'
source = Source(SOURCE, 'synth.py')
_state['app_id'] = 'melty-proof-time'
Melty.root_fill = (800., 600., 0.)
Melty.style_manager = ImGuiStyleManager()


@gui
def both(input_value: Source):
    draw_editor(input_value, left=0., top=0., width=400., height=600.)
    draw_any(input_value, left=400., top=0., width=400., height=600.)


def run():
    graphics = Graphics()
    window = _GuiWindow()
    surface = SimpleNamespace(impl=SimpleNamespace(drag_mouse_pos=None), request_frame=lambda: None)
    io = imgui.get_io()
    source.tree
    source.settle()
    _ = source.tree

    def frame(x, y):
        io.mouse_pos = (x, y)
        graphics.gl.glFinish()
        imgui.new_frame()
        imgui.set_next_window_position(0, 0)
        imgui.set_next_window_size(800, 600)
        imgui.begin('comparison', flags=imgui.WINDOW_NO_TITLE_BAR | imgui.WINDOW_NO_RESIZE |
                    imgui.WINDOW_NO_MOVE | imgui.WINDOW_NO_SCROLLBAR | imgui.WINDOW_NO_SAVED_SETTINGS)
        imgui.set_cursor_screen_pos((0., 0.))
        imgui.get_window_draw_list().push_clip_rect(0, 0, 800, 600, False)
        t0 = perf_counter_ns()
        value = window.draw(surface, both, {'value': source})
        graphics.submit()
        total = (perf_counter_ns() - t0) / 1e6
        assert value == (False, source), value
        return total, imgui.get_draw_data().total_vtx_count

    try:
        for i in range(46):
            frame(649., 12. + 21. * ((i * 7) % 23))
        source.settle()
        samples = [frame(649., 12. + 21. * ((i * 7) % 23)) for i in range(100)]
        values, counts = zip(*samples[10:])
        for _ in range(6):
            frame(649., 117.)
        cycles = window.cache.executor.runs
        still = [frame(649., 117.) for _ in range(15)]
        idle_runs = window.cache.executor.runs - cycles
        out = dict(path=meltygui.__file__,gpu=graphics.renderer_name,idle_runs=idle_runs,
                   hover_ms=median(values),p95_ms=sorted(values)[84],still_ms=median(t for t,_ in still),
                   vertices=median(counts),min_vertices=min(counts),max_vertices=max(counts))
        print(out)
        Path(sys.argv[1]).write_text(json.dumps(out))
    finally:
        window.close()
        source.close()
        graphics.close()


if __name__ == '__main__':
    run()
