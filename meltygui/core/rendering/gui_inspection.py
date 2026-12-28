"""The hit view owns Inspect. A drawing under the pointer takes precedence over the view background."""
import sys
from types import CodeType

import meltygui_imgui as imgui

from meltygui.core.rendering.drawing import Drawing
from meltygui.core.runtime import dispatch
from meltygui.core.styling import relative_style as styles
from meltygui.model.derivatives_model import _callers, _derivatives
from meltygui.model.inspect_state_model import annotate, usage_label
from meltygui.model.origin_model import Recording
from meltygui.view.common.inspect_view import _background, _expanded, _popup


def _parameters(name):
    """The Cython binding publishes parameter names in the first line of its docstring."""
    function = getattr(imgui.core._DrawList, name, None) or getattr(imgui.core, name, None)
    signature = (getattr(function, '__doc__', '') or '').partition('\n')[0]
    names = signature.partition('(')[2].partition(')')[0].removeprefix('self, ')
    return tuple(part.partition('=')[0].split()[-1] for part in names.split(',') if part.strip())


class Inspection:
    held = None  # Existing popup bindings for a move or resize frame.

    def __init__(self, cache, node, point):
        self.cache, self.node = cache, node
        self.drawing = Drawing(imgui, point, self.show, self.active)
        self.recording = Recording()
        self.callers = self.path = ()

    last_style = None
    exits = 0

    def style_exit(self, frame):
        """An empty-space pick uses the last block in the selected view. Drawings win."""
        drawing = self.drawing
        if drawing.target is None:
            if frame.f_code is self.view_code:
                self.last_style = frame.f_lasti
                self.exits += 1
        elif drawing.target is frame.f_code and not drawing.visible:
            self.remaining -= 1
            if self.remaining == 0 and self.last_style == frame.f_lasti:
                drawing._show('style', frame)

    def close(self):
        self.recording.stop()

    def active(self):
        stack = self.cache.stack
        return (stack[-1] if stack else 0) == self.node

    def show(self, name, caller, opening):
        fields = self.held
        if fields is None:
            start = self.drawing.fill
            self.recording.fill = imgui.core._fill_path(start) if start and isinstance(self.drawing.target, tuple) else None
            try:
                fields = _derivatives(caller)
            finally:
                self.recording.fill = None
                self.recording.pause()
            annotate(fields)
        background = _background(fields) is not None
        wide, tall = imgui.get_io().display_size
        w, h = min(408, wide), min(144, tall)
        if opening and fields:
            from meltygui.view.common.dict_view import ARROW, PAD, SPLIT, pitch
            label = 0.
            for key in fields:
                status = usage_label(fields, key)
                extra = imgui.core._box_text(status).x + 2 * PAD if status else 0.
                label = max(label, imgui.core._box_text(key).x + extra)
            w = min(wide, max(w, (label + ARROW + 2 * PAD) / SPLIT))
            rows = len(fields) + sum(count for _, count in _expanded(fields))
            h = min(tall, max(h, (rows + 1) * pitch(1)))
            if background:
                w = min(wide, w + 240.)
                h = min(tall, 404. if w >= 520. else 580.)
        x, y = self.drawing.point
        if not self.node:
            # Immediate roots emit in surface coordinates, including the title bar.
            x, y = x - self.cache.origin[0], y - self.cache.origin[1]
        x, y = self.cache._fit(self.node, x, y, w, h)
        before = styles.NOW[0]
        if background:
            # A constant background must not recolor the controls used to edit it.
            styles.switch(styles.ROOT)
        try:
            _, _, state = _popup(fields, key=(name, self.drawing.ordinal), popup=opening, return_extras=True,
                                 movable=True, resizable=True,
                                 initial={'left': x, 'top': y, 'width': w, 'height': h})
        finally:
            if background:
                styles.switch(before)
        return state is not None

    def run(self, draw, *args, **kwargs):
        cache = self.cache
        picking = self.drawing.target is None
        if picking:
            view = cache.records[self.node][2] if self.node else draw.__gui_definition__[0]
            self.view_code = dispatch.code(view)
            self.exits = 0
        self.remaining = self.exits
        if not picking and self.held is None:
            self.recording.arm(self.path)
        try:
            result = self.drawing.run(draw, *args, **kwargs)
        finally:
            self.recording.pause()
        if picking and self.drawing.target is None:
            # The router already hit this view. Its own bounds sit behind every drawing in it.
            self.drawing.target = self.view_code
            self.drawing.ordinal = -1
            self.drawing.opening = True
        target = self.drawing.target
        if picking and target is not None:
            # From the next run on, record the selected call chain: its path here and the live callers above.
            self.path = (target,) if isinstance(target, CodeType) else tuple(code for code, _ in target[0][1])
            self.recording.view = self.path[-1]
            if not isinstance(target, CodeType):
                self.recording.site = target[0][1][0]
                self.recording.parameters = _parameters(target[0][0])
            # The straight-line caller plan can stop at a branch. Retained ancestors are known.
            parents = (dispatch.code(cache.records[node][2]) for node in cache.stack if node)
            self.callers = (*_callers(sys._getframe(1), self.recording.view), *parents)
        if self.drawing.opening:
            if self.node:
                cache.wake_next(self.node)
            elif cache.request_frame:
                cache.request_frame()
        elif self.drawing.target is None:
            cache.inspect_drawing(self.node)
        return result
