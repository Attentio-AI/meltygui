"""Pick the geometry emitted by a Python ImGui call inside one window."""
import sys
from contextlib import ExitStack
from ctypes import c_float, c_uint16, c_uint32
from threading import get_ident
from types import BuiltinFunctionType, CodeType, MethodDescriptorType


def _triangle(a, b, c):
    # Coordinates are relative to the pointer. Ignore zero-area triangles.
    ab = a[0] * b[1] - a[1] * b[0]
    bc = b[0] * c[1] - b[1] * c[0]
    ca = c[0] * a[1] - c[1] * a[0]
    return (ab + bc + ca != 0 and
            (min(ab, bc, ca) >= 0 or max(ab, bc, ca) <= 0))


def _pick(ui, draw, point, spans):
    """Read the same flat index buffer as the GLFW renderer, before framebuffer scaling."""
    if not spans:
        return None
    x, y = point
    index = {2: c_uint16, 4: c_uint32}[ui.INDEX_SIZE]
    indices = (index * draw.idx_buffer_size).from_address(draw.idx_buffer_data)
    vertices = (c_float * (draw.vtx_buffer_size * ui.VERTEX_SIZE // 4)).from_address(draw.vtx_buffer_data)

    def vertex(i):
        at = (indices[i] * ui.VERTEX_SIZE + ui.VERTEX_BUFFER_POS_OFFSET) // 4
        return vertices[at] - x, vertices[at + 1] - y

    end = draw.idx_buffer_size
    for command in reversed(draw.commands):
        start = end - command.elem_count
        left, top, right, bottom = command.clip_rect
        if left <= x < right and top <= y < bottom:
            for i in range(end - 3, start - 1, -3):
                if _triangle(vertex(i), vertex(i + 1), vertex(i + 2)):
                    return next((key for lo, hi, key in reversed(spans) if lo <= i < hi), None)
        end = start
    return None


class Drawing:
    """Watch native ImGui calls only on a pick or while the selected drawing runs.

    The binding's return event happens inside the caller's CALL instruction.
    That is where the popup runs. Never keep a Python frame in the selection.
    """
    def __init__(self, ui, point, popup, active=None):
        self.ui, self.point, self.popup = ui, point, popup
        self.begin_paint = getattr(getattr(ui, 'core', None), '_begin_paint', None)
        self.paint = None
        self.active = active
        self.layers = ()
        self.target = None
        self.opening = False

    def _before(self, code, offset, fn, first):
        if self.site is not None and (offset != self.site or self.visible):
            return sys.monitoring.DISABLE
        if get_ident() != self.thread or self.start is not None:
            return
        if type(fn) is MethodDescriptorType:
            receiver = first
        elif type(fn) is BuiltinFunctionType:
            receiver = fn.__self__
        else:
            return
        self.called = fn
        if type(receiver) is self.ui.core._DrawList:
            # A repeated draw on the same list in this invocation already has its path.
            if self.site is not None and receiver is self.receiver and self.checked is sys._getframe(1):
                self._begin()
                return
        elif type(fn) is not BuiltinFunctionType or fn.__module__ != self.ui.core.__name__:
            return
        if self.active and not self.active():
            return
        self.receiver = receiver
        self.draw = self.ui.get_window_draw_list()
        self._begin()
        if self.target is None:
            self.item = self.ui.get_item_rect_min(), self.ui.get_item_rect_max()

    def _begin(self):
        self.start = self.draw.idx_buffer_size
        if self.site is not None and self.remaining == 0 and self.begin_paint:
            self.paint_start = self.begin_paint()

    @staticmethod
    def _path(frame):
        path = []
        while frame is not None and frame.f_code is not Drawing._observe.__code__:
            path.append((frame.f_code, frame.f_lasti))
            frame = frame.f_back
        return tuple(path) if frame is not None else None

    def _follow(self, caller, name):
        # Each emitting occurrence counts. Only check the path once per invocation.
        (expected, path), _ = self.target
        if name != expected:
            return
        if caller is not self.checked:
            if self._path(caller) != path:
                return
            self.checked = caller
        self.remaining -= 1
        if self.remaining == -1:
            self._show(name, caller)

    def _show(self, name, caller):
        # The match is final. Give the popup its own drawing events, even inside this callback.
        self.watch.close()
        self.visible = sys.call_tracing(self.popup, (name, caller, self.opening))
        self.opening = False

    def _after(self, code, offset, fn, first, caller=None):
        # A style callback can call a builtin while the binding is still emitting the shape.
        if self.start is None or get_ident() != self.thread or fn is not self.called:
            return
        start, self.start = self.start, None
        if self.paint_start:
            self.paint = self.ui.core._end_paint(self.paint_start)
            self.paint_start = 0
        draw = self.draw if self.site is not None else self.ui.get_window_draw_list()
        stop = draw.idx_buffer_size
        if stop <= start:
            return
        if caller is None:
            caller = sys._getframe(1)
        if self.target is not None:
            self._follow(caller, fn.__name__)
            return
        path = self._path(caller)
        if path is None:
            return
        site = fn.__name__, path
        ordinal = self.counts.get(site, 0)
        self.counts[site] = ordinal + 1
        key = site, ordinal
        self.spans.append((start, stop, key))
        if self.begin_paint:
            from meltygui.core.styling.relative_style import NOW
            if NOW[0].fills:
                self.contexts[key] = NOW[0].fills[0]
        self.draw = draw
        # Widget bounds include whitespace, such as the gaps between words.
        item = self.ui.get_item_rect_min(), self.ui.get_item_rect_max()
        if item != self.item:
            (x0, y0), (x1, y1) = item
            a, b = draw.get_clip_rect_min()
            c, d = draw.get_clip_rect_max()
            x, y = self.point
            if max(a, x0) <= x < min(c, x1) and max(b, y0) <= y < min(d, y1):
                self.widget = key

    def run(self, body, *args, **kwargs):
        self.start = self.draw = self.widget = None
        self.paint_start, self.paint = 0, None
        self.site = self.checked = self.receiver = None
        self.remaining = self.target[1] if isinstance(self.target, tuple) else 0
        self.spans, self.counts = [], {}
        self.contexts = {}
        self.thread = get_ident()
        self.visible = False
        try:
            result = self._observe(body, *args, **kwargs)
            if self.target is None:
                self.target = _pick(self.ui, self.draw, self.point, self.spans) or self.widget
                self.opening = self.target is not None
                if self.opening:
                    self.ordinal = next(i for i, (_, _, key) in enumerate(self.spans) if key == self.target)
                    self.layers = self.contexts.get(self.target, ())
            elif not self.visible:
                self.target = None
            return result
        finally:
            if self.paint_start:
                self.ui.core._end_paint(self.paint_start)
            self.paint = None
            self.contexts = self.checked = self.receiver = self.called = self.draw = self.spans = self.counts = None

    def _return(self, code, offset, value, frame=None):
        # The view has finished painting, but its arguments, locals and callers are still live.
        if get_ident() == self.thread and self.active():
            self._show(code.co_name, frame or sys._getframe(1))

    def _profile(self, frame, event, fn):
        if isinstance(self.target, CodeType):
            if event == 'return' and frame.f_code is self.target:
                self._return(frame.f_code, frame.f_lasti, fn, frame)
        elif event == 'c_call':
            self._before(None, None, fn, None)
        elif event == 'c_return':
            self._after(None, None, fn, None, frame)

    def _observe(self, body, *args, **kwargs):
        monitor = getattr(sys, 'monitoring', None)
        slot = next((i for i in (4, 3) if monitor and monitor.get_tool(i) is None), None)
        with ExitStack() as self.watch:
            if slot is None:
                # Python 3.11 or both monitoring slots in use. Leave existing profilers alone.
                if sys.getprofile() is None:
                    self.watch.callback(sys.setprofile, None)
                    sys.setprofile(self._profile)
            else:
                monitor.use_tool_id(slot, 'ImGui drawing')
                self.watch.callback(monitor.free_tool_id, slot)

                def listen(event, callback):
                    monitor.register_callback(slot, event, callback)
                    self.watch.callback(monitor.register_callback, slot, event, None)

                if isinstance(self.target, CodeType):
                    listen(monitor.events.PY_RETURN, self._return)
                    monitor.set_local_events(slot, self.target, monitor.events.PY_RETURN)
                    self.watch.callback(monitor.set_local_events, slot, self.target, 0)
                else:
                    listen(monitor.events.CALL, self._before)
                    listen(monitor.events.C_RETURN, self._after)
                    if self.target is None:
                        monitor.set_events(slot, monitor.events.CALL)
                        self.watch.callback(monitor.set_events, slot, 0)
                    else:
                        leaf, self.site = self.target[0][1][0]
                        monitor.set_local_events(slot, leaf, monitor.events.CALL)
                        self.watch.callback(monitor.set_local_events, slot, leaf, 0)
            return body(*args, **kwargs)
