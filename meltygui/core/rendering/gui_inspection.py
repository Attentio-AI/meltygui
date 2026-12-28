"""An inspection belongs to the ImGui drawing that declares the popup."""
import sys
from types import CodeType

import meltygui_imgui as imgui

from meltygui.core.rendering.drawing import Drawing
from meltygui.core.runtime import dispatch
from meltygui.model.derivatives_model import _callers, _derivatives
from meltygui.model.origin_model import Recording
from meltygui.view.common.inspect_view import _popup


class Inspection:
    def __init__(self, cache, node, point):
        self.cache, self.node = cache, node
        self.drawing = Drawing(imgui, point, self.show, self.active)
        self.recording = Recording()

    def close(self):
        self.recording.stop()

    def active(self):
        stack = self.cache.stack
        return (stack[-1] if stack else 0) == self.node

    def show(self, name, caller, opening):
        fields = _derivatives(caller)
        wide, tall = imgui.get_io().display_size
        w = min(408, wide)
        h = min(tall, max(144, (len(fields) + 1) * imgui.get_frame_height_with_spacing()))
        x, y = self.drawing.point
        if not self.node:
            # Immediate roots emit in surface coordinates, including the title bar.
            x, y = x - self.cache.origin[0], y - self.cache.origin[1]
        x, y = self.cache._fit(self.node, x, y, w, h)
        _, _, state = _popup(fields, key=(name, self.drawing.ordinal), popup=opening, return_extras=True,
                             movable=True, resizable=True,
                             initial={'left': x, 'top': y, 'width': w, 'height': h})
        return state is not None

    def run(self, draw, *args, **kwargs):
        cache = self.cache
        picking = self.drawing.target is None
        result = self.drawing.run(draw, *args, **kwargs)
        if picking and self.drawing.target is None:
            # The router already hit this view. Its own bounds sit behind every drawing in it.
            view = cache.records[self.node][2] if self.node else draw.__gui_definition__[0]
            self.drawing.target = dispatch.code(view)
            self.drawing.ordinal = -1
            self.drawing.opening = True
        target = self.drawing.target
        if picking and target is not None:
            # From the next run on, record the selected call chain: its path here and the live callers above.
            codes = [target] if isinstance(target, CodeType) else [code for code, _ in target[0][1]]
            if not isinstance(target, CodeType):
                self.recording.site = target[0][1][0]
            self.recording.arm([*codes, *_callers(sys._getframe(1), codes[-1])])
        if self.drawing.opening:
            if self.node:
                cache.wake_next(self.node)
            elif cache.request_frame:
                cache.request_frame()
        elif self.drawing.target is None:
            cache.inspect_drawing(None)
        return result
