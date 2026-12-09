"""OS-window surfaces: one meltygui frame per GLFW window (app.py's @glfw_window).

A Surface owns everything that belongs to ONE OS window: the GLFW window and
its GL context (all surfaces share one GL share group, rooted at app.py's
hidden owner window), an imgui context sharing the owner's font atlas, the
SplitOverlayRenderer, the GLFW-callback input backend and its InputHandler,
the tile cache (FBO-bound), the fp16 scene target, and the frameless-window
chrome state (titlebar.py, os_frame.py).

meltygui was written for one window: that per-window state lives in `Melty`
class attributes and in module globals of titlebar / os_frame / scene_target
/ wayland_move / wayland_color / mouse_cursor. Surfaces render strictly one
after another, so instead of threading a window through thousands of call
sites, `activate()` swaps that state: the previously active surface stashes
the live values, this one restores its own. Everything rebuilt inside
Melty.begin_frame / end_frame (layers, stacks, events) needs no swapping —
see the catalog in app.py's history. The studio, which never creates a
Surface, is untouched: with no surface active nothing is ever swapped.

Frame (``frame()``): the studio's root-window ritual (new_core_view.
draw_melty_windows) with the meltygui title bar, window controls, corner cut
and drop shadow when the window is frameless (Toggles.Melty.
wayland_show_frame off), and the body drawn inline into the root. Views the
body draws at root level fill the window (Melty.root_fill, consumed by the
render wrapper) so a one-view body needs no width/height.

A surface only draws when a frame was asked OF IT (``wants_frame``): every
surface has its own default framebuffer, so a clean one skips the frame and
the swap and the compositor keeps its last buffer. glfw_utils.request_render
attributes a request to the surface whose frame or GLFW callback made it
(render_scope); a request from anywhere else, and any view reporting
`changed`, is every surface's. By-object / by-function tile invalidations
reach every surface's cache (TileCacheMasked.window_caches), and a child
drawing draws its ancestors first (app._surfaces_due).
"""
from __future__ import annotations

import copy
import time
from collections import defaultdict
from types import SimpleNamespace

import meltygui.core.windowing.window_api as glfw
import meltygui_imgui as imgui
from meltygui.core.graphics import desktop_gl as gl
from meltygui.core.conversion.dict_conversion import DictConversion

from meltygui.core.melty import Melty
import meltygui.core.input.mouse_cursor as mouse_cursor
import meltygui.core.windowing.os_frame as os_frame
import meltygui.core.graphics.scene_target as scene_target
import meltygui.core.windowing.titlebar as titlebar
import meltygui.core.windowing.titlebar_buttons as titlebar_buttons
import meltygui.core.graphics.wayland_color as wayland_color
import meltygui.core.windowing.wayland_move as wayland_move
import meltygui.core.input.input_handler as input_handler
from meltygui.core.runtime.toggles import Toggles
from meltygui.core.diagnostics.fps_counter import FpsCounter
import meltygui.utils.render_utils as views
import meltygui.core.windowing.glfw_utils as glfw_utils
from meltygui.core.windowing.glfw_utils import request_render

# --- Per-window state -----------------------------------------------------------
# Melty class attributes that persist across frames and belong to one window.
MELTY_ATTRS = ('glfw_window', 'vis', 'framebuffer_size', 'frame_inset', 'frame_origin',
               'dynamic_style_gl',
               'root_draw_states', 'root_draw_states_by_layer', 'cache', 'backend',
               'event_handler', 'frame_key_events', 'hovered_ds', 'imgui_main_window_hovered',
               'os_resize_time',
               'glfw_close_requested', 'any_window_hovered', 'any_window_hovered_pending',
               'filter',      # its executor's VAO is per GL context
               # The hit-test tree and the focus slots are per OS window: boxes
               # are window-local coordinates, so one shared tree had window B's
               # views answering window A's hit test at the same local point (and
               # a closed window's boxes out of sync - the 09-12 two-roots repro).
               '_bvh', '_bvh_id_to_ds', '_bvh_gen', '_bvh_query_cache', '_bvh_query_cache_gen',
               'bvh_hover_ids', 'focused_ds', 'text_focused_ds', 'popover_focused_ds')
# Module globals that assume one window (titlebar/os_frame resolve "the window"
# through Melty.glfw_window, so with the swap they see this window's).
MODULE_GLOBALS = {
    titlebar: ('_pressed_button', '_wm_move_started', '_rdrag', '_corner_gl',
               '_input_rect_applied', '_geometry_applied', '_self_resize',
               '_pending_surface_size', '_pending_surface_offset', '_frame_surface_offset',
               '_pending_surface_fit', '_pending_surface_wait', '_last_surface_size', '_last_stamped_size'),
    os_frame: ('_STATE',),
    scene_target: ('_STATE',),
    wayland_move: ('_STATE',),
    wayland_color: ('_STATE',),
    mouse_cursor: ('_applied', '_applied_immediate', '_requested', '_external'),
    input_handler: ('_BUTTON_PROBE',),
}
_DEFAULTS = None      # Default module globals, captured before the first surface
# Frames a new surface always draws: the blit cache switches on after the
# second and its first cached frame follows.
WARMUP_FRAMES = 3
# Frames a new surface may draw without showing, each one having asked for a font not baked
# yet (_frame). A frame costs a bake of the atlas, so a window that asks for more shows up anyway.
HOLD_FRAMES = 3
_DEBUG = bool(__import__('os').environ.get('MELTY_DEBUG'))


def _capture_defaults():
    global _DEFAULTS
    if _DEFAULTS is not None:
        return
    _DEFAULTS = {}
    for mod, names in MODULE_GLOBALS.items():
        for name in names:
            value = mod.__dict__[name]
            try:
                _DEFAULTS[(mod, name)] = copy.deepcopy(value)
            except Exception:
                _DEFAULTS[(mod, name)] = value


class SurfaceState(DictConversion):
    """A desktop root's content size, in window coordinates (not Retina pixels)."""

    def __init__(self):
        super().__init__()
        self.size = None


def root_surface_state(session, key, name):
    """Keep native geometry beside the session's view state, keyed by root function.

    Older sessions only saved the filling view's dimensions. Adopt those once,
    before the default native size can clamp its persisted tile dividers.
    """
    state = session.surface_states.get(key)
    if state is None:
        state = session.surface_states[key] = SurfaceState()
        roots = [ds for ds in session.draw_state_registry.values()
                 if ds is not None and ds.name == name
                 and ds.parent_window is None and not ds.nested_window]
        if len(roots) == 1:
            root = roots[0]
            width = root.width
            height = root.height + root.window_pos[1]
            if width > 0 and height > 0:
                state.size = (int(width), int(height))
    return state


class Surface:
    all: list = []          # open surfaces in creation order
    active = None
    owner_window = None     # app.py's hidden share-group root
    owner_context = None    # the imgui context that owns the font atlas
    app_id = 'meltygui'
    session = None            # the AppSession app.py loaded (app_session.py), if any

    def __init__(self, name, body, *, width=1280, height=800, parent=None,
                 draw_state=None, tint=None, on_close=None, state=None):
        """``name`` is the window's name AND its OS title (a child's `##suffix`
        is stripped from the title); ``width`` / ``height`` the content size —
        the universal meltygui names, as on `@window` and every view.
        ``body(surface)`` draws the window's content inline into the root.
        ``parent``: the Surface this one is a child of (glfw_window=True calls);
        ``draw_state``: the child's root draw_state (its window_pos/size are the
        parent-relative geometry, exactly as for a closable meltygui window);
        ``tint``: the root ground's tint (None: Toggles.Melty.app_root_tint)."""
        _capture_defaults()
        self.name, self.body, self.parent, self.draw_state = name, body, parent, draw_state
        self.tint = tint
        self.on_close = on_close      # asked when an OS close lands; False keeps the window
        self._gui_prototype = None   # opt-in @gui state, owned by this GL surface
        self.state = state
        self.settings = None          # app_settings.AppSettings of a @glfw_window(settings=...) root: the chrome's cog
        if state is not None and state.size is not None:
            width, height = state.size
        width, height = int(width), int(height)
        self.title = _unique_title(name.split('##')[0])
        self.request = None         # the melty.surface_children entry of a child
        self.toplevel = None        # xdg_toplevel proxy (wayland_move), for set_parent
        self.parent_linked = False
        self.await_ack = False      # a rect sent, the parent yet to show it
        self.sent_at = 0.0
        self.seen_rect = None       # the feed's rect last tick (present_children)
        self.stale = False          # closing because its call stopped, not an OS close
        self.children: list = []
        self.frames = 0
        self.held = False           # every frame so far drew without a font it asked for and was not handed over (_frame)
        self.drawn_tick = -1        # the app tick of the last frame() (app._close_stale_children)
        self.drawn_generation = -1  # glfw_utils' every-surface generation last consumed
        self.drawn_visible = None   # a window shown again has no buffer: it draws
        self.fps_counter = FpsCounter()
        self.closed = False
        self.last_sent_rect = None
        self.chrome = not titlebar.wants_os_decoration()
        transparent = titlebar.wants_transparent_framebuffer()
        self.transparent = transparent

        glfw.default_window_hints()
        glfw.window_hint(glfw.VISIBLE, True)
        glfw_utils.apply_opengl_context_hints()
        glfw.window_hint(glfw.TRANSPARENT_FRAMEBUFFER, transparent)
        glfw.window_hint(glfw.ALPHA_BITS, 8 if transparent else 0)
        glfw.window_hint(glfw.DECORATED, glfw.FALSE if self.chrome else glfw.TRUE)
        glfw.window_hint(glfw.STENCIL_BITS, 8)
        glfw.window_hint(glfw.RESIZABLE, True)
        try:
            glfw.window_hint_string(glfw.WAYLAND_APP_ID, Surface.app_id)
            glfw.window_hint_string(glfw.X11_CLASS_NAME, Surface.app_id)
        except Exception:
            pass
        # Register the compositor opt-out before this window can map. CSD
        # negotiation then starts with one bar, not a corrective second frame.
        titlebar_buttons.prepare_client_decorations(Surface.app_id)
        share = Surface.owner_window
        self.window = glfw.create_window(width, height, self.title, None, share)
        if not self.window:
            raise SystemExit('glfw.create_window failed')

        # Fresh per-window state: module defaults + a clean Melty set.
        self._mods = {key: _fresh(value) for key, value in _DEFAULTS.items()}
        self.root_windows = {}  # live collision roots belonging to this surface window
        # vis.root is what Melty reads and stores off (draw_state_registry,
        # surface_windows): the user's persisted session (app_session.py)
        # when app.py loaded one, else a stand-in around the shared registry.
        root = Surface.session
        if root is None:
            registry = Melty.draw_state_registry
            if registry is None:
                registry = Melty.draw_state_registry = {}
            root = SimpleNamespace(draw_state_registry=registry)
        self._melty = dict(
            glfw_window=self.window,
            vis=SimpleNamespace(root=root,
                                window=self.window, tracked_keys=[], first_frame_keys=set(),
                                fa_font=None),
            framebuffer_size=None, frame_inset=0, frame_origin=(0, 0),
            root_draw_states=defaultdict(list), root_draw_states_by_layer=defaultdict(list),
            cache=None, backend=None, dynamic_style_gl=None, event_handler=input_handler.InputHandler(),
            frame_key_events=[], hovered_ds=None, imgui_main_window_hovered=False,
            glfw_close_requested=False, any_window_hovered=False, any_window_hovered_pending=False,
            filter=type(Melty.filter)(),
            _bvh=type(Melty._bvh)(), _bvh_id_to_ds={}, _bvh_gen=0, _bvh_query_cache={},
            _bvh_query_cache_gen=-1, bvh_hover_ids=set(),
            focused_ds=None, text_focused_ds=None, popover_focused_ds=None)

        # imgui context sharing the owner's atlas (the owner context OWNS it,
        # so this surface can die without taking the atlas with it).
        owner_io = _owner_io()
        self.ctx = imgui.create_context(shared_font_atlas=owner_io.fonts)
        # create_context only makes the new context current when NONE is
        # (the owner's is), so select ours before touching its io.
        imgui.set_current_context(self.ctx)
        imgui.get_io().ini_file_name = None
        imgui.get_io().font_global_scale = owner_io.font_global_scale
        # The renderer uploads the atlas in its constructor, BEFORE it stamps
        # display_size: the FreeType hinting pass (fonts.hint_atlas) frames on
        # the current context and dies on the (-1, -1) default.
        imgui.get_io().display_size = (float(width), float(height))
        self.activate()
        titlebar.note_surface_size(self.window)
        glfw.swap_interval(1)
        from meltygui.core.graphics.overlay_renderer import SplitOverlayRenderer
        from meltygui.core.cache.tile_cache import TileCacheMasked
        self.impl = SplitOverlayRenderer(self.window)
        Melty.init_input_backend(self.window)
        from meltygui.core.rendering import gui_compat
        # Path-finding: the Rust bridge listens to this cache's invalidations.
        Melty.cache = gui_compat.tile_cache() if gui_compat.enabled() else TileCacheMasked()
        # Invalidations by object / function made while another window draws
        # reach this cache, and this window then draws (request_frame).
        TileCacheMasked.window_caches[Melty.cache] = self.request_frame
        # The blit cache starts OFF and resize() switches it on after the
        # second frame, the studio's schedule (lsd_studio: frame_count 2).
        # Off, nothing is ever tile-cached: every view, every RenderHost
        # body and draw_text reverts on every frame and freeze_resize
        # never engages (09-13, melty_code_editor: 18 ms hover frames).
        # The popover artifacts that kept it off (row tiles blank, a black
        # block under a context menu, 09-12) were captures of a menu
        # opened off the display's right edge served after it was pinned
        # back in - TileCacheMasked._fill_unfilled now re-renders those.
        Melty.cache.enabled = False
        if glfw.get_platform() == glfw.PLATFORM_WAYLAND:
            # The tag is the window's stable identity for the compositor
            # (remembered floating state key on app id + tag), the name
            # before its uniqueness suffix.
            wayland_move.attach(self.window, tag=name.split('##')[0])
            self.toplevel = wayland_move.toplevel_proxy()
            self.hdr_tagged = wayland_color.attach_window(self.window)
        else:
            self.hdr_tagged = False
        if parent is not None:
            parent.children.append(self)
            if self.toplevel and parent.toplevel:
                self.parent_linked = wayland_move.set_parent(self.toplevel, parent.toplevel)
        self._hook_callbacks()
        Surface.all.append(self)
        glfw_utils.register_surface(self)
        # Install the shadow margin BEFORE the first buffer is committed. A
        # deferred IPC resize overwrites Hyprland's restored content size and
        # first maps a content box smaller by twice the inset. Grow only the
        # native surface here; subsequent compositor configures become the
        # authority for the content size (on_surface_resized adds the margin).
        inset = int(titlebar.window_inset()) if self.chrome else 0
        if inset > 0:
            content_width, content_height = glfw.get_window_size(self.window)
            titlebar.set_surface_size(self.window, content_width + 2 * inset,
                                      content_height + 2 * inset, box=False)
        titlebar.sync_window_geometry(self.window)

    # --- activation ----------------------------------------------------------------
    def _stash(self):
        for name in MELTY_ATTRS:
            self._melty[name] = getattr(Melty, name)
        for (mod, name) in self._mods:
            self._mods[(mod, name)] = mod.__dict__[name]

    def _restore(self):
        # A surface created before the dynamic-style code was hotswapped in
        # must not inherit another surface's GL resources.
        self._melty.setdefault('dynamic_style_gl', None)
        self._melty.setdefault('os_resize_time', -1000.0)
        self._mods.setdefault((titlebar, '_last_stamped_size'), None)
        for name, value in self._melty.items():
            setattr(Melty, name, value)
        for (mod, name), value in self._mods.items():
            mod.__dict__[name] = value

    def activate(self):
        """Make this surface's window, GL context, imgui context and per-window
        state current. Cheap when already active."""
        if Surface.active is not self:
            if _DEBUG:
                print(f'[surface] activate {getattr(Surface.active, "title", None)!r} -> {self.title!r}', flush=True)
            if Surface.active is not None:
                Surface.active._stash()
            Surface.active = self
            self._restore()
        glfw.make_context_current(self.window)
        imgui.set_current_context(self.ctx)

    def _hook_callbacks(self):
        """GLFW callbacks fire inside poll_events — and inside any GLFW call
        that dispatches Wayland events (set_window_size, a roundtrip), i.e.
        possibly while ANOTHER surface is mid-frame. The input backend
        appends to Melty.frame_key_events and titlebar's resize hook reads
        its globals, so chain a wrapper in front of every callback that
        loads OUR per-window state for the duration of the callback and
        puts the interrupted surface's back afterwards. Never the GL or
        imgui context: the interrupted frame keeps rendering into its own."""
        def hook(setter, extra=None):
            prev = None

            def wrapper(window, *args):
                interrupted = Surface.active
                if interrupted is not self:
                    if interrupted is not None:
                        interrupted._stash()
                    Surface.active = self
                    self._restore()
                # A frame the callback asks for is THIS window's.
                interrupted_scope = glfw_utils.render_scope
                glfw_utils.render_scope = self
                try:
                    if extra is not None:
                        extra(*args)
                    if prev is not None:
                        prev(window, *args)
                finally:
                    glfw_utils.render_scope = interrupted_scope
                    if interrupted is not self:
                        self._stash()
                        Surface.active = interrupted
                        if interrupted is not None:
                            interrupted._restore()
            prev = setter(self.window, wrapper)

        hook(glfw.set_key_callback)
        hook(glfw.set_char_callback)
        hook(glfw.set_mouse_button_callback)
        hook(glfw.set_scroll_callback)
        hook(glfw.set_cursor_pos_callback)
        hook(glfw.set_cursor_enter_callback)
        hook(glfw.set_window_size_callback)
        hook(glfw.set_window_focus_callback, self._on_focus)
        hook(glfw.set_framebuffer_size_callback, self._on_framebuffer_size)
        hook(glfw.set_window_close_callback, lambda *_: request_render())
        # Cocoa delivers refreshes inside its modal live-resize loop. Waiting
        # for poll_events to return would stretch the last presented buffer.
        hook(glfw.set_window_refresh_callback, self._on_refresh)

    def _on_refresh(self):
        request_render()
        from meltygui.core.windowing import melty_windows
        if melty_windows.defer_refresh(self.window):
            return
        from meltygui.core.runtime.app import refresh_surface
        refresh_surface(self)

    def _on_focus(self, focused):
        request_render()
        if focused:
            # The user may have changed the desktop's title-bar buttons in
            # the meantime (titlebar_buttons: rate-limited re-read).
            titlebar_buttons.refresh()
            # ... or flipped left-drag move in the desktop's Settings.
            import meltygui.core.input.hypr_left_drag as hypr_left_drag
            hypr_left_drag.refresh()

    def _on_framebuffer_size(self, width, height):
        request_render()
        applied = titlebar.on_surface_resized(self.window, width, height)
        if _DEBUG:
            print(f'[surface {self.title}] framebuffer {width}x{height} '
                  f'self_resize={titlebar._self_resize} regrow={applied}', flush=True)

    # --- render ---------------------------------------------------------------------
    def request_frame(self):
        """A frame of THIS window, whichever window's frame or callback asks."""
        glfw_utils.request_surface_render(self)

    def wants_frame(self):
        """Whether this tick draws the window (app.run asks each surface in
        turn, so a request made by an earlier surface's frame counts). It
        draws when a frame was requested of it (glfw_utils.render_scope: its
        GLFW callbacks, its own frame's requests, a tile of its cache
        invalidated from another window), when a request belongs to every
        window, while it warms up, and when it was shown again. Otherwise
        nothing of its picture changed: no frame and no swap, the compositor
        keeps its last buffer. Consumes the request."""
        requested, self.drawn_generation = glfw_utils.take_surface_request(self, self.drawn_generation)
        visible = bool(glfw.get_window_attrib(self.window, glfw.VISIBLE))
        shown = visible and self.drawn_visible is False
        self.drawn_visible = visible
        return (requested or shown or self.frames < WARMUP_FRAMES
                or not Toggles.windows.skip_clean_os_windows)

    def frame(self):
        self.drawn_tick = Melty.app_tick
        interrupted_scope = glfw_utils.render_scope
        glfw_utils.render_scope = self
        interrupted_frame = Melty._frame_draw_start
        Melty._frame_draw_start = time.monotonic()
        from meltygui.core.windowing import melty_windows
        native_frame = None
        try:
            native_frame = melty_windows.begin_frame(self.window)
            self._frame()
        finally:
            try:
                # post_frame has submitted the matching GL buffer. Also unwind
                # the native group on close, zero-sized surfaces, and errors.
                melty_windows.end_frame(native_frame)
            finally:
                Melty._frame_draw_start = interrupted_frame
                glfw_utils.render_scope = interrupted_scope

    def _frame(self):
        self.activate()
        frame_started = self.fps_counter.frame_started()
        if glfw.window_should_close(self.window):
            # The window's ×, the compositor's close and set_window_should_close
            # all land here; a window's on_close may decline (and hide instead).
            if self.on_close is not None and self.on_close(self) is False:
                glfw.set_window_should_close(self.window, False)
            else:
                self.closed = True
                return
        titlebar.apply_pending_surface_size(self.window)
        self.impl.process_inputs()
        fb_w, fb_h = glfw.get_framebuffer_size(self.window)
        if fb_w == 0 or fb_h == 0:
            return
        scene_target.begin(fb_w, fb_h)
        transparent = titlebar._frame_transparent(self.window)
        gl.glClearColor(0.0, 0.0, 0.0, 0.0 if transparent else 1.0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT | gl.GL_STENCIL_BUFFER_BIT)
        Melty.apply_ui_scale(self.impl)
        from meltygui.core.windowing.surface_frame import draw_surface_frame
        draw_surface_frame(self, transparent=transparent, chrome=self.chrome,
                           request=self.request, fps_counter=self.fps_counter)
        # A first frame that asked for a font not baked yet drew without it: it is not handed
        # over. The next one bakes the font (Melty.apply_ui_scale) and is the first on screen,
        # unless it asked for another in turn (HOLD_FRAMES).
        fonts = Melty.font_mgr
        self.held = ((self.frames == 0 or self.held) and self.frames < HOLD_FRAMES
                     and fonts is not None and fonts.waiting())
        if self.held:
            glfw_utils.request_surface_render(self)
        try:
            Melty.post_frame(self.impl, self.window, present=not self.held)   # imgui render, shadow, corner cut, PQ, swap
        except Exception:
            if _DEBUG:
                import ctypes
                cur = glfw.get_current_context()
                cg = titlebar._corner_gl
                print(f'[surface {self.title}] post_frame FAILED ctx={ctypes.cast(cur, ctypes.c_void_p).value:#x} '
                      f'mine={ctypes.cast(self.window, ctypes.c_void_p).value:#x} corner_gl={id(cg):#x} '
                      f'corner_cache={getattr(cg, "_cache", None) and list(getattr(cg, "_cache").keys())} '
                      f'mods_corner={id(self._mods[(titlebar, "_corner_gl")]):#x} active={Surface.active.title!r}',
                      flush=True)
            raise
        if fonts is not None:
            fonts.dispatch()        # what this frame asked for bakes beside the frames that follow
        self.remember_size()
        self.fps_counter.frame_finished(frame_started)
        self.frames += 1
        if self.frames == 2 and not Melty.cache.enabled:
            Melty.cache.set_enabled(True)

    # --- geometry (children) ---------------------------------------------------------
    def content_size(self):
        return glfw.get_framebuffer_size(self.window)

    def remember_size(self):
        """Save observed content dimensions, excluding the native shadow margin."""
        # A surface already open when this code is hotswapped has no owner yet;
        # its saved root DrawState supplies the migration on the next launch.
        state = getattr(self, 'state', None)
        if state is None:
            return
        width, height = glfw.get_window_size(self.window)
        inset = int(titlebar.window_inset()) if self.chrome else 0
        width, height = width - 2 * inset, height - 2 * inset
        if width > 0 and height > 0:
            state.size = (width, height)

    # --- teardown --------------------------------------------------------------------
    def destroy(self):
        # A parent destroys its children recursively. The app shutdown loop
        # may still hold those children in its snapshot of Surface.all.
        if self not in Surface.all:
            return
        if _DEBUG:
            print(f'[surface] destroy {self.title!r} after {self.frames} frames '
                  f'(active={getattr(Surface.active, "title", None)!r})', flush=True)
        for child in list(self.children):
            child.destroy()
        if self.parent is not None and self in self.parent.children:
            self.parent.children.remove(self)
        self.activate()
        self.remember_size()
        if getattr(self, '_gui_prototype', None) is not None:
            self._gui_prototype.close()
            self._gui_prototype = None
        if getattr(self, '_rust_compat', None) is not None:
            self._rust_compat.close()
            self._rust_compat = None
        from meltygui.core.cache.tile_cache import TileCacheMasked
        TileCacheMasked.window_caches.pop(Melty.cache, None)
        from meltygui.core.graphics.gl_state import GLState
        from meltygui.core.graphics.gl_state import current_context
        context = current_context()
        try:
            if len(Surface.all) > 1:
                # Other surfaces live on: the renderer's shutdown would
                # delete the shader program and the font texture, SHARED
                # across the GL share group. Drop only this context's own
                # vertex objects.
                impl = self.impl
                if getattr(impl, '_vao_handle', -1) > 0:
                    gl.glDeleteVertexArrays(1, [impl._vao_handle])
                for name in ('_vbo_handle', '_elements_handle'):
                    handle = getattr(impl, name, -1)
                    if handle > 0:
                        gl.glDeleteBuffers(1, [handle])
                impl._vao_handle = impl._vbo_handle = impl._elements_handle = 0
            else:
                self.impl.shutdown()
        except Exception:
            pass
        # This surface's GL objects, deleted while it's still current: the
        # scene target, the chrome's GLState and the shader filter. Whatever
        # else is queued for it later (the GLState updates after the window
        # is gone) is discarded below - its names die with the context.
        GLState.release_context(context)
        scene_target.shutdown()
        for state in (titlebar._corner_gl, scene_target._STATE.get('gl'), Melty.dynamic_style_gl):
            if state is not None:
                try:
                    state.release()
                except Exception:
                    pass
        try:
            Melty.filter.cleanup()
        except Exception:
            pass
        try:
            GLState.flush_deletes()
        except Exception:
            pass
        # This window's Wayland objects, released while its proxies are alive
        # (glfw.destroy_window takes the wl_surface): the HDR buffer / feedback
        # / description, and wayland_move's per-window references. The
        # connection-wide seat, pointer and managers stay for the others.
        if self.hdr_tagged or glfw.get_platform() == glfw.PLATFORM_WAYLAND:
            try:
                wayland_color.detach()
            except Exception:
                pass
            try:
                wayland_move.detach(self.window)
            except Exception:
                pass
        if self in Surface.all:
            Surface.all.remove(self)
        glfw_utils.forget_surface(self)
        Surface.active = None
        # The imgui context must not be current when destroyed.
        imgui.set_current_context(Surface.owner_context)
        imgui.destroy_context(self.ctx)
        glfw.destroy_window(self.window)
        self.window = None
        GLState.discard_context(context)
        if Surface.all:
            Surface.all[0].activate()
        elif Surface.owner_window is not None:
            glfw.make_context_current(Surface.owner_window)


def _fresh(value):
    try:
        return copy.deepcopy(value)
    except Exception:
        return value


def _owner_io():
    if Surface.owner_context is None:
        raise RuntimeError('Surface.owner_context is not set (app.py creates it)')
    prev = imgui.get_current_context()
    imgui.set_current_context(Surface.owner_context)
    try:
        return imgui.get_io()
    finally:
        if prev is not None:
            imgui.set_current_context(prev)


def _unique_title(title):
    """Window titles double as the geometry feed's per-window key (several
    windows share our pid and class), so no two surfaces share one."""
    taken = {s.title for s in Surface.all}
    if title not in taken:
        return title
    n = 2
    while f'{title} ({n})' in taken:
        n += 1
    return f'{title} ({n})'
