"""A view declared by one window and drawn in another, on the same render thread."""
from weakref import WeakSet

from meltygui.core.rendering.gui_prototype import ABSENT
from meltygui.core.rendering.retained_gui_prototype import _SCALARS, _same
from meltygui.core.styling import relative_style


class ChildWindow:
    surface = None
    edit = None
    state = None
    resolved = None

    def __init__(self, cache, unique, title, view):
        self.cache = cache
        self.owner = cache.current if cache.stack else None
        self.key = f'child-{unique:x}'
        self.title = title
        self.view = view

    def declare(self, value, arguments):
        self.seen = True
        self.initial = arguments.pop('initial', None) or {}
        self.raise_requested = arguments.pop('open_requested', False)
        self.on_close = arguments.pop('on_close', None)
        extras = arguments.get('return_extras', False)
        arguments['key'] = self.key
        context = relative_style.NOW[0]
        if self.surface and not self.surface.closed:
            if (context is not self.context or not _same(value, self.value)
                    or self.arguments.keys() != arguments.keys()
                    or any(not _same(v, self.arguments[k]) for k, v in arguments.items())):
                self.surface.request_frame()
            self.surface.on_close = self.on_close
        self.context, self.value, self.arguments = context, value, arguments
        if value is not ABSENT:
            self.resolved = None
        if self.edit is not None:
            edit, self.edit = self.edit, None
            # Ask for the caller's accepted value before the next input reaches the child.
            if self.owner is None:
                self.cache.request_frame()
            else:
                self.cache.wake_next(self.owner)
        else:
            edit = False, self.resolved if value is ABSENT else value
        return (*edit, self.state) if extras else edit

    def retired(self):
        # A cached caller that skipped this frame still owns its windows.
        if self.owner is None:
            return not self.seen
        return self.owner not in self.cache.records or (
            not self.seen and self.cache.executor.ran_since(self.owner, self.last_run))

    def sync(self):
        from meltygui.core.windowing.surface import Surface, root_surface_state
        self.seen = False
        self.last_run = self.cache.executor.runs
        if self.surface is None or (self.surface.closed and self.raise_requested):
            state = root_surface_state(Surface.session, self.key) if Surface.session else None
            self.surface = Surface(self.title, self.draw, state=state, on_close=self.on_close,
                                   width=self.initial.get('width', 640), height=self.initial.get('height', 480))
            self.surface.request_frame()
        elif self.raise_requested and not self.surface.closed:
            self.surface.raise_window()
        self.raise_requested = False

    def call(self, window, arguments):
        if not window.cache.windows:
            # Only windows in the same tree share edits. Closing one must not keep it alive.
            window.cache.windows = self.cache.windows = self.cache.windows or WeakSet([self.cache])
            self.cache.windows.add(window.cache)
        # The caller already applied its style table to this call.
        previous = relative_style.NOW[0]
        relative_style.switch(self.context)
        try:
            return window.call(self.view, self.value, arguments)
        finally:
            relative_style.switch(previous)

    def draw(self, surface):
        from meltygui.core.rendering.gui_window_prototype import draw_gui_surface
        result = draw_gui_surface(surface, self.view, self.arguments, self)
        changed, value = result[:2]
        self.state = result[2] if len(result) > 2 else None
        resolved = self.value is ABSENT and not _same(value, self.resolved)
        if resolved:
            self.resolved = value
        if changed:
            self.edit = True, value
            if not surface._gui_prototype.hosted and value is self.value and type(value) not in _SCALARS:
                surface._gui_prototype.cache._invalidate_windows(value)
        if changed or resolved:
            if self.owner is None:
                self.cache.request_frame()
            else:
                self.cache.wake(self.owner)

    def close(self):
        if self.surface:
            self.surface.closed = True
