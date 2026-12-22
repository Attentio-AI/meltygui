"""A view declared by one window and drawn in another, on the same render thread."""
from meltygui.core.rendering.gui_prototype import ABSENT
from meltygui.core.rendering.retained_gui_prototype import _same, _SCALARS
from meltygui.core.styling import relative_style


class ChildWindow:
    surface = None
    edit = None
    state = None
    resolved = None     # the value its view last drew with: what a caller that passes none reads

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
        # What the window's root is called with beside its arguments (_GuiWindow.draw): the value,
        # which is no argument (a parameter may be named `value`), and the styles around this call.
        call = value, relative_style.NOW[0]
        if self.surface and not self.surface.closed:
            if (call[1] is not self.call[1] or not _same(value, self.call[0])
                    or self.arguments.keys() != arguments.keys()
                    or any(not _same(v, self.arguments[k]) for k, v in arguments.items())):
                self.surface.request_frame()
        self.call, self.arguments = call, arguments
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
        result = draw_gui_surface(surface, self.view, self.arguments, self.call)
        changed, value = result[:2]
        self.state = result[2] if len(result) > 2 else None
        passed = self.call[0]
        if changed:
            self.edit = True, value
            window = surface._gui_prototype
            if value is passed and type(value) not in _SCALARS and not window.hosted:
                # An immediate root edited its value in place (a cached one told them as it ran: `_propagate`).
                window.cache.elsewhere(value)
        # The caller runs again for an edit, and for another value where it passes none and reads this one.
        if changed or (passed is ABSENT and not _same(value, self.resolved)):
            if self.owner is None:
                self.cache.request_frame()
            else:
                self.cache.wake(self.owner)
        self.resolved = value

    def closing(self, surface):
        """The desktop asks to close the window: the call's `on_close` answers (False keeps it open),
        and the caller runs again, where it can leave the call out."""
        answer = self.on_close(surface) if self.on_close is not None else None
        if self.owner is None:
            self.cache.request_frame()
        else:
            self.cache.wake(self.owner)
        return answer
    def close(self):
        if self.surface:
            self.surface.closed = True
