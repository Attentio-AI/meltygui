"""Exercise the standalone ImGui inspector without a window or a GPU."""
import sys

import meltygui_imgui as ui
import pytest

from meltygui.core.rendering.drawing import Drawing


class Inspector:
    def __init__(self, imgui, popup):
        self._api = imgui
        self.popup = popup
        self.press = self.drawing = None

    @property
    def opening(self):
        return self.drawing is not None and self.drawing.opening

    def _release(self):
        ui = self._api
        over = ui.is_window_hovered(ui.HOVERED_ALLOW_WHEN_BLOCKED_BY_POPUP)
        if ui.is_mouse_clicked(1):
            self.press = ui.get_mouse_pos() if over else None
        if ui.is_mouse_dragging(1, 4):
            self.press = None
        if ui.is_mouse_released(1):
            start, self.press = self.press, None
            if over and start is not None:
                x, y = ui.get_mouse_pos()
                if (x - start[0]) ** 2 + (y - start[1]) ** 2 < 16:
                    return x, y

    def inspect(self, body, *args):
        point = self._release()
        if point is not None:
            self.drawing = Drawing(self._api, point, self.show)
        if self.drawing is None:
            return body(*args)
        result = self.drawing.run(body, *args)
        if self.drawing.target is None:
            self.drawing = None
        return result

    def show(self, name, caller, opening):
        ui = self._api
        if opening:
            ui.open_popup('##inspect')
        with ui.begin_popup('##inspect') as popup:
            if popup.opened:
                self.popup(name, caller)
            return popup.opened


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

    def run(x, y, *, right=False, gain=.5, body=scene):
        io.mouse_pos = x, y
        io.mouse_down[1] = right
        ui.new_frame()
        ui.set_next_window_position(0, 0)
        ui.set_next_window_size(*io.display_size)
        with ui.begin('Test', flags=ui.WINDOW_NO_DECORATION):
            assert inspection.inspect(body, gain) is False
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


@pytest.mark.parametrize(('x', 'y', 'minimum', 'owner'), [
    (147, 50, 14, 'left'),       # The closer bar is painted first.
    (149, 50, 14, 'right'),
    (145, 50, 20, 'left'),       # Its neighbor's expansion reaches a direct hit.
    (147, 50, 0, 'paper'),
    (147, 50, 2, 'paper'),
    (143, 62, 14, 'paper'),      # Only the narrow axis grows.
    (190, 40, 14, 'flat'),       # A short horizontal rectangle.
    (205, 48, 14, 'paper'),      # Its long axis stays put.
    (219, 50, 14, 'paper'),      # Outside the command clip.
    (224, 50, 14, 'clipped'),
    (244, 50, 14, 'paper'),      # A hidden rectangle cannot grow into the clip.
    (267, 50, 14, 'paper'),      # Zero area.
    (288, 50, 14, 'cover'),      # A later fill covers the smaller drawing.
    (317, 50, 14, 'widget'),     # Beside the whitespace between two lines.
    (317, 50, 0, 'paper'),
])
def test_inspect_min_size(frame, monkeypatch, x, y, minimum, owner):
    """Any triangulation works. The selected owner must follow the visible rectangles."""
    from meltygui import toggles

    monkeypatch.setattr(toggles, 'inspect_min_size', minimum)

    def scene(gain):
        draw = ui.get_window_draw_list()

        def bar(row, left, top, right, bottom):
            draw.add_rect_filled(left, top, right, bottom, 0xffffffff)

        bar('paper', 130, 25, 360, 100)
        bar('left', 143, 30, 145, 60)
        bar('right', 151, 30, 153, 60)
        bar('flat', 170, 44, 200, 46)
        draw.push_clip_rect(220, 25, 245, 80, True)
        bar('clipped', 220, 30, 222, 60)
        bar('hidden', 246, 30, 248, 60)
        draw.pop_clip_rect()
        bar('empty', 267, 30, 267, 60)
        bar('under', 290, 30, 292, 60)
        bar('cover', 278, 25, 306, 75)

        def lines(row):
            ui.set_cursor_screen_pos((320, 30))
            ui.text('I\n\nI')

        lines('widget')
        return False

    assert not frame(x, y, right=True, body=scene)
    assert not frame(x, y, body=scene)
    assert frame(x, y, body=scene)[-1][1] == owner


def test_right_drag_out_and_back_and_empty_space(frame):
    assert not frame(42, 150, right=True)
    assert not frame(90, 150, right=True)
    assert not frame(42, 150, right=True)
    assert not frame(42, 150)
    assert not frame(42, 150)
    assert not frame(200, 80, right=True)
    assert not frame(200, 80)
    assert not frame(200, 80)
