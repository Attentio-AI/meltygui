"""The host of an `@os_window` @gui root: one retained graph and native runtime per OS surface."""
from meltygui.core.input import context_menu
from meltygui.core.styling import relative_style
from meltygui.core.rendering.gui_prototype import _bind_native, _new_native, _window, _renderer_name, ABSENT
from meltygui.core.rendering.retained_gui_prototype import RetainedGui, _SCALARS


def _render_error(func, error, name=''):
    """Called by the native renderer while the failing view can still draw."""
    window = _window.get()
    if window is None or not window.cache.graphics:
        return False
    import traceback
    from meltygui.view.common.error_view import show_error
    message = ''.join(traceback.format_exception_only(error)).strip()
    if window.cache.reporting:
        # Do not declare another error window if drawing the diagnostic itself failed.
        traceback.print_exception(error)
        return True
    window.cache.reporting = True
    try:
        show_error(f'{func.__name__}  {message}', window.cache, name)
    finally:
        window.cache.reporting = False
    return True


class _GuiWindow:
    def __init__(self, *, graphics=True, state_registry=None):
        self.cache = RetainedGui(graphics=graphics, state_registry=state_registry)
        self.cache.auto_layout = True
        self.native = _new_native(graphics=graphics, identities=self.cache.identities)
        self.bindings = {}
        self.closed = False
        self.links = None
        self.input_backend = None
        # The size the host gave the last frame: a different one is a window resize (`draw`).
        self.size = None
        # Whether the root `draw` was last given is a view of the graph (not `use_cache=False`).
        self.hosted = True
        self.children = {}

    def child(self, view, value, arguments):
        from meltygui.core.rendering.gui_child_window import ChildWindow
        func, options = view.__gui_definition__
        ids = self.cache.identities
        renderer = ids.renderer(_renderer_name(func, options.get('state_id')))
        key = arguments.pop('key', ABSENT)
        name = arguments.get('name')
        unique = ids.resolve(renderer, None if key is ABSENT else key, name, key is not ABSENT)
        child = self.children.get(unique)
        if child is None:
            child = ChildWindow(self.cache, unique, name or view.__name__)
            self.children[unique] = child
        return child.declare(view, value, arguments)

    def sync_children(self):
        # Creating a surface switches GL and ImGui contexts. Finish the caller's frame first.
        for unique, child in tuple(self.children.items()):
            if child.retired():
                child.close()
                del self.children[unique]
            else:
                child.sync()

    def solve_native(self, adapter):
        from meltygui.core.rendering.gui_native_collision import NativeCollision
        geometry=self.cache.geometry
        if geometry.native is None:geometry.native=NativeCollision(geometry)
        geometry.native.hosted=self.hosted
        geometry.native.begin(adapter)

    def call(self, view, input_value, kwargs, more=()):
        if self.closed:
            raise RuntimeError('GUI window is closed')
        if view not in self.bindings:
            func, options = view.__gui_definition__
            options = dict(options)
            cached = options.pop('use_cache', True)
            options.pop('live', None)
            self.bindings[view] = (self.cache.gui(func, **options) if cached
                                   else _bind_native(self.native, func, **options))
        return self.bindings[view](input_value, *more, **kwargs)

    def title_bar(self):
        """The window's title bar is the window's, not the app's: the root view and everything it
        declares live in the space under it. There (0, 0) is the first pixel below the bar and the
        root's `height` is what is left, so no view adds the bar's height to a position or takes it
        off a size. Without a bar (the OS draws the frame) the space starts at the window's top.
        A Melty window does the same for its own title through `content_offset`.
        Lever: the bar's height, `titlebar.top_inset`, which the surface publishes in `Melty.root_fill`."""
        from meltygui.core.melty import Melty
        top = Melty.root_fill[2] if Melty.root_fill is not None else 0.
        self.cache.origin = (0., top)
        self.cache.geometry.inset = top

    def draw(self, surface, view, view_kwargs, *, child=None):
        import meltygui_imgui as imgui
        from meltygui.core.melty import Melty
        if self.closed:
            raise RuntimeError('GUI window is closed')
        width, height = (Melty.root_fill[:2] if Melty.root_fill is not None
                         else imgui.get_content_region_available())
        arguments = dict(view_kwargs)
        # Only startup roots use 'value' as a host option. A child already bound its arguments.
        value = child.value if child else arguments.pop('value', ABSENT)
        arguments.setdefault('width', width)
        arguments.setdefault('height', height)
        self.cache.request_frame = surface.request_frame
        self.title_bar()
        if self.cache.graphics and self.input_backend is None:
            self.input_backend = surface.impl
            # The host's colour pipeline (hdr_color.py): without it a packed
            # colour's 7 bit alpha reads as more than half opaque.
            self.cache.melty_colors()
            self.input_backend.gui_character_callback = self.cache.imgui_input.character
        token = _window.set(self)
        from meltygui.core.runtime.app import _state
        func, options = view.__gui_definition__
        self.hosted = options.get('use_cache', True)
        if child:
            self.cache._join_window(child.cache, value, arguments, self.hosted)
        scope = (_state['app_id'], _renderer_name(func, options.get('state_id')))
        router = self.cache.imgui_input
        if router.root is None:
            # An immediate root is no view of the graph: the router adds its context menu by name.
            # (A cached root is found like any view: '' names no menu.)
            router.root = '' if options.get('use_cache', True) else _renderer_name(func)
            session = _state.get('session')
            if session and 'links/' + str(scope[1]) in session.app_state:
                from meltygui.core.styling.links import Links
                self.links = Links(scope)
        self.native.begin_frame(scope=scope, width=width, cache=self.cache)
        try:
            if self.cache.inputs or self.cache.focus.stack:
                # The frame's ordered key presses and repeats, for the views with an Event and open popups (Escape).
                self.cache.imgui_input.keys.extend(Melty.frame_key_events)
            resizing, self.size = self.size not in (None, (width, height)), (width, height)
            if not self.cache.process_host_input(
                    drag_position=(self.input_backend.drag_mouse_pos
                                   if self.input_backend is not None else None), resizing=resizing):
                self.cache.flush()
            if self.cache.geometry.native is not None:
                pairs=self.cache.geometry.native.pairs
                axes=self.cache.geometry.axes
                width=axes[0].position(pairs[0][1])-axes[0].position(pairs[0][0])
                height=axes[1].position(pairs[1][1])-axes[1].position(pairs[1][0])
                top=Melty.root_fill[2] if Melty.root_fill is not None else 0.
                # The root is never under 1x1, however small the compositor makes the window.
                arguments['width'],arguments['height']=max(1.,width),max(1.,height-top)
            with self.cache.frame(child.context if child else relative_style.ROOT):
                # Style selectors already ran at the child call site.
                result = self.call(view, value, arguments) if child else view(value, **arguments)
                if not self.hosted and result[0] and result[1] is value and type(value) not in _SCALARS:
                    self.cache.invalidate(value)
                settings = getattr(surface, 'settings', None)
                settings_changed = settings is not None and settings.draw(arguments['width'])
                if self.cache.imgui_input.menu is not None:
                    # The menu of an immediate root is no view's popup: the surface declares it.
                    context_menu.show(self.cache, 0)
            self.cache.flush()
            if self.cache.graphics:
                # Resolve ownership from this frame's actual ImGui items,
                # after all dirty views ran, rather than from cache bounds.
                self.cache.register_host_pointer(Melty.event_handler, imgui.get_mouse_pos())
            self.cache.present(self.cache.origin)
            if (self.links or self.cache.link_panes or self.cache.link_paths
                    or self.cache.levels.links or Melty.frame_key_events):
                if self.links is None:
                    from meltygui.core.styling.links import Links
                    self.links = Links(scope)
                self.links.paint(self.cache, Melty.frame_key_events)
            # Settings edit their dict after the root has already drawn this frame.
            if settings_changed and not self.cache.invalidate(view):
                surface.request_frame()
            if view.__gui_definition__[1].get('live', False):
                surface.request_frame()
            return result
        except Exception as error:
            # Declaration, layout and replay can fail outside any view body.
            if not _render_error(func, error):
                raise
            return False, None if value is ABSENT else value
        finally:
            self.native.end_frame()
            _window.reset(token)

    def prepare_save(self):
        self.cache.prepare_save()

    def close(self):
        if not self.closed:
            if self.input_backend is not None:
                self.input_backend.gui_character_callback = None
                self.input_backend = None
            for child in self.children.values():
                child.close()
            self.children.clear()
            if self.links:
                self.links.close()
            self.cache.close()
            self.cache.request_frame = None
            self.native.clear()
            # Dropped here, on the owning thread: a window kept past close() by a cycle of its owner's is
            # freed by whichever thread collects, and the runtime may not be dropped on another one.
            self.native = None
            self.bindings.clear()
            self.closed = True


def draw_gui_surface(surface, view, view_kwargs, *, child=None):
    if getattr(surface, '_gui_prototype', None) is None:
        surface._gui_prototype = _GuiWindow(
            state_registry=surface.session.draw_state_registry if surface.session is not None else None)
    return surface._gui_prototype.draw(surface, view, view_kwargs, child=child)
