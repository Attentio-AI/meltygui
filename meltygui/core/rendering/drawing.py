"""Pick the geometry emitted by a Python ImGui call inside one window."""
import sys
from contextlib import ExitStack
from ctypes import c_float, c_uint16, c_uint32
from threading import get_ident
from types import BuiltinFunctionType, CodeType, MethodDescriptorType
from typing import NamedTuple

from meltygui.core.rendering._gui_native import _active_views
from meltygui.core.runtime import dispatch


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


class Hit(NamedTuple):
    """A paint site within one live view. Only anonymous items consume ordinals."""
    site: tuple
    owner: object
    key: tuple | None
    order: tuple

    @property
    def path(self):
        return self.site[1]

    # Code objects from different files can compare equal.
    def __eq__(self, other):
        return (isinstance(other, Hit) and self.owner is other.owner and tuple.__eq__(self, other)
                and all(a is b for (a, _), (b, _) in zip(self.path, other.path)))

    __hash__ = tuple.__hash__


class Drawing:
    """Observe only the pick and the selected draw. Keep Python frames within this pass."""

    def __init__(self, ui, point, popup, active=None, recording=None, capture=None):
        self.recording, self.capture = recording, capture
        self.behind = None
        self.rejected = False
        self.functions = {}
        self.ui, self.point, self.popup = ui, point, popup
        # CPython 3.13 can report a Cython callable for both module and draw-list methods.
        self.binding = type(ui.core._DrawList.add_circle_filled)
        self.begin_paint = getattr(getattr(ui, 'core', None), '_begin_paint', None)
        self.paint = None
        self.active = active
        self.layers = ()
        self.target = None
        self.opening = False

    def _before(self, code, offset, fn, first, caller=None):
        if self.sites and code is not None and (id(code), offset) not in self.sites:
            return sys.monitoring.DISABLE
        if get_ident() != self.thread or self.start is not None:
            return
        if type(fn) is BuiltinFunctionType:
            if type(fn.__self__) is not self.ui.core._DrawList and fn.__module__ != self.ui.core.__name__:
                return
        elif type(fn) is MethodDescriptorType:
            if type(first) is not self.ui.core._DrawList:
                return
        elif type(fn) is not self.binding or (type(first) is not self.ui.core._DrawList
                                              and getattr(self.ui.core, fn.__name__, None) is not fn):
            return
        if self.active and not self.active():
            return
        if self.target is None:
            self.item = self.ui.get_item_rect_min(), self.ui.get_item_rect_max()
        else:
            self.hit = self._hit(fn.__name__, caller or sys._getframe(1))
            if self.hit is None:
                return
            if self.hit in self.wanted:
                if self.begin_paint:
                    self.paint_start = self.begin_paint()
            elif self.hit.key:
                return
        self.called = fn
        self.draw = self.ui.get_window_draw_list()
        self.start = self.draw.idx_buffer_size

    def _path(self, caller):
        if caller is self.checked and self.route and self.route[0][1] == caller.f_lasti:
            return self.route
        frame, path, loops = caller, [], []
        while frame is not None and frame.f_code is not Drawing._observe.__code__:
            code, offset = frame.f_code, frame.f_lasti
            if self.recording:
                for loop in self.recording.iterations(frame, offset):
                    loops.append((frame, loop))
            path.append((code, offset))
            outer, _, function = dispatch.forwarded(frame.f_back, code)
            if self.recording and self.target is None and id(code) not in self.functions:
                body = function or dispatch.body(frame.f_globals.get(code.co_name))
                if body and dispatch.code(body) is code:
                    self.functions[id(code)] = body
            frame = outer
        self.loops, self.checked = loops, caller
        self.route = tuple(path) if frame is not None else None
        views = self.route and self.recording and _active_views()
        self.owner = views[-1][1] if views else None
        return self.route

    def _hit(self, name, caller):
        path = self._path(caller)
        if not path:
            return
        site = name, path
        key, witness = self.recording.item(self.loops) if self.loops else ((), ())
        order = () if key else (self.counts.get((site, id(self.owner)), 0), witness)
        return Hit(site, self.owner, key, order)

    def _show(self, name, caller):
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
        draw = self.draw if self.target is not None else self.ui.get_window_draw_list()
        stop = draw.idx_buffer_size
        if stop <= start:
            return
        if caller is None:
            caller = sys._getframe(1)
        key = self.hit if self.target is not None else self._hit(fn.__name__, caller)
        if key is None:
            return
        if key.order:
            self.counts[key.site, id(key.owner)] = key.order[0] + 1
        if self.target is not None:
            if key in self.wanted:
                if key == self.target and self.finish is None:
                    self._show(fn.__name__, caller)
                else:
                    # Bind in the emitting helper. A second use cancels that layer.
                    self.matches[key] = None if key in self.matches else self.capture(key, caller)
                    if (self.finish and not self.loops and self.slot is not None and self.recording.watching
                            and len(self.matches) == len(self.wanted)):
                        # A later store can still cancel a layer. Arithmetic is already bound.
                        self.recording.pause(keep_items=True)
                        self._watch_stores(self.recording.codes)
            return
        self.spans.append((start, stop, key))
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

    def hits(self):
        return tuple(hit for hit in (self.target, self.behind) if isinstance(hit, Hit))

    def run(self, body, *args, **kwargs):
        self.start = self.draw = None
        self.paint_start, self.paint = 0, None
        self.checked = self.hit = None
        self.wanted = self.hits()
        self.sites = {(id(hit.path[0][0]), hit.path[0][1]) for hit in self.wanted}
        self.finish = self.target if isinstance(self.target, CodeType) else None
        if any(hit.key for hit in self.wanted):
            self.finish = self.recording.view
        self.spans, self.counts, self.items = [], {}, None
        self.contexts, self.matches, self.probes = {}, {}, {}
        self.thread = get_ident()
        self.visible = False
        try:
            result = self._observe(body, *args, **kwargs)
            if self.target is None:
                behind = [] if self.capture else None
                self.target = _pick(self.ui, self.draw, self.point, self.spans, self.items, behind)
                self.opening = self.target is not None
                if self.opening:
                    self.ordinal = next(i for i, (_, _, key) in enumerate(self.spans) if key == self.target)
                    self.behind = behind[0] if behind else None
                    self.select()
            elif not self.visible or self.rejected:
                self.target = None
            return result
        finally:
            if self.paint_start:
                self.ui.core._end_paint(self.paint_start)
            self.paint = None
            self.contexts = self.checked = self.hit = self.called = self.draw = None
            self.spans = self.counts = self.items = None
            self.loops = self.owner = self.probes = self.matches = None

    def select(self):
        layers = []
        for hit in self.hits():
            if context := self.contexts.get(hit):
                layers.extend(context.layers)
            if hit.key is not None and not any(other is not hit and other == hit for _, _, other in self.spans):
                continue
            if hit is self.target:
                self.rejected = True
            else:
                self.behind = None
        self.layers = tuple(layers)

    def _return(self, code, offset, value, frame=None):
        if get_ident() != self.thread or not self.active():
            return
        if isinstance(self.target, CodeType):
            self._show(code.co_name, frame or sys._getframe(1))
        elif self.matches.get(self.target) is not None:
            self._show(self.target.site[0], frame or sys._getframe(1))

    def _profile(self, frame, event, fn):
        if event == 'return' and frame.f_code is self.finish:
            self._return(frame.f_code, frame.f_lasti, fn, frame)
        elif event == 'c_call' and not isinstance(self.target, CodeType):
            self._before(None, None, fn, None, frame)
        elif event == 'c_return':
            self._after(None, None, fn, None, frame)

    def _enable(self, code, event):
        """One cleanup per code object, even when we watch both its draws and return."""
        monitor = sys.monitoring
        previous = monitor.get_local_events(self.slot, code)
        monitor.set_local_events(self.slot, code, previous | event)
        if not previous:
            self.watch.callback(monitor.set_local_events, self.slot, code, 0)

    def _producer(self, code, offset):
        if get_ident() == self.thread and id(code) not in self.probes and (slots := self.recording.stores(code)):
            self.probes[id(code)] = slots
            self._enable(code, sys.monitoring.events.INSTRUCTION)

    def _stored(self, code, offset):
        slot = self.probes[id(code)].get(offset)
        if slot is None:
            return sys.monitoring.DISABLE
        if get_ident() == self.thread and self.active():
            self.recording.stored(code, sys._getframe(1).f_locals, slot)

    def _listen(self, event, callback):
        monitor = sys.monitoring
        monitor.register_callback(self.slot, event, callback)
        self.watch.callback(monitor.register_callback, self.slot, event, None)

    def _watch_stores(self, codes=()):
        monitor = sys.monitoring
        self._listen(monitor.events.PY_START, self._producer)
        self._listen(monitor.events.INSTRUCTION, self._stored)
        for code in codes:
            self._producer(code, 0)
        monitor.set_events(self.slot, monitor.events.PY_START)
        self.watch.callback(monitor.set_events, self.slot, 0)

    def _observe(self, body, *args, **kwargs):
        monitor = getattr(sys, 'monitoring', None)
        self.slot = slot = next((i for i in (4, 3) if monitor and monitor.get_tool(i) is None), None)
        with ExitStack() as self.watch:
            if slot is None:
                # Python 3.11 or both monitoring slots in use. Leave existing profilers alone.
                if sys.getprofile() is None:
                    self.watch.callback(sys.setprofile, None)
                    sys.setprofile(self._profile)
            else:
                monitor.use_tool_id(slot, 'ImGui drawing')
                self.watch.callback(monitor.free_tool_id, slot)

                events = monitor.events
                if self.finish:
                    self._listen(events.PY_RETURN, self._return)
                    self._enable(self.finish, events.PY_RETURN)
                if not isinstance(self.target, CodeType):
                    self._listen(events.CALL, self._before)
                    self._listen(events.C_RETURN, self._after)
                    for hit in self.wanted:
                        self._enable(hit.path[0][0], events.CALL)
                    if self.recording and not self.recording.watching:
                        self._watch_stores()
                    if self.target is None:
                        monitor.set_events(slot, events.CALL | monitor.get_events(slot))
                        self.watch.callback(monitor.set_events, slot, 0)
            return body(*args, **kwargs)
