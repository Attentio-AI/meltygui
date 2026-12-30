"""Pick the geometry emitted by a Python ImGui call inside one window."""
import sys
from contextlib import ExitStack
from ctypes import c_float, c_uint16, c_uint32
from dis import get_instructions, opmap
from functools import lru_cache
from threading import get_ident
from types import BuiltinFunctionType, CodeType, MethodDescriptorType
from typing import NamedTuple

from meltygui.core.rendering._gui_native import Identities, _active_views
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


@lru_cache(maxsize=512)
def _loop_keys(code, offset):
    """Names bound by the enclosing loops. Keep data keys, never coordinates or indices."""
    instructions = list(get_instructions(code))
    keys = []
    ordered = False
    for i, op in enumerate(instructions):
        if op.opname != 'FOR_ITER' or not op.offset < offset < op.argval:
            continue
        for item in reversed(instructions[:i]):
            if item.opname.startswith('STORE_') or item.opname == 'FOR_ITER':
                break
            if item.opname in ('LOAD_GLOBAL', 'LOAD_DEREF', 'LOAD_NAME') and item.argval in ('sorted', 'reversed'):
                ordered = True
        for item in instructions[i+1:]:
            if item.opname.startswith('UNPACK_'):
                continue
            if item.opname not in ('STORE_FAST', 'STORE_DEREF'):
                break
            keys.append(item.argval)
    return (keys, ordered) if keys else None


class Hit(NamedTuple):
    """A paint site within one live view. Only anonymous items consume ordinals."""
    site: tuple
    owner: object
    key: tuple | None
    order: tuple

    @property
    def path(self):
        return self.site[1]

    def same_site(self, name, path, owner):
        return (self.owner is owner and self.site[0] == name and len(self.path) == len(path)
                and all(a is b and x == y for (a, x), (b, y) in zip(self.path, path)))


def _identity(loops, objects):
    """Recover a producer's item first. For an ambiguous sort even the old ordinal is unsafe."""
    parts, anonymous = [], []
    for i, frame, (names, ordered) in loops:
        values = frame.f_locals
        row = None
        shared = False
        for name in names:
            value = values.get(name)
            if objects and (found := objects.get(id(value))) and found[2] is not None:
                if found[2] is False:
                    shared = True
                elif row and row != found[2]:
                    return None, ()
                else:
                    row = found[2]
                continue
            if type(value) is dict:
                tag = value.get('id', value.get('key', value))
                if Identities.is_key(tag):
                    parts.append((i, name, tag))
                else:
                    anonymous.append(id(value))
            elif type(value) is str or name in ('key', 'id', 'name') and Identities.is_key(value):
                parts.append((i, name, value))
            elif type(value) not in (int, float, tuple, bool, type(None)):
                anonymous.append(id(value))
        if row:
            parts.append((i, 'store', row))
        elif (shared or ordered) and not parts:
            return None, ()
    return tuple(parts), tuple(anonymous)


class Drawing:
    """Observe only the pick and the selected draw. Keep Python frames within this pass."""

    def __init__(self, ui, point, popup, active=None, underneath=None, recording=None, capture=None):
        self.underneath, self.recording, self.capture = underneath, recording, capture
        self.behind = None
        self.verify = self.rejected = False
        self.functions = {}
        self.ui, self.point, self.popup = ui, point, popup
        self.begin_paint = getattr(getattr(ui, 'core', None), '_begin_paint', None)
        self.paint = None
        self.active = active
        self.layers = ()
        self.target = None
        self.opening = False

    def _before(self, code, offset, fn, first):
        if self.site is not None and (code, offset) not in self.sites:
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
        if self.site is not None and self.verify:
            # Reject other keyed rows before opening a paint capture.
            if not self._path(sys._getframe(1)):
                return
            self.evidence = _identity(self.loops, self.recording and self.recording.objects)
            key = self.evidence[0]
            if key != self.target.key and (self.behind is None or key != self.behind.key):
                return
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
        if self.site is not None and self.begin_paint and not self.visible and (
                self.remaining == 0 or self.verify or self.behind is not None):
            self.paint_start = self.begin_paint()

    def _path(self, caller):
        if caller is self.checked and self.route and self.route[0][1] == caller.f_lasti:
            return self.route
        frame, path, loops = caller, [], []
        while frame is not None and frame.f_code is not Drawing._observe.__code__:
            code, offset = frame.f_code, frame.f_lasti
            if self.underneath and (names := _loop_keys(code, offset)):
                loops.append((len(path), frame, names))
            path.append((code, offset))
            outer, _, function = dispatch.forwarded(frame.f_back, code)
            if self.recording and self.target is None and id(code) not in self.functions:
                body = function or dispatch.body(frame.f_globals.get(code.co_name))
                if body and dispatch.code(body) is code:
                    self.functions[id(code)] = body
            frame = outer
        self.loops, self.checked = loops, caller
        self.route = tuple(path) if frame is not None else None
        self.owner = None
        if self.route and self.underneath:
            views = _active_views()
            if views:
                self.owner = views[-1][1]
        return self.route

    def _order(self, site, key, witness):
        """Count anonymous uses once per drawing, even when both layers use the same loop."""
        index = site, id(self.owner)
        n = self.counts.get(index, 0)
        if not key:
            self.counts[index] = n + 1
        return n, witness

    def _follow(self, caller, name):
        route = self._path(caller)
        if not route:
            return
        key, witness = self.evidence if self.site is not None and self.verify else _identity(self.loops, None)
        order = None if key else self._order((name, route), key, witness)
        for hit in (self.behind, self.target):
            if not hit or hit.key != key or not hit.same_site(name, route, self.owner):
                continue
            if not key:
                if hit is self.target:
                    self.remaining -= 1
                if order != hit.order:
                    continue
            self.matches[hit] = self.matches.get(hit, 0) + 1
            if self.matches[hit] != 1:
                continue
            if hit is self.behind:
                self.underneath(name, caller, route[0])
            elif self.verify:
                # Bind now, while the helper is live. Only the view's return rules
                # out a later duplicate and completes the layer behind the hit.
                self.capture(name, caller)
            else:
                self._show(name, caller)
            return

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
        item, witness = _identity(self.loops, self.recording and self.recording.objects)
        key = Hit(site, self.owner, item, self._order(site, item, witness))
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

    def run(self, body, *args, **kwargs):
        self.start = self.draw = None
        self.paint_start, self.paint = 0, None
        self.site = self.checked = self.receiver = None
        self.remaining = self.target.order[0] if isinstance(self.target, Hit) else 0
        self.spans, self.counts, self.items = [], {}, None
        self.contexts, self.matches, self.probes = {}, {}, {}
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
            elif not self.visible or self.rejected:
                self.target = None
            return result
        finally:
            if self.paint_start:
                self.ui.core._end_paint(self.paint_start)
            self.paint = None
            self.contexts = self.checked = self.receiver = self.called = self.draw = None
            self.spans = self.counts = self.items = None
            self.loops = self.owner = self.probes = None

    def select(self):
        layers = []
        for hit in (self.target, self.behind):
            if not hit:
                continue
            if context := self.contexts.get(hit):
                layers.extend(context.layers)
            if hit.key:
                self.verify = True
                if not any(other is not hit and other.key == hit.key and
                           other.same_site(*hit.site, hit.owner) for _, _, other in self.spans):
                    continue
            elif hit.key is not None:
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
        elif self.matches.get(self.target) == 1:
            self._show(self.target.site[0], frame or sys._getframe(1))

    def _profile(self, frame, event, fn):
        if isinstance(self.target, CodeType):
            if event == 'return' and frame.f_code is self.target:
                self._return(frame.f_code, frame.f_lasti, fn, frame)
        elif event == 'return' and self.verify and self.recording and frame.f_code is self.recording.view:
            self._return(frame.f_code, frame.f_lasti, None, frame)
        elif event == 'c_call':
            self._before(None, None, fn, None)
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
        if (get_ident() != self.thread or id(code) in self.probes
                or opmap['STORE_SUBSCR'] not in code.co_code[::2]):
            return
        from meltygui.model.origin_model import stores
        self.probes[id(code)] = stores(code)
        if self.probes[id(code)]:
            self._enable(code, sys.monitoring.events.INSTRUCTION)

    def _stored(self, code, offset):
        slot = self.probes[id(code)].get(offset)
        if slot is None:
            return sys.monitoring.DISABLE
        if get_ident() == self.thread and self.active():
            self.recording.stored(code, sys._getframe(1).f_locals, slot)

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
                self.slot = slot
                monitor.use_tool_id(slot, 'ImGui drawing')
                self.watch.callback(monitor.free_tool_id, slot)

                def listen(event, callback):
                    monitor.register_callback(slot, event, callback)
                    self.watch.callback(monitor.register_callback, slot, event, None)

                if isinstance(self.target, CodeType):
                    listen(monitor.events.PY_RETURN, self._return)
                    self._enable(self.target, monitor.events.PY_RETURN)
                else:
                    listen(monitor.events.CALL, self._before)
                    listen(monitor.events.C_RETURN, self._after)
                    if self.recording and (self.target is None or not self.recording.watching):
                        listen(monitor.events.PY_START, self._producer)
                        listen(monitor.events.INSTRUCTION, self._stored)
                        monitor.set_events(slot, monitor.events.PY_START)
                        self.watch.callback(monitor.set_events, slot, 0)
                    if self.target is None:
                        monitor.set_events(slot, monitor.events.CALL | monitor.get_events(slot))
                        self.watch.callback(monitor.set_events, slot, 0)
                    else:
                        leaf, self.site = self.target.path[0]
                        self.sites = {(leaf, self.site)}
                        if self.behind:
                            self.sites.add(self.behind.path[0])
                        for code in {code for code, _ in self.sites}:
                            self._enable(code, monitor.events.CALL)
                        if self.verify and self.recording:
                            listen(monitor.events.PY_RETURN, self._return)
                            self._enable(self.recording.view, monitor.events.PY_RETURN)
            return body(*args, **kwargs)
