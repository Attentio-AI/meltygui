"""The hit view owns Inspect. A drawing under the pointer takes precedence over the view background."""
import sys
from types import CodeType

import meltygui_imgui as imgui

from meltygui.core.rendering.drawing import Drawing
from meltygui.core.runtime import dispatch
from meltygui.core.styling import relative_style as styles
from meltygui.model.derivatives_model import _callers, _derivatives
from meltygui.model.inspect_literal_model import inspections
from meltygui.model.inspect_state_model import annotate
from meltygui.model.origin_model import Recording
from meltygui.view.common.inspect_view import _opening, _popup


def _parameters(name):
    """The Cython binding publishes parameter names in the first line of its docstring."""
    function = getattr(imgui.core._DrawList, name, None) or getattr(imgui.core, name, None)
    signature = (getattr(function, '__doc__', '') or '').partition('\n')[0]
    names = signature.partition('(')[2].partition(')')[0].removeprefix('self, ')
    return tuple(part.partition('=')[0].split()[-1] for part in names.split(',') if part.strip())


class Inspection:
    held = None  # Existing popup bindings for a move or resize frame.
    pins = None  # Other outputs of the last completed drawing.

    def __init__(self, cache, node, point):
        self.cache, self.node = cache, node
        self.drawing = Drawing(imgui, point, self.show, self.active, self.underneath)
        self.back = None
        self.recording = Recording()
        self.pins = {}
        self.callers = self.path = ()
        inspections.add(self)

    def replace(self, previous, updated):
        """Keep the selected call and ordinal through a constant-only replacement."""
        if not any(c is previous for c in (*self.path, *self.callers)):
            return

        def current(code):
            return updated if code is previous else code

        self.path = tuple(map(current, self.path))
        self.callers = tuple(map(current, self.callers))
        self.view_code = current(self.view_code)
        self.recording.view = current(self.recording.view)
        drawing = self.drawing
        for attr in ('target', 'behind'):
            target = getattr(drawing, attr)
            if isinstance(target, tuple):
                (name, path), ordinal = target
                changed = (name, tuple((current(code), offset) for code, offset in path)), ordinal
                if target in drawing.keys:
                    drawing.keys[changed] = drawing.keys.pop(target)
                setattr(drawing, attr, changed)
            else:
                setattr(drawing, attr, current(target))
        if isinstance(drawing.target, tuple):
            self.recording.site = drawing.target[0][1][0]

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
        inspections.discard(self)
        self.recording.stop()

    def active(self):
        stack = self.cache.stack
        return (stack[-1] if stack else 0) == self.node

    def bind(self, name, caller):
        recording = self.recording
        recording.drawing = name if self.drawing.ordinal >= 0 else ''
        paint = self.drawing.paint
        if not recording.drawing and self.node:
            paint = imgui.core._ground_paint()
        if styles.NOW[0].lettered and ('text' in name or name in ('button', 'label_text', 'selectable')):
            paint = {**(paint or {}), **imgui.core._font_paint()}
        recording.paint = paint
        try:
            return _derivatives(caller)
        finally:
            recording.drawing = recording.paint = None

    def underneath(self, name, caller, site):
        if self.held is not None:
            return
        rec = self.recording
        previous = rec.site, rec.parameters
        rec.site, rec.parameters = site, _parameters(name)
        try:
            self.back = self.bind(name, caller)
        finally:
            rec.site, rec.parameters = previous

    def show(self, name, caller, opening):
        fields = self.held
        if fields is None:
            try:
                fields = self.bind(name, caller)
            finally:
                self.recording.pause()
            annotate(fields)
            if self.back is not None and fields._stack and self.back._stack:
                fields._stack.add('behind', self.back._stack, 'Behind')
                self.back = None
        before = styles.NOW[0]
        # Measure and render inspection controls outside the style they are measuring.
        styles.switch(styles.ROOT)
        try:
            w, h = _opening(fields, *imgui.get_io().display_size) if opening else (0., 0.)
            x, y = self.drawing.point
            if not self.node:
                # Immediate roots emit in surface coordinates, including the title bar.
                x, y = x - self.cache.origin[0], y - self.cache.origin[1]
            x, y = self.cache._fit(self.node, x, y, w, h)
            _, _, state = _popup(fields, key=(name, self.drawing.ordinal), popup=opening, return_extras=True,
                                 movable=True, resizable=True,
                                 initial={'left': x, 'top': y, 'width': w, 'height': h})
        finally:
            styles.switch(before)
        return state is not None

    def run(self, draw, *args, **kwargs):
        cache = self.cache
        self.back = None
        picking = self.drawing.target is None
        if picking:
            view = cache.records[self.node][2] if self.node else draw.__gui_definition__[0]
            self.pins.clear()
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
            scope = cache.captures.get(self.node)
            context = getattr(scope, 'context', None)
            if context is not None:
                self.drawing.layers = context.layers
            self.drawing.target = self.view_code
            self.drawing.ordinal = -1
            self.drawing.opening = True
        target = self.drawing.target
        if picking and target is not None:
            # From the next run on, record the selected call chain: its path here and the live callers above.
            self.path = (target,) if isinstance(target, CodeType) else tuple(code for code, _ in target[0][1])
            self.recording.view = self.path[-1]
            if self.drawing.behind:
                self.path += tuple(code for code, _ in self.drawing.behind[0][1])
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
