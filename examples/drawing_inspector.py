"""Standalone ImGui hit-testing demo. Its popup receives the drawing operation and caller frame."""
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
