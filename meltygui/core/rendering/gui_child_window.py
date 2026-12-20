"""A view declared by one window and drawn in another, on the same render thread."""
from meltygui.core.rendering.gui_prototype import ABSENT
from meltygui.core.rendering.retained_gui_prototype import _same
from meltygui.core.styling import relative_style


class ChildWindow:
    surface = None
    edit = None
    resolved = None
    state = None
    view = None         # what draws it: the view called, or the one a style swapped in under its identity

    def __init__(self, cache, unique, title):
        self.cache = cache
        self.owner = cache.current if cache.stack else None
        self.key = f'child-{unique:x}'
        self.title = title

    def declare(self, view, value, arguments):
        self.seen = True
        self.initial = arguments.pop('initial', None) or {}
        self.raise_requested = arguments.pop('open_requested', False)
        self.on_close = arguments.pop('on_close', None)
        extras = arguments.get('return_extras', False)
        arguments['key'] = self.key
        context = relative_style.NOW[0]
        if self.surface and not self.surface.closed and (
                view is not self.view or context is not self.context or not _same(value, self.value)
                or self.arguments.keys() != arguments.keys()
                or any(not _same(v, self.arguments[k]) for k, v in arguments.items())):
            self.surface.request_frame()
        self.view, self.context, self.value, self.arguments = view, context, value, arguments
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
            self.surface = Surface(self.title, self.draw, state=state, on_close=self.closing,
                                   width=self.initial.get('width', 640), height=self.initial.get('height', 480))
            self.surface.request_frame()
        elif self.raise_requested and not self.surface.closed:
            self.surface.raise_window()
        self.raise_requested = False

    def draw(self, surface):
        from meltygui.core.rendering.gui_window_prototype import draw_gui_surface
        result = draw_gui_surface(surface, self.view, self.arguments, child=self)
        changed, value = result[:2]
        self.state = result[2] if len(result) > 2 else None
        if changed:
            self.edit = True, value
        elif self.value is not ABSENT or _same(value, self.resolved):
            return
        if self.value is ABSENT:
            self.resolved = value
        self.wake()

    def closing(self, surface):
        answer = self.on_close(surface) if self.on_close is not None else None
        self.wake()
        return answer

    def wake(self):
        if self.owner is None:
            self.cache.request_frame()
        else:
            self.cache.wake(self.owner)

    def close(self):
        if self.surface:
            self.surface.closed = True
