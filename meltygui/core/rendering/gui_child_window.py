"""A view declared by one window and drawn in another, on the same render thread."""
from weakref import WeakSet

from meltygui.core.rendering.gui_prototype import ABSENT
from meltygui.core.rendering.retained_gui_prototype import _same, _SCALARS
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
            if (self.context is not context or not _same(self.value, value)
                    or self.arguments.keys() != arguments.keys()
                    or any(not _same(v, self.arguments[k]) for k, v in arguments.items())):
                self.surface.request_frame()
            self.surface.on_close = self.on_close
        self.value, self.arguments, self.context = value, arguments, context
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

    def connect(self, cache):
        # Only surfaces descending from the same caller share model edits.
        if self.cache._windows is None:
            self.cache._windows = WeakSet((self.cache,))
        cache._windows = self.cache._windows
        cache._windows.add(cache)

    def invoke(self, window, arguments):
        # The host resets styles at frame start. Restore the call site only around the view.
        before = relative_style.NOW[0]
        context = self.context
        for layer in before.layers:  # An immediate root can have its own decorator.
            context = context.enter(layer)
        relative_style.switch(context)
        try:
            # The public wrapper already matched this call against the caller's style table.
            return window.call(self.view, self.value, arguments)
        finally:
            relative_style.switch(before)

    def draw(self, surface):
        from meltygui.core.rendering.gui_window_prototype import draw_gui_surface
        result = draw_gui_surface(surface, self.view, self.arguments, child=self)
        changed, value = result[:2]
        self.state = result[2] if len(result) > 2 else None
        resolved = self.value is ABSENT and not _same(self.resolved, value)
        if self.value is ABSENT:
            self.resolved = value
        if changed:
            self.edit = True, value
            # Immediate roots have no graph node to propagate their own edits.
            window = surface._gui_prototype
            if not window.hosted and value is self.value and type(value) not in _SCALARS:
                window.cache._share_edit(value)
        if changed or resolved:
            if self.owner is None:
                self.cache.request_frame()
            else:
                self.cache.wake(self.owner)

    def close(self):
        if self.surface:
            self.surface.closed = True
