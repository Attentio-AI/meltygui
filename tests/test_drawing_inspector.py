"""Exercise the standalone ImGui inspector without a window or a GPU."""
import sys
from pathlib import Path
from runpy import run_path

import meltygui_imgui as ui
import pytest

Inspector = run_path(str(Path(__file__).parents[1] / 'tools/inspection/drawing_inspector.py'))['Inspector']


@pytest.fixture
def frame():
    previous = ui.get_current_context()
    context = ui.create_context()
    ui.set_current_context(context)
    io = ui.get_io()
    io.ini_file_name = None
    io.display_size = (410, 270)
    io.fonts.get_tex_data_as_rgba32()
    selected = []

    def popup(operation, caller):
        live = sys._getframe()
        while live is not None and live is not caller:
            live = live.f_back
        assert live is caller
        selected.append((operation, caller.f_locals.get('row'), caller.f_locals.get('gain')))
        ui.text(operation)

    inspection = Inspector(ui, popup)

    def row_view(row, gain):
        y = 40 + 80 * row
        draw = ui.get_window_draw_list()
        draw.add_rect_filled(20, y, 20 + 200 * gain, y + 60, 0xffffffff)
        draw.add_line(70, y, 70, y + 60, 0xff00ffff, 5)
        draw.add_circle(70, y + 30, 20, 0xff00ffff, 32, 4)
        draw.push_clip_rect(20, y, 35, y + 60, True)
        draw.add_triangle_filled(20, y, 85, y + 30, 20, y + 60, 0xff00ff00)
        draw.pop_clip_rect()

    def scene(gain):
        clicked = ui.button('Test', 100, 22)
        for row in (0, 1):
            row_view(row, gain)
        return clicked

    def run(x, y, *, right=False, gain=.5):
        io.mouse_pos = x, y
        io.mouse_down[1] = right
        ui.new_frame()
        ui.set_next_window_position(0, 0)
        ui.set_next_window_size(*io.display_size)
        with ui.begin('Test', flags=ui.WINDOW_NO_DECORATION):
            assert inspection.inspect(scene, gain) is False
        ui.render()
        return selected.copy()

    try:
        run(0, 0)
        yield run
    finally:
        ui.destroy_context(context)
        ui.set_current_context(previous)


@pytest.mark.parametrize(('x', 'y', 'operation', 'row'), [
    (33, 19, 'button', None),
    (30, 70, 'add_triangle_filled', 0),
    (42, 70, 'add_rect_filled', 0),  # outside the triangle's clip
    (70, 70, 'add_line', 0),         # through the hollow circle
    (70, 90, 'add_circle', 0),       # above the line
    (42, 150, 'add_rect_filled', 1),
])
def test_picking_and_live_call(frame, x, y, operation, row):
    assert not frame(x, y, right=True)
    assert not frame(x, y)
    assert frame(x, y) == [(operation, row, .5)]
    assert frame(400, 250, gain=.7)[-1] == (operation, row, .7)


def test_right_drag_out_and_back_and_empty_space(frame):
    assert not frame(42, 150, right=True)
    assert not frame(90, 150, right=True)
    assert not frame(42, 150, right=True)
    assert not frame(42, 150)
    assert not frame(42, 150)
    assert not frame(200, 80, right=True)
    assert not frame(200, 80)
    assert not frame(200, 80)
