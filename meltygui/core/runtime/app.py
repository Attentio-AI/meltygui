"""meltygui apps: ``@glfw_window`` turns a draw function into an OS window.

    from meltygui import glfw_window, draw_text, pressed

    @glfw_window
    def editor():
        changed, new = draw_text(text)
        ...

The first decoration boots meltygui (``boot``): the start-up shortcuts
(warm_start.py), then the import thread (``_run_imports``: the render
libraries — imgui, numpy, OpenGL — and meltygui's GL-side modules) while the
calling thread does glfw.init, the hidden owner window (the GL share group's
root and the imgui context that owns the font atlas) and its first
make_context_current, the driver load. The two overlap, and the overlap is
implicit: nothing the app imports before its first ``@glfw_window`` touches
those libraries. ``meltygui``, core_render and the views are light; the GL
modules load on the thread, and the code-editing stack (libcst: hotswap, the
inputs tab, code views) loads with the first code edit.
tests/test_startup_imports.py keeps it that way.
Every decoration registers its function; the loop starts when the main
module's top level finishes (sys.monitoring on that code's return, so it
also starts under a debugger — atexit is too late: threading is already
shut down), or explicitly with ``run()``.
An app whose first frame used the code stack last time (a code editor: the
warm-start hint) gets it on the thread too. ``run`` joins the thread, builds
the fonts and session (``_init_melty``), a Surface per window, and enters the
loop; ``after_first_frame`` callbacks run once the first frame is on screen.

Each window is a Surface (surface.py): frameless with meltygui's own title bar,
window controls, corner cut and shadow unless Toggles.Melty.wayland_show_frame
asks for the compositor's frame. Windows are peers: closing one closes it
alone, the loop ends when the last is gone. Child windows come from
``draw_something(glfw_window=True)`` inside a body (the render wrapper) and
follow their parent like nested meltygui windows.

Every launch appends a phase timing table to ~/.cache/<app_id>/startup.log;
MELTY_BENCH=1 also prints it and exits after the first frame.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import inspect
import os
import pathlib
import sys
import threading
import traceback
import time

_T0 = float(os.environ.get('MELTY_T0') or time.time())
_MARKS = [('launcher exec', _T0), ('interpreter + stdlib', time.time())]
_ROOTS: list = []            # (fn, kwargs) in decoration order
_AFTER_FIRST_FRAME: list = []   # after_first_frame callbacks not yet run
_state = dict(booted=False, ran=False, app_id=None, app_name=None, cache=None, imports=None,
              import_error=None, switch_interval=None, failed=False)
# The kernel keeps a process's name (/proc/<pid>/comm) in 16 bytes including the terminator.
PROCESS_NAME_BYTES = 15
_embedded_app_state = ContextVar('meltygui_embedded_app_state', default=None)


def mark(label):
    _MARKS.append((label, time.time()))


def _write_startup_log(app_id, subject):
    lines = [f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(_T0))}  {subject}  (pid {os.getpid()})",
             '     +ms    dms  phase']
    prev = _T0
    for label, t in sorted(_MARKS, key=lambda m: m[1]):
        lines.append(f'  {(t - _T0) * 1000:6.0f} {(t - prev) * 1000:6.0f}  {label}')
        prev = t
    lines.append(f'  total {(_MARKS[-1][1] - _T0) * 1000:.0f} ms')
    text = '\n'.join(lines) + '\n\n'
    path = _state['cache'] / 'startup.log'
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'a') as f:
            f.write(text)
    except OSError as e:
        print(f'{app_id}: cannot write {path}: {e}', file=sys.stderr)
    if os.environ.get('MELTY_BENCH'):
        print(text, end='', file=sys.stderr, flush=True)


# --- boot -------------------------------------------------------------------------
@contextmanager
def embedded_imports():
    """Import views into an existing host without starting their application.

    Window registration, boot/run and first-frame startup callbacks stay with
    the host. Persisted models start from their factories in a temporary,
    shared import scope; the source app's saved session is never opened.
    Nested and transitive imports share that scope, isolated from other threads.
    """
    if _embedded_app_state.get() is not None:
        yield
        return
    token = _embedded_app_state.set({})
    try:
        yield
    finally:
        _embedded_app_state.reset(token)


def install_native_host(host):
    """Select an externally paced host before app imports register their views.

    The host owns native window/render/input resources. Existing decorators and
    persistence continue to use this module; ``run()`` starts the host's views
    and returns to its display callback instead of entering the desktop loop.
    """
    if _state['booted'] or _state['ran']:
        raise RuntimeError('A native host must be installed before meltygui.boot()')
    existing = _state.get('native_host')
    if existing is not None and existing is not host:
        raise RuntimeError('An application already owns the native host')
    _state['native_host'] = host


def _default_app_id():
    main = sys.modules.get('__main__')
    path = getattr(main, '__file__', None)
    if not path:
        return 'meltygui-app'
    script = pathlib.Path(path)
    if script.name == 'main.py':
        # Generated desktop projects already have an identity beside main.py.
        folder = script.absolute().parent
        if (folder / f'{folder.name}.desktop').is_file():
            return folder.name
    return script.stem.replace('_', '-')


def _utf8_output():
    """Trace groups and stack reports draw bars with box characters. A stream
    that encodes with a legacy code page (Windows redirects stdout as cp1252)
    raises UnicodeEncodeError on them in the middle of a frame, which leaves
    the imgui ID stack unbalanced; such a stream writes UTF-8 instead."""
    for stream in (sys.stdout, sys.stderr):
        encoding = (getattr(stream, 'encoding', None) or '').lower().replace('-', '')
        if encoding != 'utf8' and hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')


def boot(app_id=None):
    """Start meltygui: shortcuts, glfw, the owner window, the import thread.
    Idempotent; the first @glfw_window calls it."""
    if _embedded_app_state.get() is not None:
        return
    if _state['booted']:
        if app_id and app_id != _state['app_id']:
            print(f"meltygui: app_id {app_id!r} ignored — already booted as {_state['app_id']!r} "
                  f"(the first boot names the session and cache directories)", file=sys.stderr)
        return
    _state['booted'] = True
    _utf8_output()
    _state['app_id'] = app_id or _default_app_id()
    # Before anything reads a setting: the user's launch overrides patch the
    # modules already imported and hook the import of the rest.
    from meltygui.core.runtime import launch_override
    launch_override.install(_state['app_id'])
    from meltygui.core.runtime.paths import cache_root
    cache = cache_root(_state['app_id'])
    _state['cache'] = cache
    _register_editable(getattr(sys.modules.get('__main__'), '__file__', None))
    native_host = _state.get('native_host')
    if native_host is not None:
        native_host.boot()
        return
    if sys.platform.startswith('linux'):
        os.environ.setdefault('GDK_BACKEND', 'wayland')
    import meltygui.core.styling.warm_start as warm_start
    warm_start.prepare(cache)
    import meltygui.core.windowing.window_api as glfw
    from meltygui.core.runtime.toggles import Toggles
    backend = glfw.select_backend(Toggles.windows.native_os_windows)
    if backend == 'wayland':
        sys._lsd_wayland_libdecor_disabled = True
    # While the import thread holds the GIL, each of pyGLFW's Python-side
    # steps waits up to a switch interval for it (5 ms default: window
    # creation went 80 -> 150 ms). Shorten it until the imports are done.
    _state['switch_interval'] = sys.getswitchinterval()
    sys.setswitchinterval(0.0002)
    thread = threading.Thread(target=_run_imports, name='meltygui-imports', daemon=True)
    thread.start()
    _state['imports'] = thread
    mark(f'{backend} window API ready')
    # libdecor loads its GTK plugin at init (~60 ms) and the frameless window
    # never shows it: meltygui's own hint (Toggles.Melty.wayland_native_frame)
    # disables it and records that for titlebar.py, whose chrome only runs
    # on the native frame. MELTY_LIBDECOR=1 keeps libdecor (compositors
    # without xdg-decoration), which also means the compositor's frame.
    if backend == 'glfw' and os.environ.get('MELTY_LIBDECOR'):
        sys._lsd_wayland_libdecor_disabled = False
    from meltygui.core.windowing.glfw_utils import apply_wayland_frame_hint, apply_opengl_context_hints
    apply_wayland_frame_hint()
    if not glfw.init():
        raise SystemExit('glfw.init failed')
    mark(f'{backend}.init')
    if backend == 'glfw':
        warm_start.remember_glfw_library(cache)
    glfw.window_hint(glfw.VISIBLE, False)
    apply_opengl_context_hints()
    owner = glfw.create_window(1, 1, 'meltygui owner', None, None)
    if not owner:
        raise SystemExit('glfw.create_window (owner) failed')
    glfw.default_window_hints()
    _state['owner'] = owner
    mark('owner window created')
    # The first eglMakeCurrent loads driver state (~30 ms on NVIDIA). Do it
    # while the import worker is still running, before joining the worker.
    glfw.make_context_current(owner)
    mark('owner context current')


def _run_imports():
    """The import thread: everything the first frame needs that the app's own
    imports do not bring in. Imports only — no GL calls (the context belongs
    to the render thread and ShaderRegistry is not thread safe)."""
    import meltygui.core.styling.warm_start as warm_start
    try:
        # PyOpenGL only imports numpy during the first renderer call,
        # after the driver work could have overlapped it.
        from OpenGL.arrays import numpymodule  # noqa: F401
        import meltygui_imgui  # noqa: F401
        import OpenGL.GL  # noqa: F401
        mark('imgui/numpy/GL imported (bg)')
        # The GL side of the runtime: surfaces and their overlay renderer,
        # the tile cache, GLState, textures / filters / shaders (Melty's
        # RuntimeResources), the texture view; then what run() imports.
        import meltygui.core.windowing.surface  # noqa: F401
        import meltygui.core.cache.tile_cache  # noqa: F401
        import meltygui.core.graphics.gl_state  # noqa: F401
        import meltygui.graphics  # noqa: F401
        import meltygui.view.texture_view  # noqa: F401
        import meltygui.core.windowing.geometry_feed  # noqa: F401
        import meltygui.core.automation.input_recording_core  # noqa: F401
        import rtree.index  # noqa: F401  (Melty's collision index)
        import meltygui.core.rendering.mode  # noqa: F401  (the renderer policies: every built-in view)
        mark('meltygui imported (bg)')
        # The code-editing stack (libcst) when the app's last first frame
        # used it (warm_start.code_stack_hint, written by
        # _first_frame_presented): a code editor's session and views bring
        # it in before the loop, which would otherwise be serial.
        if warm_start.code_stack_hint(_state['cache']):
            import meltygui.code.libcst_conversion  # noqa: F401
            import meltygui.code.new_converters  # noqa: F401
            import meltygui.editor.text_editor  # noqa: F401
            import meltygui.view.code_view  # noqa: F401
            mark('code stack imported (bg)')
    except BaseException as e:  # re-raised on the main thread
        _state['import_error'] = e


def _wait_imports():
    thread = _state['imports']
    if thread is not None:
        thread.join()
        _state['imports'] = None
        if _state['switch_interval'] is not None:
            sys.setswitchinterval(_state['switch_interval'])
    if _state['import_error'] is not None:
        raise _state['import_error']


def _init_melty():
    """Once, after the imports: the owner imgui context with the font atlas,
    the global style manager, meltygui's flags."""
    import meltygui.core.windowing.window_api as glfw
    import meltygui_imgui as imgui
    from meltygui.core.melty import Melty
    from meltygui.core.windowing.surface import Surface
    owner = _state['owner']
    glfw.make_context_current(owner)
    Surface.owner_window = owner
    Surface.owner_context = imgui.create_context()
    imgui.get_io().ini_file_name = None
    Melty.glfw_window = owner
    window_size, framebuffer_size = glfw.get_window_size(owner), glfw.get_framebuffer_size(owner)
    pixel_scale = max(1.0, *(pixels / max(1, points)
                              for pixels, points in zip(framebuffer_size, window_size)))
    _initialize_fonts(imgui.get_io(), pixel_scale=pixel_scale)
    mark('fonts loaded')
    Surface.session = _initialize_session()
    Surface.app_id = _state['app_id']
    import meltygui.core.windowing.geometry_feed as geometry_feed
    geometry_feed.start()          # for rects: the size fit, child placement, os_frame
    mark('meltygui configured')


def _initialize_fonts(io, *, pixel_scale=1.0):
    """Initialize the atlas for the host's active ImGui context."""
    from meltygui.core.melty import Melty
    from meltygui.core.styling.fonts import FontManager
    Melty.font_mgr = FontManager(io, Melty.resolve_ui_scale(), pixel_scale=pixel_scale)
    import meltygui.core.styling.warm_start as warm_start
    hint = warm_start.font_hint(_state['cache']) if _state.get('cache') is not None else ()
    if hint:
        Melty.font_mgr.expect(hint)
    Melty.font_mgr.prewarm()


def _initialize_session():
    """Shared style, persistence and runtime state, independent of native windows."""
    from meltygui.core.melty import Melty
    from meltygui.core.styling.style_core import ImGuiStyleManager
    from meltygui.core.runtime.toggles import Toggles
    Melty.style_manager = ImGuiStyleManager()
    Melty.global_attrs['style_manager'] = Melty.style_manager
    # The app's persisted draw states (app_session.py): loaded on the
    # first Surface so every surface's `Melty.vis.root` is the session and
    # get_draw_state / note_window_seen / the window z-order read and write
    # the stores that run() saves on exit.
    session = _load_session()
    _register_projects()
    Melty.draw_state_registry = session.draw_state_registry
    Melty.adopt_registered_windows(session)
    # meltygui boots in "annotation mode" (view calls return carriers, nothing
    # renders) until the studio's Melty.init() clears it. That init also
    # starts file watchers and a jedi worker we do not need.
    Melty.annotation_mode = False
    # The Toggles.show_fps readout stays on in apps and their child surfaces;
    # MELTY_SHOW_FPS=0 hides it for one launch (clean screenshots).
    if os.environ.get('MELTY_SHOW_FPS', '1').strip().lower() in ('0', 'false', 'no', 'off'):
        Toggles.show_fps = False
    if os.environ.get('MELTY_NO_OS_FRAME'):
        Toggles.Melty.push_os_window_edges = False
    return session


def _load_session():
    """The app's AppSession (app_session.load), read once: by the first
    `persisted` call or by _init_melty, whichever comes first. Needs the
    meltygui imports (the pickled classes), so it waits for them. Main
    thread only: a session pickles the app's own definitions by name, and
    those exist once the main module has run that far."""
    session = _state.get('session')
    if session is None:
        _wait_imports()
        import meltygui.core.runtime.app_session as app_session
        session = app_session.load(_state['app_id'])
        _state['session'] = session
        mark('session loaded')
    return session


def after_first_frame(fn):
    """Run ``fn()`` on the render thread right after the first frame is on
    screen — the place for an app's start-up workers (probes, indexers,
    model loads): their imports and GIL time then come after the first
    frame instead of stretching it. Registered after that frame, ``fn``
    runs at once."""
    if _embedded_app_state.get() is not None:
        return
    if _state.get('presented'):
        fn()
    else:
        _AFTER_FIRST_FRAME.append(fn)


def _first_frame_presented(surfaces):
    _state['presented'] = True
    mark('first frame presented')
    _write_startup_log(_state['app_id'], ' '.join(s.name for s in surfaces))
    import meltygui.core.styling.warm_start as warm_start
    warm_start.remember_code_stack(_state['cache'], 'meltygui.code.libcst_conversion' in sys.modules)
    from meltygui.core.melty import Melty
    if Melty.font_mgr is not None:
        Melty.font_mgr.booting = False      # from now on a new size bakes beside the frames
        if _state['cache'] is not None:
            warm_start.remember_fonts(_state['cache'], Melty.font_mgr.asked())
    callbacks, _AFTER_FIRST_FRAME[:] = list(_AFTER_FIRST_FRAME), []
    for fn in callbacks:
        try:
            fn()
        except Exception:
            traceback.print_exc()


def persisted(name, factory, *, app_id=None):
    """Superseded by `@save` (app_save.py), the standard for an app's state
    since 2026-11-14: new code decorates a class instead, which is kept in a
    pickle of its own beside its module. This keeps working for the apps
    that use it.

    An object the app keeps between runs: last run's saved `name`, or a
    fresh `factory()` when there is none (or the saved one is not an
    instance of `factory`, a class). It rides the app's session
    (app_session.AppSession.app_state) and is saved with the draw states
    when the loop exits, so it must be a DictConversion — its public,
    non-@no_save fields persist, exactly as a studio model field does.

        open_files = meltygui.persisted('open_files', OpenFiles, app_id='meltygui-code-editor')

    `app_id` names the session file when this runs before the first
    `@glfw_window` (the usual place — the object feeds the window's body);
    the decorator's later `app_id` must match it."""
    app_state = _embedded_app_state.get()
    if app_state is None:
        boot(app_id)
        app_state, key = _load_session().app_state, name
    else:
        key = (app_id, name)
    saved = app_state.get(key)
    if saved is None or (isinstance(factory, type) and not isinstance(saved, factory)):
        saved = factory()
        app_state[key] = saved
    return saved


def _set_process_name(name):
    """Rename this process for the OS: what a system monitor, `top`, `pkill -x`
    and `killall` show and match. On Linux this is prctl(PR_SET_NAME) on the
    main thread; threads started afterwards inherit it. Elsewhere the name is
    only recorded (macOS shows the bundle's name, Windows the .exe's)."""
    if not sys.platform.startswith('linux'):
        return
    import ctypes
    encoded = name.encode()
    if len(encoded) > PROCESS_NAME_BYTES:
        encoded = encoded[:PROCESS_NAME_BYTES]
        print(f"meltygui: app_name {name!r} shortened to {encoded.decode(errors='replace')!r} "
              f"(the kernel keeps {PROCESS_NAME_BYTES} bytes)", file=sys.stderr)
    try:
        ctypes.CDLL(None).prctl(15, encoded, 0, 0, 0)          # PR_SET_NAME
    except (OSError, AttributeError) as e:
        print(f'meltygui: cannot set the process name: {e}', file=sys.stderr)


def name_app(app_name):
    """The first window registered with an `app_name` names the process; a
    later, different one is ignored with a warning, since the OS has one
    name per process and the first is already what the user sees."""
    if not app_name:
        return
    if _state['app_name'] is None:
        _state['app_name'] = app_name
        _set_process_name(app_name)
    elif app_name != _state['app_name']:
        print(f"meltygui: app_name {app_name!r} ignored — the process is already named "
              f"{_state['app_name']!r} by the first window registered", file=sys.stderr)


# --- the decorator ------------------------------------------------------------------
def _register_editable(file):
    """Make the project holding `file` editable source (address.add_editable_root):
    the app's own code loads into the studio's code hosts, so its decorators
    are input sources (the inputs tab, the header's tint chip, `locate_<param>`)
    and its files hotswap, exactly like the checkout's."""
    if not file:
        return
    from meltygui.code.fileref import add_editable_root
    add_editable_root(file)


def _register_projects():
    """Every folder marked as a project in the shared file-meta store
    (file_meta.mark_project — machine-wide, so a project marked in the
    studio or another app counts here) is editable source too, like the
    app's own tree. The store is a small pickle; read once at init."""
    try:
        from meltygui.core.runtime.extensions import source_folders as project_roots
        from meltygui.code.fileref import add_editable_root
        for root in project_roots():
            add_editable_root(root)
    except Exception:
        traceback.print_exc()


def glfw_window(fn=None, *, name=None, width=1280, height=800, app_id=None, app_name=None, on_close=None,
                settings=None, **view_kwargs):
    """Register ``fn`` as an OS window. ``fn()`` draws the window's content
    each frame; views it draws at root level fill the window.

    ``name`` (default: the function's name) is the window's name AND its
    OS title — one per window; ``width`` / ``height`` its initial content size.
    Desktop roots restore their saved content size before their first frame.
    ``app_name`` names the PROCESS (what a system monitor or `pkill -x`
    sees instead of `python`; 15 bytes on Linux): the first window
    registered with one names it, and a different name on a later window
    is ignored with a warning (name_app).
    ``on_close(surface)`` is asked when the window is told to close (the
    title bar's ×, the compositor, `glfw.set_window_should_close`): return
    False to keep it (hide it, say — a chat app with a turn streaming).
    ``settings`` is a plain dict of defaults the framework keeps between
    runs (app_settings.py): loaded INTO that dict in place before the loop
    starts (so the app reads it like any dict), nested dicts as
    sub-folders, saved to `$XDG_CONFIG_HOME/<app_id>/settings.json` when
    edited and on exit. A window with settings gets a cog in its title bar
    beside the window controls that opens the settings window (the dict
    drawn as a child OS window).
    These are the universal meltygui names (`@window`, every view's kwargs),
    never `title=` or `size=` (Lukas 09-12).

    Every other keyword argument is the root VIEW's, exactly as `@window`'s
    are the studio window's (`tint=`, `disable_scroll=`, `value=`,
    `with_header=`, `show_name=`, ...): a render-func body is drawn with
    them as the window's root view; a plain-function body runs under the
    `tint` (the style tint its filling view colours from). Like `@window`
    the decorator is an INPUT SOURCE of the view (`@glfw_window(<fn>)` in
    the inputs tab, read and written by `locate_<param>`): its file's
    project becomes editable source, and a hotswap that re-runs the
    decorator (an edited kwarg lands as a recompile of the def) updates
    the registered window's config IN PLACE — same name, same window,
    the new kwargs on the next frame — instead of registering a second
    root."""
    def wrap(fn):
        if _embedded_app_state.get() is not None:
            return fn
        boot(app_id)
        name_app(app_name)
        try:
            source = inspect.getsourcefile(inspect.unwrap(fn))
        except TypeError:
            source = None
        _register_editable(source)
        config = dict(name=name or fn.__name__, width=int(width), height=int(height), on_close=on_close,
                      view_kwargs=view_kwargs, settings=None)
        for index, (registered, existing) in enumerate(_ROOTS):
            if existing['name'] == config['name']:
                config['settings'] = _app_settings(settings, config['name'], existing.get('settings'))
                existing.update(config)        # the live config object: the body reads it
                if not _state['ran']:
                    _ROOTS[index] = (fn, existing)
                break
        else:
            config['settings'] = _app_settings(settings, config['name'], None)
            _ROOTS.append((fn, config))
        if not _state.get('hooked') and _state.get('native_host') is None:
            _state['hooked'] = True
            _hook_main_return()
        return fn
    return wrap(fn) if fn is not None else wrap


def _app_settings(values, window_name, existing):
    """The window's AppSettings for the decorator's `settings=` dict, loaded
    from the app's settings file (app_settings.py): None without one. A
    re-decoration (hotswap) that passes the SAME dict keeps the existing
    object — its window state, its loaded values — and a new dict is
    loaded afresh."""
    if values is None:
        return None
    if existing is not None and existing.values is values:
        return existing
    from meltygui.core.runtime.app_settings import AppSettings, settings_path
    return AppSettings(values, window_name, settings_path(_state['app_id']))


def _root_body(fn, name, view_kwargs=None, config=None):
    """The window's body. A plain function draws inline into the surface
    root (its filling view sizes itself to the window). A RENDER FUNC (the
    @window playgrounds: `@glfw_window` over `@render_func`, the direct
    swap) is drawn as the window's root view the way the studio draws a
    @window: a meltygui view filling the window, with the background and
    layout context its children (draw_rows, draw_any, fields) expect —
    minus the closable chrome, which the OS window provides.

    Experimental @gui roots use a private per-surface native owner instead of
    the render_func root adapter. The OS surface owns that owner's teardown.

    ``config`` is the root's LIVE registration (the dict in _ROOTS): a
    render-func body reads its `view_kwargs` on every frame, so a
    re-decoration (a hotswapped `@glfw_window(tint=...)` edit) reaches the
    open window; without it `view_kwargs` is fixed."""
    def current_kwargs():
        source = config.get('view_kwargs') if config is not None else view_kwargs
        return dict(source or {})
    if hasattr(fn, '__gui_definition__'):
        from meltygui.core.rendering import gui_compat
        if gui_compat.enabled():
            # Path-finding: a native root under the bridge can call legacy views.
            return lambda surface: gui_compat.draw_native_root(surface, fn, current_kwargs())
        from meltygui.core.rendering.gui_window_prototype import draw_gui_surface
        return lambda surface: draw_gui_surface(surface, fn, current_kwargs())
    if hasattr(fn, '__render_func__'):
        from meltygui.core.rendering import gui_compat
        if gui_compat.enabled():
            # Path-finding: the legacy root runs under the Rust retained host.
            return lambda surface: gui_compat.draw_root(
                surface, lambda: _draw_root(fn, name, **current_kwargs()))
        return lambda surface: _draw_root(fn, name, **current_kwargs())
    if current_kwargs().get('tint') is None and config is None:
        return lambda surface: fn()

    def tinted(surface):
        # The body runs under the decorator's tint (what draw_bg and the
        # style colours read), and after - the same push/restore the
        # wrapper does around a tinted view. Read per frame: a live tint
        # edit (anywhere.live_apply) or a re-decoration changes the config.
        tint = current_kwargs().get('tint')
        if tint is None:
            fn()
            return
        from meltygui.core.melty import Melty
        previous = Melty.style_manager.get_tint()
        Melty.style_manager.set_imgui_tint(*tint[:4])
        try:
            fn()
        finally:
            Melty.style_manager.set_imgui_tint(*previous)
    return tinted


def _searchable_body(body, config=None):
    """The root body plus the app's global search (app_search.draw: a no-op
    unless meltygui.global_search enabled it and this is its window), drawn
    AFTER the body so the search window floats above the root, and the
    window's settings window (`@glfw_window(settings=...)`, read off the
    LIVE config each frame so a hotswapped decorator reaches it): its
    lifecycle call runs every frame, as a closable window's must."""
    def searchable(surface):
        body(surface)
        from meltygui.core.runtime.extensions import call
        from meltygui.editor.source_preview import draw_pending_preview
        draw_pending_preview()
        call('root_draw', surface)
        call('hosted_roots', surface)     # legacy apps hosted in @gui views (gui_module.draw_legacy)
        settings = config.get('settings') if config is not None else None
        surface.settings = settings
        if settings is not None:
            settings.draw()
    return searchable


def _draw_root(fn, name, value=None, **kwargs):
    """Draw the render func ``fn`` as the window's root view, filling it:
    what `@glfw_window` over `@render_func` does each frame. ``value`` is
    the view's input value (None: the view owns its state); ``kwargs`` are
    the decorator's view kwargs. ``with_header=draw_header`` puts the meltygui
    header in the chrome row beside the window controls
    (surface_frame.root_view_kwargs)."""
    from meltygui.core.windowing.surface_frame import root_view_kwargs
    # A closable meltygui window (the studio's Mode.MODE_WINDOW), pinned to
    # the surface: layouts (draw_rows / draw_columns) register their
    # children on the enclosing view, so the root must be one.
    return fn(value, **root_view_kwargs(name or fn.__name__, **kwargs))


# Lever: the sys.monitoring tool slots the implicit start may take (the first free one;
# 0-2 and 5 are the debugger's, coverage's, the profiler's and the optimizer's).
_START_TOOLS = (3, 4)


def _main_frame():
    """The main module's top level frame under the caller, or None when it is not on the stack."""
    frame = sys._getframe(2)
    while frame is not None and not (frame.f_globals.get('__name__') == '__main__'
                                     and frame.f_code.co_name == '<module>'):
        frame = frame.f_back
    return frame


def _hook_main_return():
    """Start the loop when the main module's top level returns, so a script
    is just decorated functions. sys.monitoring watches that one code object
    for its return: it costs nothing elsewhere and works beside a debugger's
    tracer. An exception leaving the module is not a return and starts nothing.
    Python 3.11, or no free tool slot: `_trace_main_return`."""
    frame = _main_frame()
    if frame is None:
        return
    monitoring = getattr(sys, 'monitoring', None)
    tool = next((tool for tool in _START_TOOLS if monitoring.get_tool(tool) is None), None) if monitoring else None
    if tool is None:
        return _trace_main_return(frame)
    code = frame.f_code

    def returned(returning, offset, value):
        if returning is not code or sys._getframe(1) is not frame:
            return
        _unhook_main_return()
        # A monitoring callback suppresses monitoring and tracing while it runs:
        # call_tracing gives the loop both back, so breakpoints in views work.
        sys.call_tracing(run, ())

    monitoring.use_tool_id(tool, 'meltygui-start')
    monitoring.register_callback(tool, monitoring.events.PY_RETURN, returned)
    monitoring.set_local_events(tool, code, monitoring.events.PY_RETURN)
    _state['start_tool'] = (tool, code)


def _trace_main_return(frame):
    """The same start through a local trace function on the main frame (tracing
    has to be enabled globally for it to fire; the global one declines every
    other frame, and line events are off, so the cost is one call per function
    call until the module ends). Declines when a debugger already traces;
    ``run()`` then has to be called explicitly."""
    if sys.gettrace() is not None:
        return
    state = {'failed': False}

    def local(fr, event, arg):
        if event == 'exception':
            state['failed'] = True
        elif event == 'return':
            sys.settrace(None)
            fr.f_trace = None
            _state['hooked'] = False
            if not state['failed']:
                # Tracing is suppressed inside a trace callback: call_tracing gives it back.
                sys.call_tracing(run, ())
        return local

    _state['tracer'] = lambda fr, event, arg: None
    sys.settrace(_state['tracer'])
    frame.f_trace_lines = False
    frame.f_trace = local


# --- the loop -----------------------------------------------------------------------
def _unhook_main_return():
    """Drop the implicit start hook: the loop is starting, by the hook or by ``run()``.
    The trace fallback must not outlive this: global tracing costs a callback
    per Python call, and a script that calls run() itself never returns from
    its module while the loop runs (draw_text 26 ms for an empty line, the
    chat window at 7 fps, 09-12)."""
    if not _state.get('hooked'):
        return
    _state['hooked'] = False
    started = _state.pop('start_tool', None)
    if started is not None:
        tool, code = started
        monitoring = sys.monitoring
        monitoring.set_local_events(tool, code, 0)
        monitoring.register_callback(tool, monitoring.events.PY_RETURN, None)
        monitoring.free_tool_id(tool)
        return
    if sys.gettrace() is not _state.get('tracer'):
        return                      # a debugger's tracer, not ours: leave it
    sys.settrace(None)
    frame = sys._getframe(1)
    while frame is not None:
        if frame.f_globals.get('__name__') == '__main__' and frame.f_code.co_name == '<module>':
            frame.f_trace = None
        frame = frame.f_back


def _process_events(timeout=None):
    """Dispatch OS events at a point where a refresh may safely draw.

    Cocoa can stay inside this call for a whole native resize gesture.
    Window creation, pending geometry writes and rendering are outside it.
    """
    import meltygui.core.windowing.window_api as glfw
    _state['processing_events'] = True
    try:
        if timeout is None:
            glfw.poll_events()
        else:
            glfw.wait_events_timeout(timeout)
    finally:
        _state['processing_events'] = False
    # Exceptions cannot cross GLFW's ctypes callback boundary. Raise them
    # back in the app loop, whose finally skips saving a failed session.
    error = _state.pop('refresh_error', None)
    if error is not None:
        raise error


def refresh_surface(surface):
    """Present fresh content while Cocoa owns the native resize event loop.

    Only draw between ordinary frames, on the render thread. A refresh
    emitted by a resize or swap during this frame stays queued. Creation,
    destruction and event polling remain in the outer loop.
    """
    if (sys.platform != 'darwin' or not _state.get('processing_events')
            or _state.get('refreshing') or _state['failed']
            or surface.closed or surface.frames == 0):
        return
    import meltygui.core.windowing.window_api as glfw
    import meltygui_imgui as imgui
    from meltygui.core.melty import Melty
    from meltygui.core.windowing import glfw_utils
    if threading.get_ident() != glfw_utils._render_thread_id:
        return
    previous_gl, previous_imgui = glfw.get_current_context(), imgui.get_current_context()
    _state['refreshing'] = True
    try:
        if surface.wants_frame():
            Melty.app_tick += 1
            surface.frame()
            # Mark children against THIS tick before the outer loop advances
            # again. Their actual native-window teardown stays outside GLFW.
            _close_stale_children()
    except Exception as error:
        _state['failed'] = True
        _state['refresh_error'] = error
    finally:
        # The Surface callback wrapper restores per-window Python state;
        # rendering also switched GL/ImGui, which ordinary input never does.
        glfw.make_context_current(previous_gl)
        imgui.set_current_context(previous_imgui)
        _state['refreshing'] = False


def run():
    """Open every registered window and run until the last one closes."""
    if _embedded_app_state.get() is not None:
        return
    if _state['ran']:
        return
    _unhook_main_return()
    _state['ran'] = True
    if not _state['booted']:
        boot()
    native_host = _state.get('native_host')
    if native_host is not None:
        native_host.start()
        return
    import meltygui.core.windowing.window_api as glfw
    _wait_imports()
    _init_melty()
    from meltygui.core.melty import Melty
    from meltygui.core.windowing.surface import Surface, root_surface_state
    from meltygui.core.runtime.extensions import call
    if _ROOTS:
        call('root_ready', _ROOTS[0][1]['name'])
    for fn, kw in _ROOTS:
        view_kwargs = kw.get('view_kwargs') or {}
        # A plain-function body draws straight onto the surface, so its
        # decorator tint is the surface's; a render-func body gets its
        # kwargs from _draw_root and sits on the default ground.
        ground_tint = None if hasattr(fn, '__render_func__') else view_kwargs.get('tint')
        surface = Surface(kw['name'], _searchable_body(_root_body(fn, kw['name'], view_kwargs, config=kw), kw),
                          width=kw['width'], height=kw['height'], tint=ground_tint, on_close=kw.get('on_close'),
                          state=root_surface_state(Surface.session,
                                                   f'{fn.__module__}.{fn.__qualname__}', kw['name']))
        surface.settings = kw.get('settings')
    mark(f'{len(Surface.all)} window(s) created')
    # Input recording (MELTY_RECORD_INPUT / Toggles.InputRecording.record_on_launch):
    # from the first frame, so a crashing session is on disk up to the crash.
    import meltygui.core.automation.input_recording_core as input_recording_core
    input_recording_core.start_on_launch()
    import meltygui.core.windowing.glfw_utils as glfw_utils
    glfw_utils._render_thread_id = threading.get_ident()
    bench = os.environ.get('MELTY_BENCH')
    first = True
    frames = 0
    frametime = [] if os.environ.get('MELTY_FRAMETIME') else None
    glfw_utils.request_render()
    try:
        while Surface.all:
            # Read input as late as the compositor's schedule allows, so the frame shows what the pointer does now.
            glfw.pace(glfw_utils._needs_render.is_set)
            _process_events()
            # What threads without the interpreter queued: each becomes its cache's wake, which asks for the frame.
            glfw_utils.drain_wakes()
            _open_requested_children()
            # A frame only on a request (request_render: the input layer's
            # callbacks, Surface's focus/resize/close hooks, animations via
            # frames_left, post-render rendering, a window / white flag), as in
            # the studio's loop; an idle app blocks in wait_events. The flag
            # is cleared BEFORE the frame so a request made mid-frame
            # remains for the next iteration. app_tick advances only with a
            # frame: a child not drawn in a TICK closes (_close_stale_children).
            # Only the windows the requests were for draw (Surface.wants_frame):
            # a clean one keeps its last buffer on screen, no frame, no swap.
            if glfw_utils._needs_render.is_set():
                glfw_utils._needs_render.clear()
                Melty.app_tick += 1
                frames += 1
                started = time.perf_counter() if frametime is not None else 0.0
                drawn = []
                for surface in list(Surface.all):
                    # Asked at its turn: a request an earlier window's frame
                    # made of this one (a parent's new value) draws this tick.
                    if surface.closed or not surface.wants_frame():
                        continue
                    drawn.append(surface.title)
                    try:
                        surface.frame()
                    except Exception:
                        _state['failed'] = True
                        raise
                if frametime is not None:
                    # MELTY_FRAMETIME=1 prints a line per frame with the render
                    # thread's time for it (the budget for 120 fps is 8.3 ms) and the
                    # windows that drew in it (the others were clean: wants_frame).
                    spent = (time.perf_counter() - started) * 1000
                    print(f'meltygui: frame {frames} {spent:.1f} ms  drew {drawn}', flush=True)
                _close_stale_children()
            for surface in list(Surface.all):
                _present_children(surface)
            for surface in list(Surface.all):
                if surface.closed:
                    _note_closed(surface)
                    surface.destroy()
            # A window whose first frame waits for its fonts has nothing on screen yet (Surface.held).
            if first and Surface.all and not any(surface.held for surface in Surface.all):
                first = False
                _first_frame_presented(Surface.all)
                if bench:
                    break
            if glfw_utils._needs_render.is_set():
                continue
            # glfw.wait_events also returns for events not asked for (on
            # Hyprland the NVIDIA EGL driver's per-swap wl_buffer teardown is
            # posted on the event queue), hence the gate above. Children
            # follow their parent through the geometry feed, a child that
            # requests nothing: poll while any exist. The idle wait is
            # bounded so a signal (Ctrl+C) gets a turn: Python runs its
            # handler between bytecodes, never inside a blocked OS call.
            _process_events(1 / 60 if any(s.children for s in Surface.all) else 1.0)
    finally:
        _debug(f'{frames} frames rendered')
        # The window system goes below: threads without the interpreter stop rousing its event wait.
        glfw_utils.close_wakes()
        input_recording_core.stop_on_exit()
        # Standalone apps do not run Melty.cleanup. Cocoa's file watcher
        # must stop before interpreter teardown, even after a failed frame.
        from meltygui.core.melty import FileWatch
        FileWatch.stop()
        checkpoint()
        for surface in list(Surface.all):
            surface.destroy()
        glfw.terminate()


def checkpoint():
    """Persist the current app without closing its surfaces or interpreter.

    Native hosts call this on the render thread between frames before the
    app is suspended; mobile processes may disappear without an exit callback.
    The desktop exit uses the same save order: pending source edits, the
    `@save` classes (app_save.py: each into its pickle, or into its source),
    the session, settings, launch overrides. Return False if the runtime has
    failed or a persistence write failed; a failed runtime keeps the last
    good files instead of overwriting them. Pending source-save exceptions propagate.
    """
    if _state['failed']:
        return False
    window_utils = sys.modules.get('meltygui.core.windowing.glfw_utils')
    render_thread = getattr(window_utils, '_render_thread_id', None)
    if render_thread is not None and render_thread != threading.get_ident():
        raise RuntimeError('Application checkpoints must run on the render thread between frames')
    _flush_pending_saves()
    # After the pending saves: a `@save(to_code=True)` class is written into the file as they left it.
    import meltygui.core.runtime.app_save as app_save
    classes_saved = app_save.write()
    session_saved = _save_session()
    settings_saved = _save_settings()
    from meltygui.core.runtime import launch_override
    overrides_saved = launch_override.flush()
    return classes_saved and session_saved and settings_saved and overrides_saved


def _flush_pending_saves():
    """Write the edits the file hosts hold. A code_file_io host's save is
    the studio's deferred model: each edit queues into PendingSave (in
    memory) and the disk write happens at apply_all_saves, which the studio
    runs from Melty.shutdown. An app that draws such hosts (the code editor)
    exits through here, so flush here too — before the surfaces go, while
    the imgui context the codecs' notifications expect is still alive. A
    failed frame skips it: nothing written from a broken state. An app that
    never loaded the code stack (pending_save.py rides it) has nothing
    pending, and does not load it now."""
    pending_save = sys.modules.get('meltygui.editor.pending_save')
    if pending_save is None or not pending_save.PendingSave.pending_saves:
        return
    PendingSave = pending_save.PendingSave
    _debug(f'flushing {len(PendingSave.pending_saves)} pending save(s)')
    PendingSave.apply_all_saves()


def _save_settings():
    """Write every window's settings dict (app_settings.AppSettings.save):
    the exit backstop behind the save-on-edit, so a value the app changed
    itself lands too. Skipped after a failed frame like the session."""
    saved = True
    for fn, kw in _ROOTS:
        settings = kw.get('settings')
        if settings is not None:
            if settings.save() is None:
                saved = False
    return saved


def _save_session():
    """Persist the draw states (app_session.save) — the studio's exit save,
    for an app. Skipped after a failed frame like the pending saves: a
    broken state must not replace the last good session."""
    session = _state.get('session')
    if session is None:
        return True
    surfaces = sys.modules.get('meltygui.core.windowing.surface')
    for surface in surfaces.Surface.all if surfaces is not None else ():
        if surface._gui_prototype is not None:
            surface._gui_prototype.prepare_save()
    import meltygui.core.runtime.app_session as app_session
    path = app_session.save(session, _state['app_id'])
    _debug(f'session saved to {path}' if path else 'session save failed')
    return path is not None


def _open_requested_children():
    """Child surfaces the render wrapper asked for (glfw_window=True) since
    the last tick: Melty.surface_requests, filled by surface_window_request."""
    from meltygui.core.melty import Melty
    from meltygui.core.windowing.surface import Surface
    requests = Melty.surface_requests
    while requests:
        req = requests.pop(0)
        parent = req.parent_surface
        if parent is None or parent not in Surface.all or req.surface is not None or req.closed:
            continue
        ds = req.draw_state
        size = req.window_size
        child = Surface(req.name, _child_body(req), width=size[0], height=size[1],
                        parent=parent, draw_state=ds)
        child.request = req
        req.surface = child
        _debug(f'child surface {child.title!r} of {parent.title!r} size={size}')


def _child_body(req):
    def body(surface):
        from meltygui.core.melty import Melty
        Melty.draw_surface_root(req, surface)
    return body


def _close_stale_children():
    """Immediate mode: a child whose glfw_window=True call was not made
    this tick closes (its parent stopped drawing it); the next call
    reopens it."""
    from meltygui.core.melty import Melty
    for req in list(Melty.surface_windows.values()):
        child = req.surface
        parent = req.parent_surface
        if parent is not None and parent.drawn_tick != Melty.app_tick:
            continue        # its parent skipped this tick (Surface.wants_frame): the call was not due
        if child is not None and req.tick != Melty.app_tick:
            child.closed = True
            child.stale = True


def _note_closed(surface, *, user_closed=True):
    """A surface on its way out. An OS close of a child (the title bar's
    X, the compositor) leaves its request CLOSED: the parent's calls
    return (False, None) from then on, as a closed meltygui window's do. A
    stale child (not drawn this tick) just drops its surface."""
    req = surface.request
    if req is not None:
        req.surface = None
        if not getattr(surface, 'stale', False):
            was_closed = req.closed
            req.closed = True
            if req.draw_state is not None:
                from meltygui.core.windowing.window_visibility import native_user_window_closed
                if user_closed and not was_closed:
                    native_user_window_closed(req.draw_state, True)
                req.draw_state.closed = True
    for child in list(surface.children):
        _note_closed(child, user_closed=False)


ACK_TIMEOUT_S = 0.5


def _debug(msg):
    if os.environ.get('MELTY_DEBUG'):
        print(f'[app] {msg}', flush=True)


def _present_children(parent):
    """Children follow their parent exactly as nested meltygui windows do:
    the request's window_pos is the parent-relative offset. Each tick the
    child's target rect = the parent's screen rect (geometry feed) + the
    offset, sent to the compositor when it differs from what was last
    sent (Hyprland). A child the USER dragged — its feed rect moved while
    the parent's did not, once our own last placement was acknowledged —
    adopts the new offset, unless window_pos= pinned it. GNOME: rects are
    read but never sent."""
    if not parent.children:
        return
    import meltygui.core.windowing.window_api as glfw
    import meltygui.core.windowing.geometry_feed as geometry_feed
    import meltygui.core.windowing.titlebar as titlebar
    import meltygui.core.windowing.wayland_move as wayland_move
    prect = geometry_feed.surface_rect(parent.title)
    if prect is None:
        return
    now = time.monotonic()
    parent_moved = parent.seen_rect is not None and tuple(prect[:2]) != tuple(parent.seen_rect[:2])
    parent.seen_rect = prect
    for child in list(parent.children):
        req = child.request
        if req is None or child.window is None:
            continue
        # Retry a missing relationship, including surfaces created before
        # the set_parent fix was hotswapped into the running app.
        if (getattr(child, 'toplevel', None) and parent.toplevel
                and not getattr(child, 'parent_linked', False)):
            child.parent_linked = wayland_move.set_parent(child.toplevel, parent.toplevel)
        crect = geometry_feed.surface_rect(child.title)
        child_moved = (crect is not None and child.seen_rect is not None
                       and tuple(crect[:2]) != tuple(child.seen_rect[:2]))
        child.seen_rect = crect
        if child.await_ack and child.last_sent_rect is not None:
            if (crect is not None and tuple(crect[:2]) == tuple(child.last_sent_rect[:2])) \
                    or now - child.sent_at > ACK_TIMEOUT_S:
                child.await_ack = False
                child_moved = False          # that was our placement landing
        if (child_moved and not parent_moved and not req.pinned and not child.await_ack
                and child.last_sent_rect is not None):
            req.window_pos = (crect[0] - prect[0], crect[1] - prect[1])
            from meltygui.core.windowing.window_visibility import native_user_window_position
            native_user_window_position(req.draw_state, req.window_pos)
            _debug(f'child {child.title!r} dragged: offset now {req.window_pos}')
        pos = req.window_pos
        width, height = glfw.get_window_size(child.window)
        if geometry_feed.hypr_honors_geometry():
            # The box is the CONTENT: the surface less the shadow inset.
            child.activate()
            inset = int(titlebar.window_inset())
            width, height = max(1, width - 2 * inset), max(1, height - 2 * inset)
        target = (int(prect[0] + pos[0]), int(prect[1] + pos[1]), int(width), int(height))
        # Following a parent's POSITION only. Reissuing GLFW's size
        # through the compositor races pending edge-solver commits and
        # turns an ordinary resize into a second, foreign resize.
        if child.last_sent_rect is None or target[:2] != child.last_sent_rect[:2]:
            if crect is not None and tuple(crect[:2]) == target[:2]:
                child.last_sent_rect = target       # already there
            elif geometry_feed.place_window(child.title, target, resize=False,
                                            initial=child.last_sent_rect is None):
                # Initial placement is applied with the next buffer commit,
                # even if this child would otherwise have no reason to draw.
                if child.last_sent_rect is None:
                    child.request_frame()
                _debug(f'place {child.title!r} at {target} (parent {prect[:2]} + {pos})')
                child.last_sent_rect = target
                child.await_ack = True
                child.sent_at = now


# Window input -----------------------------------------------------------------------------
_MODS = {'ctrl': 2, 'control': 2, 'shift': 1, 'alt': 4, 'super': 8, 'meta': 8}


def pressed(combo):
    """Edge-triggered ``'ctrl+s'``-style check against this frame's key
    events of the active window (GLFW press + repeat, so a held chord
    repeats). Modifiers must match exactly."""
    import meltygui.core.windowing.window_api as glfw
    from meltygui.core.melty import Melty
    parts = [p.strip().lower() for p in combo.split('+') if p.strip()]
    mods = 0
    key = None
    for p in parts:
        if p in _MODS:
            mods |= _MODS[p]
        else:
            key = getattr(glfw, 'KEY_' + p.upper(), None)
            if key is None:
                raise ValueError(f'unknown key in {combo!r}: {p}')
    mask = 0xF
    return any(k == key and (m & mask) == mods for k, m in Melty.frame_key_events)


def content_size():
    """The (width, height) a root-level view fills in the active window."""
    from meltygui.core.melty import Melty
    return Melty.root_fill
