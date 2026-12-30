"""The hit view owns Inspect. A drawing under the pointer takes precedence over the view background."""
import sys
from types import CodeType

import meltygui_imgui as imgui

from meltygui.core.rendering.drawing import Drawing, Hit
from meltygui.core.runtime import dispatch
from meltygui.core.styling import relative_style as styles
from meltygui.model.derivatives_model import _callers, _derivatives, _Scope
from meltygui.model.inspect_call_model import CallSite
from meltygui.model.inspect_literal_model import inspections
from meltygui.model.inspect_state_model import Selection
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
        self.recording = Recording()
        self.drawing = Drawing(imgui, point, self.show, self.active, self.underneath, self.recording, self.capture)
        self.pins = {}
        self.callers = self.path = ()
        self.sites, self.moved = [], set()
        self.front, self.back = Selection(self.sites), Selection(self.sites)
        self.paused = self.candidate = self.earlier = None
        inspections.add(self)

    def remember(self, view, caller):
        functions = self.drawing.functions
        functions[id(self.view_code)] = view
        parents = []
        for node in self.cache.stack:
            if node:
                parent = self.cache.records[node][2]
                code = dispatch.code(parent)
                parents.append(code)
                functions[id(code)] = parent
        sites = []
        self.callers = (*_callers(caller, self.recording.view, sites), *parents)
        if isinstance(self.drawing.target, Hit):
            for layer in (self.drawing.target, self.drawing.behind):
                if layer:
                    sites.extend((code, offset, None) for code, offset in layer.path)
            known = set()
            for code, offset, function in sites:
                function = function or functions.get(id(code))
                if (function and not code.co_filename.startswith('<') and (id(code), offset) not in known
                        and dispatch.code(function) is code):
                    self.sites.append(CallSite(function, code, offset))
                    known.add((id(code), offset))
        functions.clear()

    def refresh(self):
        # Check the entire chain before moving any of it.
        changes = [(site, *new) for site in self.sites if (new := site.current())]
        for site, code, offset in changes:
            if site.code is not code and id(code) not in self.moved:
                offsets = {s.offset: at for s, _, at in changes if s.code is site.code}
                self.remap(site.code, code, offsets)
                self.moved.add(id(code))
        for site, code, offset in changes:
            site.code, site.offset = code, offset
            site.read()

    def replace(self, previous, updated):
        """Keep the selected call and ordinal through a constant-only replacement."""
        if not any(c is previous for c in (*self.path, *self.callers)):
            return

        self.remap(previous, updated, {})
        for site in self.sites:
            if site.code is previous:
                site.literal(updated)

    def remap(self, previous, updated, offsets):
        def current(code):
            return updated if code is previous else code

        self.path = tuple(map(current, self.path))
        self.callers = tuple(map(current, self.callers))
        self.view_code = current(self.view_code)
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
        if isinstance(drawing.target, Hit):
            self.recording.site = drawing.target.path[0]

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
        self.front.clear()
        self.back.clear()
        self.paused = self.candidate = self.earlier = None
        self.drawing.functions.clear()
        self.sites.clear()
        self.recording.stop()

    def active(self):
        stack = self.cache.stack
        return (stack[-1] if stack else 0) == self.node

    def bind(self, name, caller):
        if self.moved:
            frame = caller
            while frame:
                for site in self.sites:
                    if (id(site.code) in self.moved and site.code is frame.f_code and site.offset == frame.f_lasti):
                        try:
                            _Scope(frame).verify_call()
                        except (LookupError, TypeError, ValueError):
                            self.drawing.rejected = True
                frame = frame.f_back
            self.moved.clear()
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
            self.earlier = self.bind(name, caller)
            if self.candidate is not None:
                rec.pause(keep_items=True)
        finally:
            rec.site, rec.parameters = previous

    def capture(self, name, caller):
        """Bind in the emitting helper. Publish only once the drawing is unambiguous."""
        if self.held is None:
            self.candidate = self.bind(name, caller)
            if not self.drawing.behind or self.earlier is not None:
                self.recording.pause(keep_items=self.drawing.verify)

    def show(self, name, caller, opening):
        if self.paused is not None:
            for site in self.sites:
                site.sites.file.tree.at()
            name = self.drawing.target.site[0]
        if self.held is None:
            fields = self.candidate if self.candidate is not None else self.bind(name, caller)
            self.recording.pause()
            if self.drawing.rejected:
                return False
            self.front.bind(fields, self.press)
            back = self.earlier
            if back is not None and self.drawing.matches.get(self.drawing.behind) == 1:
                self.back.bind(back, self.press)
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
        router = cache.imgui_input
        self.press = router.presses[0] if router.sample and router.sample[1][0] else None
        picking = self.drawing.target is None
        if picking:
            view = cache.records[self.node][2] if self.node else draw.__gui_definition__[0]
            self.pins.clear()
            self.view_code = dispatch.code(view)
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
            self.recording.arm(self.path)
        try:
            result = self.drawing.run(draw, *args, **kwargs)
        except BaseException:
            cache.inspect_drawing(self.node)
            raise
        finally:
            self.recording.pause()
            self.candidate = self.earlier = None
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
        if self.drawing.rejected:
            cache.inspect_drawing(self.node)
            return result
        if picking and target is not None:
            # From the next run on, record the selected call chain: its path here and the live callers above.
            self.path = (target,) if isinstance(target, CodeType) else tuple(code for code, _ in target.path)
            self.recording.view = self.path[-1]
            if self.drawing.behind:
                self.path += tuple(code for code, _ in self.drawing.behind.path)
            if not isinstance(target, CodeType):
                self.recording.site = target.path[0]
                self.recording.parameters = _parameters(target.site[0])
            # The straight-line caller plan can stop at a branch. Retained ancestors are known.
            self.remember(view, sys._getframe(1))
        if self.drawing.opening:
            if self.node:
                cache.wake_next(self.node)
            elif cache.request_frame:
                cache.request_frame()
        elif self.drawing.target is None:
            cache.inspect_drawing(self.node)
        return result
