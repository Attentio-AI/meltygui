"""The hit view owns Inspect. A drawing under the pointer takes precedence over the view background."""
import sys
from functools import lru_cache

import meltygui_imgui as imgui

from meltygui.core.rendering.drawing import Drawing, Hit
from meltygui.core.runtime import dispatch
from meltygui.core.styling import relative_style as styles
from meltygui.model.derivatives_model import _callers, _derivatives, _Scope
from meltygui.model.inspect_call_model import CallSite
from meltygui.model.inspect_literal_model import inspections
from meltygui.model.inspect_state_model import annotate
from meltygui.model.origin_model import Recording
from meltygui.model.selection_model import Selection
from meltygui.view.common.inspect_view import _opening, _popup


@lru_cache(maxsize=128)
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
        self.recording = Recording()
        self.drawing = Drawing(imgui, point, self.show, self.active, self.recording, self.bind)
        self.pins = {}
        self.callers = ()
        self.sites, self.moved = [], set()
        self.front, self.back = Selection(self.sites, self.request), Selection(self.sites, self.request)
        self.publishing = False
        self.paused = None
        inspections.add(self)

    def request(self):
        """A control running independently has an edit. Ask for the next real execution."""
        if self.publishing or self.cache.since is None:
            return False
        if self.node:
            self.cache.invalidate_node(self.node)
        elif self.cache.request_frame:
            self.cache.request_frame()
        return True

    def gesture(self, press):
        for selection in (self.front, self.back):
            if released := selection.gesture(press):
                self.cache.invalidate(released)
                if self.front.current and self.front.current._stack:
                    self.cache.invalidate(self.front.current._stack)
    def remember(self, view, caller):
        functions, self.drawing.functions = self.drawing.functions, {}
        functions[id(self.recording.view)] = view
        parents = [self.cache.records[n][2] for n in self.cache.stack if n]
        sites = []
        self.callers = (*_callers(caller, self.recording.view, sites), *map(dispatch.code, parents))
        hits = self.drawing.hits()
        if not hits:
            return
        functions.update((id(dispatch.code(parent)), parent) for parent in parents)
        known = set()
        for hit in hits:
            sites.extend((code, offset, None) for code, offset in hit.path)
        for code, offset, function in sites:
            function = function or functions.get(id(code))
            if (function and not code.co_filename.startswith('<') and (id(code), offset) not in known
                    and dispatch.code(function) is code):
                self.sites.append(CallSite(function, code, offset))
                known.add((id(code), offset))

    def refresh(self):
        # Check the entire chain before moving any of it.
        changes = [(site, *new) for site in self.sites if (new := site.current())]
        moves = {}
        for site, code, offset in changes:
            if site.code is not code:
                offsets = moves.setdefault(id(site.code), (site.code, code, {}))[2]
                offsets[site.offset] = offset
                self.moved.add((id(code), offset))
            site.code, site.offset = code, offset
            site.read()
        for move in moves.values():
            self.remap(*move)

    def replace(self, previous, updated):
        """Keep the selected call and ordinal through a constant-only replacement."""
        self.remap(previous, updated, {})
        for site in self.sites:
            if site.code is previous:
                site.literal(updated)

    def remap(self, previous, updated, offsets):
        def current(code):
            return updated if code is previous else code

        self.callers = tuple(map(current, self.callers))
        self.recording.view = current(self.recording.view)
        drawing = self.drawing
        for attr in ('target', 'behind'):
            target = getattr(drawing, attr)
            if isinstance(target, Hit):
                path = tuple((current(code), offsets.get(offset, offset) if code is previous else offset)
                             for code, offset in target.path)
                setattr(drawing, attr, target._replace(site=(target.site[0], path)))
            else:
                setattr(drawing, attr, current(target))

    last_style = None
    exits = 0

    def style_exit(self, frame):
        """An empty-space pick uses the last block in the selected view. Drawings win."""
        drawing = self.drawing
        if drawing.target is None:
            if frame.f_code is self.recording.view:
                self.last_style = frame.f_lasti
                self.exits += 1
        elif drawing.target is frame.f_code and not drawing.visible:
            self.remaining -= 1
            if self.remaining == 0 and self.last_style == frame.f_lasti:
                drawing._show('style', frame)

    def close(self):
        inspections.discard(self)
        self.front.request = self.back.request = None
        self.front.clear()
        self.back.clear()
        self.paused = None
        self.drawing.functions.clear()
        self.sites.clear()
        self.recording.stop()

    def active(self):
        stack = self.cache.stack
        return (stack[-1] if stack else 0) == self.node

    def bind(self, hit, caller):
        if self.held is not None:
            return self.held
        frame = caller
        while self.moved and frame:
            if (id(frame.f_code), frame.f_lasti) in self.moved:
                self.moved.remove((id(frame.f_code), frame.f_lasti))
                try:
                    _Scope(frame).verify_call()
                except (LookupError, TypeError, ValueError):
                    self.drawing.rejected = True
            frame = frame.f_back
        recording = self.recording
        name = hit.site[0] if isinstance(hit, Hit) else ''
        previous = recording.site
        if name:
            recording.site, recording.parameters = hit.path[0], _parameters(name)
        recording.drawing = name
        paint = self.drawing.paint
        if not recording.drawing and self.node:
            paint = imgui.core._ground_paint()
        if styles.NOW[0].lettered and ('text' in name or name in ('button', 'label_text', 'selectable')):
            paint = {**(paint or {}), **imgui.core._font_paint()}
        recording.paint = paint
        try:
            return _derivatives(caller)
        finally:
            recording.site = previous
            recording.drawing = recording.paint = None

    def show(self, name, caller, opening):
        self.publishing = self.held is None
        try:
            return self.publish(name, caller, opening)
        finally:
            self.publishing = False

    def publish(self, name, caller, opening):
        if opening:
            # The unclaimed right press gave raw ImGui focus to the hit rectangle.
            # Only a real active widget needs a subsequent outside click to blur.
            router = self.cache.imgui_input
            if router.focus == self.node and self.node not in router.active:
                router.focus = None
        if self.paused is not None:
            for site in self.sites:
                site.sites.file.tree.at()
            name = self.drawing.target.site[0]
        if self.held is None:
            fields = self.drawing.matches.get(self.drawing.target)
            if fields is None:
                fields = self.bind(self.drawing.target, caller)
            self.recording.pause()
            if self.drawing.rejected:
                return False
            annotate(fields)
            self.front.bind(fields)
            back = self.drawing.matches.get(self.drawing.behind)
            if back is not None:
                annotate(back)
                self.back.bind(back)
                if fields._stack and back._stack:
                    fields._stack.add('behind', back._stack, 'Behind')
            else:
                self.back.clear()
        else:
            fields = self.held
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

    def wait_for_source(self, draw, *args, **kwargs):
        self.recording.pause()
        if self.paused is None:
            self.paused = self.front.current
            self.front.clear()
            self.back.clear()
        if self.paused is None:
            return draw(*args, **kwargs)
        view = self.cache.records[self.node][2] if self.node else draw.__gui_definition__[0]
        pending = Drawing(imgui, self.drawing.point, self.show, self.active)
        pending.target = dispatch.code(view)
        self.held = self.paused
        try:
            return pending.run(draw, *args, **kwargs)
        finally:
            self.held = None

    def run(self, draw, *args, **kwargs):
        cache = self.cache
        picking = self.recording.picking = self.drawing.target is None
        if picking:
            view = cache.records[self.node][2] if self.node else draw.__gui_definition__[0]
            self.pins.clear()
            self.recording.view = dispatch.code(view)
            self.recording.site = None
            self.recording.arm((self.recording.view,))
            self.exits = 0
        elif self.sites:
            try:
                self.refresh()
                self.paused = None
            except LookupError:
                return self.wait_for_source(draw, *args, **kwargs)
            except (ValueError, TypeError):
                cache.inspect_drawing(self.node)
                return draw(*args, **kwargs)
        self.remaining = self.exits
        if not picking and self.held is None:
            self.front.current = self.back.current = None
            target = self.drawing.target
            if isinstance(target, Hit):
                self.recording.site = target.path[0]
                self.recording.arm(code for hit in self.drawing.hits() for code, _ in hit.path)
            else:
                self.recording.arm((target,))
        try:
            result = self.drawing.run(draw, *args, **kwargs)
        except BaseException:
            cache.inspect_drawing(self.node)
            raise
        finally:
            self.recording.pause()
        if picking and self.drawing.target is None:
            # The router already hit this view. Its own bounds sit behind every drawing in it.
            scope = cache.captures.get(self.node)
            context = getattr(scope, 'context', None)
            if context is not None:
                self.drawing.layers = context.layers
            self.drawing.target = self.recording.view
            self.drawing.ordinal = -1
            self.drawing.opening = True
        if self.drawing.rejected or self.drawing.target is None:
            cache.inspect_drawing(self.node)
        elif picking:
            self.remember(view, sys._getframe(1))
            if self.node:
                cache.wake_next(self.node)
            elif cache.request_frame:
                cache.request_frame()
        return result
