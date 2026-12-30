"""Pick the geometry emitted by a Python ImGui call inside one window."""
import sys
from contextlib import ExitStack
from ctypes import c_float, c_uint16, c_uint32
from dis import get_instructions
from functools import lru_cache
from threading import get_ident
from types import BuiltinFunctionType, CodeType, MethodDescriptorType


def _distance(box, x, y, minimum, clip):
    """Squared distance to the original rectangle, within its centered pick area."""
    left, top, right, bottom = box
    if not minimum:
        return 0. if left <= x < right and top <= y < bottom else None
    if not (left < right and top < bottom):
        return None
    if not left <= x <= right and abs(2 * x - left - right) > minimum:
        return None
    if not top <= y <= bottom and abs(2 * y - top - bottom) > minimum:
        return None
    a, b, c, d = clip
    if right <= a or bottom <= b or left >= c or top >= d:
        return None
    dx, dy = max(left - x, x - right, 0.), max(top - y, y - bottom, 0.)
    return dx * dx + dy * dy


def _layers(draw, spans, x, y):
    """Intersect drawing occurrences with their clipped commands, front to back."""
    span = len(spans) - 1
    end = draw.idx_buffer_size
    for command in reversed(draw.commands):
        stop = end
        end -= command.elem_count
        left, top, right, bottom = clip = command.clip_rect
        if not (left <= x < right and top <= y < bottom):
            continue
        while stop > end:
            while span >= 0 and stop <= spans[span][0]:
                span -= 1
            if span < 0:
                return
            lo, hi, key = spans[span]
            if stop > hi:
                lo, key = hi, None
            first = max(lo, end)
            yield first, stop, key, clip
            stop = first


def _contains(outer, inner):
    return (outer[0] <= inner[0] and outer[1] <= inner[1] and
            outer[2] >= inner[2] and outer[3] >= inner[3])


def _pick(ui, draw, point, spans, items=None, behind=None):
    """Read the same flat index buffer as the GLFW renderer, before framebuffer scaling."""
    if not spans:
        return None
    from meltygui.core.runtime.toggles import Toggles

    minimum = max(0., Toggles.inspect_min_size)
    x, y = point
    index = {2: c_uint16, 4: c_uint32}[ui.INDEX_SIZE]
    indices = (index * draw.idx_buffer_size).from_address(draw.idx_buffer_data)
    stride = ui.VERTEX_SIZE // 4
    offset = ui.VERTEX_BUFFER_POS_OFFSET // 4
    vertices = (c_float * (draw.vtx_buffer_size * stride)).from_address(draw.vtx_buffer_data)

    def triangle(i, px=x, py=y):
        a, b, c = indices[i] * stride + offset, indices[i + 1] * stride + offset, indices[i + 2] * stride + offset
        ax, bx, cx = vertices[a] - px, vertices[b] - px, vertices[c] - px
        if (ax < 0 and bx < 0 and cx < 0) or (ax > 0 and bx > 0 and cx > 0):
            return False
        ay, by, cy = vertices[a + 1] - py, vertices[b + 1] - py, vertices[c + 1] - py
        # All three edges must face the same way around the point. Ignore zero area.
        ab, bc, ca = ax * by - ay * bx, bx * cy - by * cx, cx * ay - cy * ax
        return ab + bc + ca != 0 and (min(ab, bc, ca) >= 0 or max(ab, bc, ca) <= 0)

    def rectangle(i):
        # ImDrawList emits two triangles sharing the diagonal AC: ABC, ACD.
        if indices[i] != indices[i + 3] or indices[i + 2] != indices[i + 4]:
            return None
        a, c = indices[i] * stride + offset, indices[i + 2] * stride + offset
        b, d = indices[i + 1] * stride + offset, indices[i + 5] * stride + offset
        left, top, right, bottom = vertices[a], vertices[a + 1], vertices[c], vertices[c + 1]
        if ((vertices[b] == right and vertices[b + 1] == top and vertices[d] == left and vertices[d + 1] == bottom)
                or (vertices[b] == left and vertices[b + 1] == bottom and vertices[d] == right and vertices[d + 1] == top)):
            if right < left:
                left, right = right, left
            if bottom < top:
                top, bottom = bottom, top
            return left, top, right, bottom

    def covers(box, first, stop):
        # A rounded background can enclose the foreground across several triangles.
        x0, y0, x1, y1 = box
        return all(any(triangle(j, px, py) for j in range(first, stop, 3))
                   for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))

    def selected(key):
        if key and behind is not None:
            # A sibling painted earlier (e.g. an editor wash) is absent from f_back.
            past = False
            for lo, hi, other, _ in _layers(draw, spans, x, y):
                if other == key:
                    past = True
                elif past and other and any(triangle(j) for j in range(hi - 3, lo - 1, -3)):
                    behind.append(other)
                    break
        return key
    # A foreground near miss beats a containing background. A directly hit peer wins.
    best, nearest, bounds = None, float('inf'), None
    for first, stop, key, clip in _layers(draw, spans, x, y):
        if items and stop in items:
            box, item_clip = items[stop]
            distance = _distance(box, x, y, minimum, item_clip)
            if minimum and distance == 0 and best and _contains(box, bounds):
                return selected(best)
            if distance is not None and distance < nearest:
                best, nearest, bounds = key, distance, box
        i = stop
        while i > first:
            if minimum and i - first >= 6 and (box := rectangle(i - 6)) is not None:
                i -= 6
                distance = _distance(box, x, y, minimum, clip)
                if distance == 0:
                    return selected(best if best and _contains(box, bounds) else key)
                if key and distance is not None and distance < nearest:
                    best, nearest, bounds = key, distance, box
                continue
            i -= 3
            if triangle(i):
                if best and best is not key and minimum and covers(bounds, first, stop):
                    return selected(best)
                return selected(key)
    return selected(best)


@lru_cache(maxsize=512)
def _loop_keys(code, offset):
    """Names bound by the enclosing loops. Keep data keys, never coordinates or indices."""
    instructions = list(get_instructions(code))
    keys = []
    for i, op in enumerate(instructions):
        if op.opname != 'FOR_ITER' or not op.offset < offset < op.argval:
            continue
        for item in instructions[i+1:]:
            if item.opname.startswith('UNPACK_'):
                continue
            if item.opname not in ('STORE_FAST', 'STORE_DEREF'):
                break
            keys.append(item.argval)
    return keys


def _identity(frame, path):
    parts = []
    for i, (code, offset) in enumerate(path):
        names = _loop_keys(code, offset)
        if names:
            values = frame.f_locals
            for name in names:
                value = values.get(name)
                if type(value) is dict:
                    value = value.get('id', value.get('key'))
                elif type(value) is not str and name not in ('key', 'id', 'name'):
                    continue
                if type(value) in (str, int):
                    parts.append((i, name, value))
        frame = frame.f_back
    return tuple(parts)


class Drawing:
    """Watch native ImGui calls only on a pick or while the selected drawing runs.

    The binding's return event happens inside the caller's CALL instruction.
    That is where the popup runs. Never keep a Python frame in the selection.
    """
    def __init__(self, ui, point, popup, active=None, underneath=None):
        self.underneath = underneath
        self.behind = None
        self.keys = {}
        self.ui, self.point, self.popup = ui, point, popup
        self.begin_paint = getattr(getattr(ui, 'core', None), '_begin_paint', None)
        self.paint = None
        self.active = active
        self.layers = ()
        self.target = None
        self.opening = False

    def _before(self, code, offset, fn, first):
        if self.site is not None and ((code, offset) not in self.sites or self.visible):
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
        if self.site is not None and self.begin_paint and (
                self.remaining == 0 or self.keys or self.behind is not None):
            self.paint_start = self.begin_paint()

    @staticmethod
    def _path(frame):
        path = []
        while frame is not None and frame.f_code is not Drawing._observe.__code__:
            path.append((frame.f_code, frame.f_lasti))
            frame = frame.f_back
        return tuple(path) if frame is not None else None

    def _follow(self, caller, name):
        for target in (self.behind, self.target):
            if target is None:
                continue
            (expected, path), _ = target
            if name != expected:
                continue
            if caller is not self.checked or not self.route or self.route[0][1] != caller.f_lasti:
                self.checked, self.route = caller, self._path(caller)
            if self.route != path:
                continue
            identity = self.keys.get(target)
            if identity:
                if _identity(caller, path) != identity:
                    continue
            else:
                n = self.counts.get(target, 0)
                self.counts[target] = n + 1
                if target is self.target:
                    self.remaining -= 1
                if n != target[1]:
                    continue
            if target is self.behind:
                self.underneath(name, caller, path[0])
                continue
            else:
                self._show(name, caller)
            return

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
        if self.underneath:
            identity = _identity(caller, path)
            if identity:
                self.identities[key] = identity
        if self.begin_paint:
            from meltygui.core.styling.relative_style import NOW
            if NOW[0].fills or NOW[0].lettered:
                self.contexts[key] = NOW[0]
        self.draw = draw
        # Widget bounds include whitespace, such as the gaps between words.
        item = self.ui.get_item_rect_min(), self.ui.get_item_rect_max()
        if item != self.item:
            a, b = draw.get_clip_rect_min()
            c, d = draw.get_clip_rect_max()
            x, y = self.point
            if a <= x < c and b <= y < d:
                if self.items is None:
                    self.items = {}
                self.items[stop] = ((*item[0], *item[1]), (a, b, c, d))

    def run(self, body, *args, **kwargs):
        self.start = self.draw = None
        self.paint_start, self.paint = 0, None
        self.site = self.checked = self.receiver = None
        self.remaining = self.target[1] if isinstance(self.target, tuple) else 0
        self.spans, self.counts, self.items = [], {}, None
        self.contexts, self.identities = {}, {}
        self.thread = get_ident()
        self.visible = False
        try:
            result = self._observe(body, *args, **kwargs)
            if self.target is None:
                behind = [] if self.underneath else None
                self.target = _pick(self.ui, self.draw, self.point, self.spans, self.items, behind)
                self.opening = self.target is not None
                if self.opening:
                    self.ordinal = next(i for i, (_, _, key) in enumerate(self.spans) if key == self.target)
                    self.behind = behind[0] if behind else None
                    self.select()
            elif not self.visible:
                self.target = None
            return result
        finally:
            if self.paint_start:
                self.ui.core._end_paint(self.paint_start)
            self.paint = None
            self.contexts = self.checked = self.receiver = self.called = self.draw = None
            self.spans = self.counts = self.items = self.identities = None

    def select(self):
        layers = []
        for target in (self.target, self.behind):
            if not target:
                continue
            if context := self.contexts.get(target):
                layers.extend(context.layers)
            identity = self.identities.get(target)
            if identity and sum(site == target[0] and key == identity
                                for (site, _), key in self.identities.items()) == 1:
                self.keys[target] = identity
        self.layers = tuple(layers)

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
                        self.sites = {(leaf, self.site)}
                        if self.behind:
                            self.sites.add(self.behind[0][1][0])
                        for code in {code for code, _ in self.sites}:
                            monitor.set_local_events(slot, code, monitor.events.CALL)
                            self.watch.callback(monitor.set_local_events, slot, code, 0)
            return body(*args, **kwargs)
