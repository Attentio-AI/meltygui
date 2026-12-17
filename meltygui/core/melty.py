import os
import sys
import threading as _threading
import time
import types
from collections import deque

import meltygui.core.windowing.window_api as glfw
import meltygui_imgui as imgui

from meltygui.core.diagnostics.notifications import draw_notifications
from meltygui.core.diagnostics.notifications import notify
import meltygui.core.windowing.glfw_utils as glfw_utils
from meltygui.core.rendering.core_decoration import Core
from meltygui.core.cache.invalidation_tracker import Note

from meltygui.core.runtime.background import Background
from meltygui.core.runtime.toggles import Toggles
from meltygui.core.runtime.toggles import Counters
from meltygui.core.styling.fonts import Font
from meltygui.core.styling.fonts import detect_auto_scale
from meltygui.core.styling.style_core import ImGuiStyleManager
from meltygui.core.input.input_handler import InputHandler
from meltygui.core.input.input_handler import EventAction
from meltygui.core.input.pynput_backend import ImGuiBackend
from meltygui.core.input.pynput_backend import GlfwQueueBackend
import meltygui.core.input.space_mouse as space_mouse
from meltygui.core.windowing.glfw_utils import request_render
from meltygui.core.windowing.glfw_utils import print_stack_trace
from meltygui.core.windowing.glfw_utils import clamp_ui_scale
from meltygui.core.diagnostics.perf_trace import trace as _ptrace


_MOUSE_INPUTS = frozenset({'left_mouse', 'right_mouse', 'middle_mouse',
                           'cursor', 'scroll_y', 'scroll_x'})


import hashlib
import difflib
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileModifiedEvent


class FileWatch:
    _start_lock = _threading.Lock()
    if sys.platform == 'ios':
        from meltygui.core.files.ios_file_observer import IOSFileObserver
        observer = IOSFileObserver()
    else:
        observer = Observer()
    handler = FileSystemEventHandler()
    # Every directory events are expected from (by any means) - what the
    # debug logs call "scheduled"; NOT one emitter each: see watch_dir.
    _watched_dirs = set()
    # Recursive roots (watch_recursive) and the per-dir emitters (watch_dir)
    # this class actually scheduled on the observer. watchdog's inotify
    # backend opens a separate inotify INSTANCE per scheduled watch, and the
    # kernel caps instances per user (fs.inotify.max_user_instances, 128 by
    # default - shared with every other app). A per-dir emitter under a
    # recursive root is pure waste (duplicate events + an instance), so
    # watch_dir skips it and watch_recursive retires any it supersedes.
    _recursive_roots = set()
    _dir_watches = {}          # dirpath → ObservedWatch (own emitters only)
    path_to_draw_states = {}   # path → set of draw_states
    draw_state_to_path = {}
    _ds_hashes = {}            # draw_state → hash (per-view, not per-path)
    _ds_suppress_until = {}    # id(ds) → monotonic time until which to suppress dispatch
    _file_contents = {}
    _path_hash_cache = {}      # resolved path → (mtime, md5); avoids re-reading unchanged files
    _self_write_hashes = {}    # resolved path → md5 of the last IN-PROCESS write (any view)
    _self_write_text = {}      # resolved path → full text of that write (in-process reload, no disk read)
    output_debug_diff = False
    _write_suppress_window = 1.0  # seconds - for truncate+write event pairs from write_text
    # Listeners receive every path on the observer thread. Keep them nonblocking.
    global_listeners = []
    # Resolved absolute paths of every project .py file registered by
    # watch_project_files - files watched for EXTERNAL-change tracking even
    # though no view has loaded them. Membership drives the baseline re-read
    # in _on_event (view-less files have no reader to repopulate code_cache
    # after an event pops it, so we re-read here or the SECOND external edit
    # would have no diff baseline).
    project_tracked = set()

    @classmethod
    def _covered(cls, dirpath):
        """Is `dirpath` (resolved str) under one of the recursive roots?"""
        for root in cls._recursive_roots:
            if dirpath == root or dirpath.startswith(root + os.sep):
                return True
        return False

    @classmethod
    def _polling_fallback(cls, error):
        """Keep registered watches and listeners when native watch limits are hit."""
        import errno
        from watchdog.observers.polling import PollingObserver
        # inotify runs out of instances / watches; ReadDirectoryChangesW fails with
        # Windows error codes no errno names (a network or removable folder).
        recoverable = os.name == "nt" or error.errno in (errno.EMFILE, errno.ENFILE, errno.ENOSPC)
        if not recoverable or isinstance(cls.observer, PollingObserver):
            raise error
        previous = cls.observer
        # Startup can fail after starting some emitters. Stop all of them,
        # including when the observer's dispatcher never started.
        previous.stop()
        if previous.is_alive():
            previous.join()
        observer = PollingObserver()
        for root in cls._recursive_roots:
            observer.schedule(cls.handler, root, recursive=True)
        watches = {path: observer.schedule(cls.handler, path, recursive=False)
                   for path in cls._dir_watches}
        cls.observer = observer
        cls._dir_watches = watches
        observer.start()
        print(f"FileWatch: native watch limit reached ({error}); using polling", flush=True)

    @classmethod
    def _schedule(cls, path, *, recursive):
        try:
            return cls.observer.schedule(cls.handler, path, recursive=recursive)
        except OSError as error:
            cls._polling_fallback(error)
            return cls.observer.schedule(cls.handler, path, recursive=recursive)

    @classmethod
    def watch_dir(cls, dirpath):
        """Make sure events arrive for files in `dirpath` (resolved str):
        a no-op when a recursive root already covers it, else one
        non-recursive emitter. Native resource limits switch to polling;
        returns False if the directory still cannot be watched."""
        dirpath = str(dirpath)
        if dirpath in cls._watched_dirs:
            return True
        if cls._covered(dirpath):
            cls._watched_dirs.add(dirpath)
            return True
        try:
            cls._dir_watches[dirpath] = cls._schedule(dirpath, recursive=False)
        except OSError as e:
            print(f"FileWatch: cannot watch {dirpath}: {e}")
            return False
        cls._watched_dirs.add(dirpath)
        return True


    @classmethod
    def watch_recursive(cls, root):
        """One recursive emitter over `root` (resolved str) — a single
        inotify instance for the whole tree — retiring any per-dir emitters
        it now covers (their dirs stay in _watched_dirs: still watched)."""
        root = str(root).rstrip(os.sep) or os.sep
        if root in cls._recursive_roots:
            return True
        try:
            cls._schedule(root, recursive=True)
        except OSError as e:
            print(f"FileWatch: cannot watch {root} recursively: {e}")
            return False
        cls._recursive_roots.add(root)
        for d, watch in list(cls._dir_watches.items()):
            if cls._covered(d):
                try:
                    cls.observer.unschedule(watch)
                except Exception:
                    pass
                cls._dir_watches.pop(d, None)
        return True

    @classmethod
    def watch_project_files(cls, root=None):
        """Register every project .py file the way a code view's
        register_draw_state does — schedule its directory on the observer and
        baseline its text in Melty.code_cache — minus the per-draw_state
        dispatch state (no view exists). This is what lets ExternalChanges /
        recompile_external_changes see edits to files the studio never opened:
        _on_event's diff baseline is the popped code_cache entry, so an
        unwatched or uncached file's external edit was invisible before.

        Idempotent and cheap on re-run (dirs dedupe via _watched_dirs; only
        uncached files are read), so recompile calls it again to pick up
        files/dirs created since startup. One-time O(project) read on first
        call — run it off the render thread."""
        from meltygui.code.fileref import _PROJECT_ROOT
        root = Path(root or _PROJECT_ROOT).resolve()
        skip = {"__pycache__", "venv", ".venv", "venv-backup", "node_modules",
                "build", "dist", "resources", "tests"}
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames
                           if d not in skip and not d.startswith(".")]
            pys = [f for f in filenames if f.endswith(".py")]
            if not pys:
                continue
            if not cls.watch_dir(dirpath):
                continue
            for f in pys:
                resolved = os.path.join(dirpath, f)
                cls.project_tracked.add(resolved)
                if resolved not in Melty.code_cache:
                    try:
                        Melty.read_code(resolved)
                    except Exception:
                        pass

    @classmethod
    def unwatch_dir(cls, dirpath):
        """Retire the per-dir emitter `watch_dir` scheduled for `dirpath`
        (a no-op for a dir a recursive root covers, or one never watched).
        A browser that walks directories must give each one back, or it
        eats an inotify instance per visit (the 128-per-user cap)."""
        dirpath = str(dirpath)
        cls._watched_dirs.discard(dirpath)
        watch = cls._dir_watches.pop(dirpath, None)
        if watch is not None:
            try:
                cls.observer.unschedule(watch)
            except Exception as e:
                print(f"FileWatch: cannot unwatch {dirpath}: {e}")

    @classmethod
    def start(cls):
        # Idempotent: the studio starts it from Melty.init; a @glfw_window
        # app starts it from the first view that watches a directory.
        with cls._start_lock:
            if cls.observer.is_alive():
                return
            cls.handler.on_modified = cls._on_event
            cls.handler.on_created = cls._on_event
            cls.handler.on_moved = cls._on_moved
            cls.handler.on_deleted = cls._on_deleted
            cls.handler.on_overflow = cls._on_overflow
            try:
                cls.observer.start()
            except OSError as error:
                cls._polling_fallback(error)

    @classmethod
    def _on_overflow(cls, root, recursive):
        """Recover a bounded native event buffer using only already-held files."""
        prefix = root.rstrip(os.sep) + os.sep
        paths = set(Melty.code_cache) | set(cls.path_to_draw_states) | set(cls.project_tracked)
        for path in paths:
            path = str(path)
            if path == root or (path.startswith(prefix) if recursive else os.path.dirname(path) == root):
                cls._on_event(FileModifiedEvent(path))

    @classmethod
    def _on_deleted(cls, event):
        """A deletion reaches the global listeners only (a directory
        listing wants it); the per-draw_state dispatch is for content
        changes of files views hold, which a deletion is not."""
        for listener in list(cls.global_listeners):
            try:
                listener(event.src_path)
            except Exception:
                pass

    @classmethod
    def _on_moved(cls, event):
        # Editors that save via atomic rename (write .tmp → os.replace target)
        # never fire on_modified for the target - only a MOVED event whose
        # dest_path is the real file. Route it through _on_event as a normal
        # modification of the destination so those saves aren't invisible.
        dest = getattr(event, "dest_path", None)
        if dest:
            cls._on_event(types.SimpleNamespace(src_path=dest))

    @classmethod
    def _get_hash(cls, path):
        # Cache by (path, mtime): register_draw_state hashes the file to set a
        # baseline, and can be called repeatedly during frame. Reading + MD5'ing
        # the whole file every time is what made typing in large files stall.
        # While typing the file isn't written (mtime unchanged) so we return the
        # cached digest; a save bumps mtime so a re-read exactly once.
        try:
            mtime = Path(path).stat().st_mtime
        except OSError:
            return None
        cached = cls._path_hash_cache.get(path)
        if cached is not None and cached[0] == mtime:
            return cached[1]
        try:
            with open(path, 'rb') as f:
                digest = hashlib.md5(f.read()).hexdigest()
        except OSError:
            return None
        cls._path_hash_cache[path] = (mtime, digest)
        return digest

    @classmethod
    def _read_text(cls, path):
        try:
            with open(path, 'r') as f:
                return f.readlines()
        except (OSError, UnicodeDecodeError):
            return []

    @classmethod
    def _on_event(cls, event):
        if Melty.frame_count < 2:
            return
        # Invalidate any cached file text for the changed path so the next read
        # re-reads from disk. Done before the no-draw_states early-return so a
        # sibling file in a watched dir (cached by the symbol index but with no
        # view of its own) is still invalidated. Keyed the same as
        # path_to_draw_states - str(path.resolve) - so event.src_path matches.
        Melty.code_cache.pop(event.src_path, None)
        for listener in list(cls.global_listeners):
            try:
                listener(event.src_path)
            except Exception:
                pass
        draw_states = cls.path_to_draw_states.get(event.src_path)
        if not draw_states:
            return
        new_hash = cls._get_hash(event.src_path)
        if not new_hash:
            return
        now = time.monotonic()
        debug_printed = False
        for ds in list(draw_states):
            # Same-view writes (set_hash_from_content) open a short suppress
            # window. Multiple fs events may fire during one write (e.g. truncate
            # then flush). Within the window we keep _ds_hashes synced with
            # disk but never dispatch - so the view doesn't reload its own
            # write, or intermediate events it never produced.
            if now < cls._ds_suppress_until.get(id(ds), 0):
                cls._ds_hashes[id(ds)] = new_hash
                continue
            if new_hash != cls._ds_hashes.get(id(ds)):
                if cls.output_debug_diff and not debug_printed:
                    old_lines = cls._file_contents.get(event.src_path, [])
                    new_lines = cls._read_text(event.src_path)
                    diff = difflib.unified_diff(
                        old_lines, new_lines,
                        fromfile=f"{event.src_path} (old)",
                        tofile=f"{event.src_path} (new)",
                    )
                    if ''.join(diff):
                        print(''.join(diff))
                    debug_printed = True

                cls._ds_hashes[id(ds)] = new_hash
                cls.dispatch_event_for(ds)

        if cls.output_debug_diff:
            cls._file_contents[event.src_path] = cls._read_text(event.src_path)

    @classmethod
    def register_draw_state(cls, draw_state, path: Path):
        # Early-out BEFORE the resolve - this runs per frame per code view, and
        # path.resolve() is ~30 syscall/GIL round-trips - under a CPU-bound bg
        # thread that stretched frames (2026-07-31 stall sampling). The check
        # never depends on `resolved` (a re-register with a DIFFERENT path
        # also returned here), so hoisting it is behavior-identical.
        if draw_state in cls.draw_state_to_path:
            return
        resolved = str(path.resolve())

        old_path = cls.draw_state_to_path.pop(draw_state, None)
        if old_path:
            ds_set = cls.path_to_draw_states.get(old_path)
            if ds_set:
                ds_set.discard(draw_state)
                if not ds_set:
                    cls.path_to_draw_states.pop(old_path, None)
            cls._ds_hashes.pop(id(draw_state), None)
            cls._ds_suppress_until.pop(id(draw_state), None)
            if not cls.path_to_draw_states.get(old_path):
                cls._file_contents.pop(old_path, None)

        if resolved not in cls.path_to_draw_states:
            cls.path_to_draw_states[resolved] = set()
        cls.path_to_draw_states[resolved].add(draw_state)
        cls.draw_state_to_path[draw_state] = resolved
        cls._ds_hashes[id(draw_state)] = cls._get_hash(resolved)

        if cls.output_debug_diff:
            cls._file_contents[resolved] = cls._read_text(resolved)

        cls.watch_dir(os.path.dirname(resolved))

    @classmethod
    def dispatch_event_for(cls, draw_state):
        # The file moved on disk (often a SIBLING def edited in another window,
        # which moved this one's line span). The codec caches the resolved
        # Address on draw_state._addr_cache keyed by (source, mtime); busting it
        # here forces resolve_address to re-resolve the span the next time this
        # view runs, instead of handing back the stale cached Address. Without
        # this, a sibling edit leaves code_state.address pointing at the OLD span.
        if getattr(draw_state, '_addr_cache', None) is not None:
            draw_state._addr_cache = None

        # Invalidate both the parent window AND this view's own tile. The
        # _addr_cache + code_state live on THIS draw_state, so its tile must
        # re-execute resolve_address - invalidating only the parent window can
        # leave this nested code_file_io tile served from cache (stale address).
        # if draw_state._tile_id is not None:
        #     Melty.cache.invalidate_up(draw_state._tile_id, max_depth=10, force=True)
        # if draw_state.parent_window is not None and draw_state.parent_window._tile_id is not None:
        #     Melty.cache.invalidate_up(draw_state.parent_window._tile_id, max_depth=10, force=True)

        draw_state._external_change = True
        request_render()


    @classmethod
    def set_hash_from_content(cls, path: Path, content: str, draw_state=None):
        """Pre-set hash from known content. Call before write.

        Also opens a brief suppress window on the target draw_state(s) so
        intermediate fs events from the upcoming write (e.g. the open("w")
        truncate before the flush) don't trigger a self-reload.

        If draw_state is given, only update that view's hash — other
        views watching the same path will see the write as an external change.
        Otherwise update all draw_states for the path (old behaviour).
        """
        resolved = str(path.resolve())
        new_hash = hashlib.md5(content.encode()).hexdigest()
        suppress_until = time.monotonic() + cls._write_suppress_window

        # Process-wide record: EVERY in-process save announces its content here
        # (codec.save / _do_save call this right before writing). is_self_write
        # lets a SIBLING view of the same file tell "one of us wrote this" from
        # "an outside program wrote this" - the per-draw_state hash above only
        # covers the writer's own view. The TEXT is recorded alongside the hash
        # so a sibling can reload its span IN-PROCESS (get_self_write_text) with
        # no disk read and no "loaded from disk" event - see code_file_io.
        cls._self_write_hashes[resolved] = new_hash
        cls._self_write_text[resolved] = content

        if draw_state is not None:
            cls._ds_hashes[id(draw_state)] = new_hash
            cls._ds_suppress_until[id(draw_state)] = suppress_until
        else:
            for ds in list(cls.path_to_draw_states.get(resolved, ())):
                cls._ds_hashes[id(ds)] = new_hash
                cls._ds_suppress_until[id(ds)] = suppress_until

        if cls.output_debug_diff:
            cls._file_contents[resolved] = content.splitlines(keepends=True)

    @classmethod
    def is_self_write(cls, path):
        """True when the file's CURRENT on-disk content is the last write made
        by an in-process editor (any code_file_io / _do_save instance) — a
        sibling view syncing through the file, not an outside program. Used to
        reload quietly instead of stamping the "loaded from disk" indication."""
        try:
            resolved = str(Path(path).resolve())
        except OSError:
            return False
        recorded = cls._self_write_hashes.get(resolved)
        if recorded is None:
            return False
        return cls._get_hash(resolved) == recorded

    @classmethod
    def get_self_write_text(cls, path):
        """The exact full text of the last in-process write to `path`, but ONLY
        while the file on disk still holds it (same hash check as is_self_write).
        Returns None when an external write has since landed — the caller then
        falls back to a real disk load. Lets a sibling editor reload its span
        from memory on a self-write instead of re-reading the file."""
        try:
            resolved = str(Path(path).resolve())
        except OSError:
            return None
        recorded = cls._self_write_hashes.get(resolved)
        if recorded is None or cls._get_hash(resolved) != recorded:
            return None
        return cls._self_write_text.get(resolved)

    @classmethod
    def stop(cls):
        """Join native file callbacks before the Python runtime goes away.

        Standalone apps own their save policy and need this resource cleanup
        without importing the code stack or flushing edits from a failed frame.
        """
        cls.observer.stop()
        if cls.observer.is_alive():
            cls.observer.join()

    @classmethod
    def shutdown(cls):
        cls.stop()


_RESOLVED_PATH_MEMO = globals().get("_RESOLVED_PATH_MEMO", {})   # str(path) → resolved key (Melty.read_code)


class RuntimeResource:
    """A Melty class attribute built on its first use and kept from then on.
    The GL-side graphics modules (filter, shaders) stay out
    of the import graph until a frame needs them; meltygui's boot imports
    them on its import thread (core/runtime/app.py) so the first frame
    finds them loaded."""

    def __init__(self, build):
        self.build = build

    def __set_name__(self, owner, name):
        self.name = name

    def __get__(self, instance, owner):
        value = self.build()
        setattr(owner, self.name, value)
        return value


def _build_filter():
    # Importing shaders.py is what registers every built-in @register_shader
    # class (brightness_contrast, normalize_remap, ...) on the registry Filter
    # reads; nothing else imports it.
    import meltygui.graphics.shaders  # noqa: F401
    from meltygui.graphics.filter import Filter
    return Filter()


class Melty:

    draw_state_registry = None
    style_manager: ImGuiStyleManager = None

    focused_ds = None
    text_focused_ds = None
    popover_focused_ds = None

    large_font = None
    font_mgr = None


    # Callables posted from worker threads, drained on the render thread at
    # end_frame (_drain_render_tasks) - for work that must not race a frame
    # in progress, e.g. mutating a live view-model tree that frame walkers
    # iterate. post_to_render wakes the loop, so an idle thread drains promptly.
    _render_tasks = []
    _render_tasks_lock = _threading.Lock()

    filter = RuntimeResource(_build_filter)

    @classmethod
    def default_framebuffer(cls):
        """The framebuffer a frame's draws go to: the fp16 scene target
        (scene_target.py) while a frame is open, else the window's 0. Every
        'bind 0' inside a frame must go through here."""
        if cls.graphics_backend is not None:
            return cls.graphics_backend.scene_framebuffer
        import meltygui.core.graphics.scene_target as scene_target
        return scene_target.framebuffer()


    on_drag = False
    # A 3D-mouse flight is in progress (events/space_mouse.py, set per frame
    # right after its pump). Folded into on_drag below; the gates that poll
    # the mouse buttons directly read this beside them.
    space_mouse_drag = False
    on_scroll = False

    on_scroll_buffer = deque(maxlen=5)


    # Bumped on every REAL scroll_offset change (new_setattr in
    # invalidation_decoration); bumps the DrawState._ancestor_scroll memo so
    # mid-frame scroll deltas invalidate it without per-access parent walks.
    scroll_version = 0

    # Bumped on every REAL change to an attribute absolute positions are
    # computed from (invalidation_decoration.GEOMETRY_ATTRS), on any draw
    # state. It keys DrawState's O(1) abs_left / abs_top cache: an ancestor or
    # pin target moved or resized mid-frame (hand resize, native rebase, edge
    # solve) invalidates every dependent position without per-read walks.
    geometry_version = 0

    # Layer budget: max_layer sizes the overlay channels and shadow-depth
    # normalization; nested_layer_max is the total (blit rank clamp).
    max_depth = 32
    max_layer = 64
    nested_layer_max = 256
    # Paint order rank of the window being drawn: the LAYER term of the z
    # formula (z_pos = paint_rank * max_depth + depth) the tile cache stamps.
    paint_rank = 0
    layer_inc = 1


    glfw_window = None
    # The native host's graphics owner; desktop surfaces retain their GL path.
    # Input remains on ``backend`` below, independently of GPU submission.
    graphics_backend = None
    native_surface = None
    # Input policy for the active host; views branch through Core.melty.is_touch.
    is_touch = False

    @classmethod
    def current_surface(cls):
        """The host that owns the current view, without loading a GL surface on iOS."""
        if cls.native_surface is not None:
            return cls.native_surface
        from meltygui.core.windowing.surface import Surface
        return Surface.active


    # Frameless-window shadow margin (titlebar.window_inset): imgui's viewport
    # is the CONTENT, painted inset by frame_inset px into a framebuffer of
    # framebuffer_size - masks, tiles and filters point at the latter. Both
    # stamped per frame by SplitOverlayRenderer.process_inputs.
    frame_inset = 0
    # The content's top-left in the framebuffer: the margin plus the OS-edge
    # handoff's content shift (titlebar.content_origin); the viewport and
    # the screen→fb transform anchor here.
    frame_origin = (0, 0)
    framebuffer_size = None
    # root_fill: the (w, h) a top-level view fills on the active surface,
    # stamped by Surface.frame and read by the @gui root (surface.py / app.py).
    root_fill = None
    app_tick = 0             # app.py loop iteration


    rosters = {}  # project root -> its symbol roster (model/roster_model.py `project`), created on first use
    cuda_interop = None  # shared CUDA context leases and driver runtime


    channels_split = False
    # Frame stamp of the last OS-window size change seen by the GUI
    # (glbar.on_surface_resized, any backend): a compositor-driven
    # resize when the window's; edge zones hand the drag to the
    # compositor, the grab swallows the button, so no button is down
    # while the configures stream in. resize_gesture_live() counts the
    # OS_RESIZE_SETTLE_S after the last one as part of the gesture so
    # freeze_resize views stay frozen through it and settle once the
    # configures stop (in time, not frames: a drag's configures come at
    # the compositor's pace, a settle frame is cheap, a mid-drag settle is
    # a full re-render).
    os_resize_time = -1000.0
    OS_RESIZE_SETTLE_S = 0.15
    melty_window_stack = []
    depth = 0
    shadow_depth = 0


    last_attr = ""


    vis = None


    # Stable callable identities whose implementation moved to another module.
    relocated_functions = {}

    global_attrs = {}
    bg_color_stack = []
    style_context_root = (0.0, 0.0, 0.0, 1.0)
    dynamic_style_gl = None

    cache = None
    # Read on every invalidation-decorated attribute write
    # (invalidation_decoration): True drops the write's invalidation.
    silence_invalidate = False
    frame_count = 0
    _frame_draw_start = 0.0  # monotonic stamp while a surface owns the render thread
    last_print_invalidate = 0

    # Effect hook: a control publishes an observable, not-undoable effect (a
    # fired button, an expand) to effect_listeners; the input recorder listens
    # (the text is a replay's OCR anchor). No @gui control emits one yet.
    # To listen, append `fn(kind, name, draw_state=None, rect=None, text=None)`.
    effect_listeners = []
    # The input recorder (model/input_recording_model.InputRecorder), one per
    # process: created and connected by core/automation/input_recording_core.py.
    input_recorder = None

    @classmethod
    def effect_hook(cls, kind, name, draw_state=None, rect=None, text=None):
        """`text` is what the user can read on the control when that differs
        from `name` (a flat_button's name is its view_id)."""
        for listener in tuple(cls.effect_listeners):
            try:
                listener(kind, name, draw_state, rect=rect, text=text)
            except Exception:
                pass

    # File-text cache keyed by resolved path name. Populated by read_code,
    # invalidated by FileWatch on external change. Lets the symbol-usage index
    # avoid re-reading the same source on every index pass.
    code_cache = {}


    event_handler = InputHandler()
    backend = ImGuiBackend(event_handler)
    events = {}
    # Raw (glfw_key, mods) for PRESS/REPEAT recorded by the GLFW callback backend
    # since the last end_frame, in order. The focused text editor drains these
    # instead of polling imgui.is_key_pressed, so keystrokes aren't lost on slow
    # frames. Cleared in end_frame after this frame's views have read them.
    frame_key_events = []
    # Native text services deliver Unicode strings separately from key chords.
    # The input backend clears this before each frame, alongside key edges.
    frame_text_events = []

    # App-level keyboard shortcuts that fire wherever the focus is:
    # (glfw_key, modifier bits) -> (callback, text_focus_ok). Drained by
    # begin_frame from the press-edge queue (fire_global_hotkeys); undo and
    # redo are the defaults there. Register through register_global_hotkey.
    global_hotkeys = {}


    # time.monotonic() of the last UI input - key (incl. held-key auto-repeat),
    # mouse button, mouse move/drag, or scroll (set in event_backends). Read by
    # the cst→dict index's cooperative loop yield to back off when the user interacts.
    _last_input_time = 0.0

    # time.monotonic() of the last pointer movement over the window (set in the
    # input backend's cursor callback). A hover deliberately does NOT
    # stamp _last_input_time (it would stall the cooperative parse yield);
    # this one is the "somebody is here" signal for gc_manager.tick, so a
    # return - the pointer crossing the window before any click - restarts
    # the idle clock instead of landing a collect in the user's face.
    _last_presence_time = 0.0
    # Pointer currently over the window (GLFW cursor_enter callback in the
    # input backend). gc_manager's unfocused tick requires it False:
    # unfocused + pointer inside = the user is in the app.
    _pointer_inside = True

    # time.monotonic() of the last key event only (PRESS/REPEAT/RELEASE, set in
    # event_backends). Narrower than _last_input_time (which mouse activity also
    # stamps).
    _last_key_time = 0.0
    # GLFW keycodes currently being held (non-modifier; PRESS adds,
    # RELEASE removes). A HELD key doesn't reliably re-stamp _last_key_time
    # (Wayland repeat rate, the OS repeat delay), so typing_hold treats a
    # non-empty set as active typing regardless of the stamp, reconciling
    # polling glfw.get_key for missed releases.
    _keys_down = set()


    events_by_type = {}
    original_spacing = None
    original_window_padding = None
    original_frame_padding = None


    # GL error-checking gate state (see _sync_gl_error_checking).
    _gl_check_applied = None       # Last-applied Toggles.gl_check_error value
    _gl_checker_default = None     # initial _registered value, captured once

    # OS-window content size, stashed once per frame in begin_frame for code
    # without imgui access (os_frame). None until the first frame.
    display_size = None

    # UI scale in effect (Toggles.UIScale, resolved by apply_ui_scale between
    # frames). Scale reaches the screen two ways and ONLY these two: fonts are
    # re-baked at scale x their original size, and the imgui style metrics in
    # begin_frame are multiplied by scale. Coordinates stay 1:1 with window
    # pixels - this is deliberately NOT a whole-interface zoom.
    ui_scale = 1.0
    _auto_ui_scale = None       # cached detect_ui_scale probe (auto mode)

    # The overlay draw list is channel-split into max_layer channels each frame;
    # everything draws to the top (unmasked) one. finalize_overlay_channels
    # records _overlay_channel_ranges for the renderers' masked pass.
    _overlay_channels_active = False
    _overlay_channel_ranges: list = []

    @classmethod
    def read_code(cls, path, *, canonical_file=False):
        """File text via code_cache, invalidated by FileWatch on change. Returns
        None on read error. Use for repeated reads of the same source (e.g. the
        symbol-usage index) so an unchanged file isn't re-read every pass.
        Already-resolved source-table keys use canonical_file=True to avoid
        repeated filesystem resolution while sweeping a large symbol index."""
        # Path.resolve() is a realpath call (syscalls per component); the
        # roster's _file_changed calls this every frame, so the result is
        # memoized on the path string (bounded, never invalidated - a
        # symlink retarget mid-session is not a case this handles).
        path_str = str(path)
        key = path_str if canonical_file else _RESOLVED_PATH_MEMO.get(path_str)
        if key is None:
            key = str(Path(path).resolve())
            if len(_RESOLVED_PATH_MEMO) > 4096:
                _RESOLVED_PATH_MEMO.clear()
            _RESOLVED_PATH_MEMO[path_str] = key
        text = cls.code_cache.get(key)
        if text is None:                       # absent (not an empty file)
            try:
                # Source files use UTF-8 even when a native app launcher
                # leaves the process in an ASCII locale (macOS Finder).
                text = Path(key).read_text(encoding='utf-8')
            except (OSError, UnicodeDecodeError):
                # UnicodeDecodeError: binary file (an image) - this is a
                # TEXT cache; binary reads go to the git/file_system
                # proxies, which return bytes.
                return None
            cls.code_cache[key] = text
        return text


    # Single source of truth for a draw_state's presence in the rtree.
    #
    # Invariant: each draw_state owns AT MOST ONE BOX in the index, under a rid
    # assigned once for its lifetime (never reused, never dropped). `_bvh_bbox`
    # always mirrors EXACTLY the box currently stored under that rid, or None
    # when the draw_state has no box in the index. bvh_sync is the only writer,
    # so the mirror can't drift: it deletes the current box (matched by the rid,
    # which is why rtree.delete - which needs an exact inserted box - always
    # hits) before adding the new one, and records the new box.
    #
    # This replaces the old register/update/unregister trio, whose fresh-rid-
    # per-register and "set _bvh_bbox without inserting" paths let a single
    # draw_state accumulate several boxes (rtree allows duplicate ids), which
    # appeared as duplicated hits in bvh_query.


    @classmethod
    def _resolve_channel_command_ranges(cls, overlay, idx_boundaries):
        """Partition the merged index buffer into per-channel index ranges.

        Returns a list of (channel_idx, idx_lo, idx_hi) for each non-empty
        channel, where [idx_lo, idx_hi) are positions in the merged index
        buffer. We work in index space — not command space — because
        ChannelsMerge fuses adjacent channels' draws into a single command when
        their clip rect + texture match. A whole-command assignment would then
        lump every channel's indices onto one channel; index ranges stay
        correct regardless of fusion, and the renderer splits commands at these
        boundaries."""
        ranges = []
        prev = 0
        for ch, boundary in enumerate(idx_boundaries):
            if boundary > prev:
                ranges.append((ch, prev, boundary))
            prev = boundary
        return ranges



    @classmethod
    def clear_focus(cls):
        """Release every focus slot (native_app on a tab switch)."""
        cls.focused_ds = cls.text_focused_ds = cls.popover_focused_ds = None

    @classmethod
    def _sync_gl_error_checking(cls):
        """Honor Toggles.gl_check_error, disabling PyOpenGL's per-call
        glGetError round-trip when off (a render-thread hotspot).

        Every GL wrapper shares one _ErrorChecker and calls its _currentChecker
        after each GL call. Swapping that to nullGetError suppresses the driver
        round-trip across all built and future functions at once — live and
        independent of import order, unlike the build-time OpenGL.ERROR_CHECKING
        flag. Re-checked each frame (a bool compare + early return) so the
        toggle takes effect at runtime. Best-effort: any failure leaves GL
        checking in its current state."""
        want = bool(Toggles.gl_check_error)
        if want == cls._gl_check_applied:
            return
        try:
            from OpenGL.raw.GL import _errors
            ec = _errors._error_checker
            if ec is None:
                return
            # Capture the default checker once, before the first swap, so enabling
            # restores the exact original (safeGetError or _getErrors).
            if cls._gl_checker_default is None:
                cls._gl_checker_default = ec._registeredChecker
            ec._registeredChecker = cls._gl_checker_default if want else ec.nullGetError
            ec._currentChecker = ec._registeredChecker
            # Keep newly-built wrappers consistent with the live state.
            import OpenGL
            OpenGL.ERROR_CHECKING = want
            cls._gl_check_applied = want
        except Exception:
            pass

    @classmethod
    def px(cls, value):
        """Scale a pixel constant that was AUTHORED at ui_scale 1.0.

        Fonts and imgui style metrics follow the UI scale on their own, but a
        hand-written pixel number in view code does not — a tab pinned to
        height=30 keeps its 30px box while its label grows out of it. Wrap
        those constants in this so they track the text.

        Only for authored constants. A number MEASURED at runtime (a drag
        pickup size, a content_width, anything read back off a draw_state) is
        already in real pixels and would be scaled twice.
        """
        return value * cls.ui_scale

    @classmethod
    def resolve_ui_scale(cls) -> float:
        """Read Toggles.UIScale into cls.ui_scale and return it. Pure resolve
        — no atlas work — so boot can size the first atlas correctly before
        any frame exists (app.py's font setup)."""
        if Toggles.UIScale.auto_scale:
            scale = cls._auto_ui_scale
            # Re-probe periodically: dragging the OS window to another monitor
            # should retune shortly after, without a glfw walk every frame.
            if scale is None or cls.frame_count % 120 == 0:
                scale = detect_auto_scale(cls.glfw_window)
                cls._auto_ui_scale = scale
        else:
            scale = Toggles.UIScale.scale
        cls.ui_scale = clamp_ui_scale(scale)
        return cls.ui_scale

    @classmethod
    def apply_ui_scale(cls, impl=None):
        """Resolve Toggles.UIScale and, when it moved, re-bake the font atlas
        at the new size.

        MUST be called BETWEEN frames (before imgui.new_frame()) — rebuilding
        the atlas mid-frame pulls the glyph texture out from under the draw
        data being built. This is the only place the scale changes, so views
        see one stable value for the whole frame.

        Scaling here is deliberately just fonts + style metrics: a real
        whole-interface zoom (reporting a logical display size to imgui and
        magnifying at present time) made every offscreen tile allocate and
        repaint at physical resolution and put a resample between the tile and
        the screen — slow, and soft/aliased at any scale but 1.

        The rebuild re-rasterizes every font, so it is gated on the value
        actually changing. Cached handles die with the old atlas: the two
        long-lived ones are refreshed here, and every cached tile is
        invalidated since all text on screen just changed size.
        """
        cls.resolve_ui_scale()

        if cls.font_mgr is None:
            return
        io = imgui.get_io()
        # Surfaces share one atlas. Keep the highest backing density seen so
        # windows on different displays cannot continually rebuild each other.
        pixel_scale = max(cls.font_mgr.pixel_scale, *io.display_fb_scale)
        io.font_global_scale = 1.0 / pixel_scale
        if cls.font_mgr.scale != cls.ui_scale or cls.font_mgr.pixel_scale != pixel_scale:
            if not cls.font_mgr.rebuild(cls.ui_scale, impl, pixel_scale=pixel_scale):
                return
        # A bake that ended becomes the atlas (FontManager.flush_pending; while
        # booting, a face the last frame asked for that it has no size of is
        # baked here). As after a
        # scale rebuild, old handles dangle and every tile is stale.
        elif not cls.font_mgr.flush_pending(impl):
            return
        # Handles grabbed once at boot now point into the freed atlas.
        # peek, not get: a get here would bake DEJAVU_SANS_50 after every
        # flush and force it into the atlas even when nothing draws it (its
        # only push site is test_applet). Consumers of large_font get None
        # until something actually get()s the font.
        cls.large_font = cls.font_mgr.peek(Font.DEJAVU_SANS_50)
        if cls.vis is not None and hasattr(cls.vis, "fa_font"):
            cls.vis.fa_font = cls.font_mgr.peek(Font.FONTAWESOME_14)
        if cls.cache is not None:
            cls.cache.invalidate_all()


    @classmethod
    def os_resize_live(cls):
        """An OS-window resize is in flight: a configure landed within
        OS_RESIZE_SETTLE_S (titlebar.on_surface_resized stamps it)."""
        return time.monotonic() - cls.os_resize_time <= cls.OS_RESIZE_SETTLE_S


    @classmethod
    def invalidate_event_targets(cls):
        """Wake cached consumers of delivered input before the render pass."""
        settled = (not imgui.is_mouse_down(0) and not imgui.is_mouse_down(1)
                   and not imgui.is_mouse_down(2) and not cls.on_scroll
                   and not cls.space_mouse_drag)
        if settled or cls.native_surface is not None:
            # A hover notification can precede a click on the same view.
            # Wake every delivered device-event target, not just the first
            # event, so cached ancestors run the nested consumer this frame.
            event_tiles = {event.tile_id for evts in cls.events.values()
                           for event in evts.values()
                           if event.action is not None and event.tile_id is not None
                           # Touch has no preceding hover to wake its consumer.
                           # Deliver discrete edges even while recent scrolling
                           # freezes hover redraws. A click-only control has no
                           # DOWN listener to wake its cached body on release.
                           and (settled or event.action in (
                               EventAction.DOWN, EventAction.UP,
                               EventAction.CLICKED, EventAction.DOUBLE_CLICKED,
                               EventAction.DRAG_RELEASED, EventAction.DOUBLE_DRAG_RELEASED))}
            for tile_id in event_tiles:
                # invalidate() wakes this receiver and its cached ancestors.
                # invalidate_up() also dirties descendants: a nonblocking
                # focus notification to the window would repaint every row.
                Melty.cache.invalidate(tile_id, force=True)


    @classmethod
    def begin_frame(cls):
        """Start a render frame on the current surface."""
        if cls.graphics_backend is None:
            cls._sync_gl_error_checking()
        # Every cached tile holds pixels composed on the previous root colour
        # (and then adjusted against it): a root / toggle change repaints all.
        # Tracked ON the cache: every Surface swaps in its own, and a key on
        # this class would let the first surface to notice consume the change.
        dynamic_style_key = (Toggles.dynamic_styles, tuple(Toggles.dynamic_style_root))
        if (cls.cache is not None
                and dynamic_style_key != getattr(cls.cache, '_dynamic_style_seen', None)):
            cls.cache._dynamic_style_seen = dynamic_style_key
            cls.cache.invalidate_all()

        if cls.draw_state_registry is None:
            cls.draw_state_registry = cls.vis.root.draw_state_registry

        # Style metrics are authored at scale 1 and multiplied by the UI scale
        # (the other half of Toggles.UIScale - see apply_ui_scale). These are
        # re-clamped from the constants every frame, so the multiply is
        # idempotent and a live scale edit lands on the next frame. Rounding
        # scales too, so corners keep their proportion to the frame.
        s = cls.ui_scale
        style = imgui.get_style()
        style.frame_rounding = 5.0 * s
        style.item_spacing = (5 * s, 0)
        style.window_padding = (3 * s, 0)
        style.frame_padding = (4 * s, 1 * s)
        style.scrollbar_size = 14.0 * s
        style.scrollbar_rounding = 9.0 * s
        style.grab_min_size = 10.0 * s
        style.indent_spacing = 21.0 * s
        style.item_inner_spacing = (4 * s, 4 * s)

        style = imgui.get_style()
        cls.original_spacing = style.item_spacing
        cls.original_window_padding = style.window_padding
        cls.original_frame_padding = style.frame_padding


        Counters.nested_window_count = 0

        cls.layer_inc = 0.04 / ((Melty.max_layer - 1.0) * (Melty.max_depth - 1.0)) * 65535.0

        if cls.graphics_backend is None:
            import OpenGL.GL as gl
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, cls.default_framebuffer())
            gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
            gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, 0)
            gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
            gl.glBindVertexArray(0)
        want_text = imgui.get_io().want_text_input

        # Global hotkey: bare E toggles the invalidation tracker (the rects
        # in the "invalidate" notify log). Press edge from the callback
        # queue; only when no Melty editor and no imgui input owns the
        # keyboard, and no modifier is held (Ctrl+E etc. stay free).
        if (not want_text
                and any(k == glfw.KEY_E and not (m & (glfw.MOD_CONTROL | glfw.MOD_ALT | glfw.MOD_SUPER))
                        for k, m in cls.frame_key_events)):
            from meltygui.core.runtime.settings import toggle_setting
            new_value = toggle_setting("InvalidateTracker.enable")
            notify(f"InvalidateTracker {'on' if new_value else 'off'}",
                   tint=(1, 1, 0.4), tag="InvalidateTracker")
            request_render()

        # Undo/redo and registered hotkeys, same press edges; an imgui input
        # owning the keyboard mutes the bindings that didn't opt into it.
        if cls.fire_global_hotkeys(keyboard_owned=bool(want_text)):
            request_render()

        # A paced backend can supply the time this frame will be displayed.
        # Desktop backends return None and keep the normal monotonic clock.
        animation_time = cls.backend.pump()
        space_mouse.pump(cls.event_handler)
        cls.space_mouse_drag = space_mouse.active()

        # Orchestrated record/replay injection does NOT run here: it runs
        # from SplitOverlayRenderer.process_inputs, BEFORE imgui.new_frame,
        # so an injected press reaches the handler AND imgui's io in the
        # SAME frame - the order a real GLFW callback + process_inputs give
        # a real press. Injecting from here (inside the imgui frame) the
        # handler saw a press one frame before imgui did: the handler-only
        # frame raised a behind window and latched its move handle while
        # the widget under the press was not active yet, and the gesture
        # then dragged the window instead of the widget (09-01).


        cls.events, cls.events_by_type = cls.event_handler.process_frame(
            animation_time=animation_time)

        # Pointer shape: the frame about to draw, pushed NOW against the
        # freshest pointer position rather than after the (possibly slow)
        # draw pass; the render tail pushes again against imgui's immediate
        # shapes. See mouse_cursor.apply.
        if cls.glfw_window is not None and cls.graphics_backend is None:
            import meltygui.core.input.mouse_cursor as mouse_cursor
            mouse_cursor.apply(cls.glfw_window, early=True)


        left_mouse_drag_event = cls.events_by_type.get("left_mouse_drag", None)

        if left_mouse_drag_event is not None:
            # dnd_item: an item drag-and-drop gesture gets the same churn
            # suppression (hover invalidation, content-height changes, scroll
            # clamps) as a window drag - both ride the blit fast path.
            is_window_drag = ("window_move" in str(left_mouse_drag_event.keys())
                              or "corner_drag" in str(left_mouse_drag_event.keys())
                              or "dnd_item" in str(left_mouse_drag_event.keys()))
        else:
            is_window_drag = False

        # A 3D-mouse flight counts as a drag: every invalidation gate keyed
        # on on_drag (hover changes, clip reveals, glow kills, content-height
        # commits, scroll clamps, freeze-resize) stays quiet until the cap
        # settles, exactly like for a held mouse button.
        cls.on_drag = (is_window_drag or "left_mouse_down" in cls.events_by_type
                       or cls.space_mouse_drag)

        cls.event_handler.begin_frame()

        if ("right_mouse_drag" in cls.events_by_type):
            right_mouse_drag_events = cls.events_by_type["right_mouse_drag"]
            for event in right_mouse_drag_events:
                Melty.cache.invalidate(event)

        if ("middle_mouse_drag" in cls.events_by_type):
            right_mouse_drag_events = cls.events_by_type["middle_mouse_drag"]
            for event in right_mouse_drag_events:
                note = Note(name=event, reason="middle_mouse_drag", tint=(0, 1, 1))
                Melty.cache.invalidate(event, note=note)

        # A 3D-mouse flight is the middle-drag's twin: the receiving view
        # (draw_voxels) is force-refreshed each frame by the SAME per-target
        # blit bypass, and nothing else; on_drag (folded from
        # space_mouse_drag) keeps the general purpose invalidate_up below and
        # every other churn gate quiet for the rest of the app.
        if ("space_mouse_changed" in cls.events_by_type):
            for event in cls.events_by_type["space_mouse_changed"]:
                note = Note(name=event, reason="space_mouse", tint=(0, 1, 1))
                Melty.cache.invalidate(event, note=note)

        # Double-drags (the 2nd press of a double-click, held + dragged) are
        # always deliberate content gestures - never a window move - so a view
        # receiving one is force-refreshed each frame, the same blit bypass as
        # right/middle camera drags get above. Without this a cached target
        # (use_cache=True, e.g. a voxel brightness/contrast slider) would apply
        # the first frame then ride its blit and freeze. Action-keyed so it
        # covers double_left/right/middle_mouse_drag regardless of param name.
        for _evts in cls.events_by_type.values():
            for _view_id, _ev in _evts.items():
                if _ev.action == EventAction.DOUBLE_DRAGGED:
                    note = Note(name=_view_id, reason="double_drag", tint=(1, 0, 1))
                    Melty.cache.invalidate(_view_id, note=note)

        event_keys = list(cls.events.keys())
        # To string
        event_keys_str = [str(k) for k in event_keys]
        concat_names = "_".join(event_keys_str)

        cls.on_scroll_buffer.append(
            (any(name in cls.events_by_type for name in ("scroll_y_changed", "touch_scroll_changed"))
             and "view_scroll" in concat_names)
            or "touch_scroll_x_changed" in cls.events_by_type)
        cls.on_scroll = any(cls.on_scroll_buffer)


        Melty.paint_rank = 0
        cls.frame_count += 1

        cls.invalidate_event_targets()


        fb_w, fb_h = map(int, imgui.get_io().display_size)  # WINDOW CONTENT (frame_inset)
        cls.display_size = (fb_w, fb_h)
        # Masks/tiles cover the WHOLE framebuffer (shadow margin included).
        real_fb = cls.framebuffer_size or (fb_w, fb_h)
        cls.cache.mask_begin_frame((int(real_fb[0]), int(real_fb[1])), imgui.get_io().display_fb_scale)

        # Split the overlay draw list (see _overlay_channels_active); global
        # overlays draw on the top channel.
        overlay = imgui.get_overlay_draw_list()
        overlay.channels_split(Melty.max_layer)
        overlay.channels_set_current(Melty.max_layer - 1)
        cls._overlay_channels_active = True
        cls._overlay_channel_ranges = []


    # cls.cache.remove_parent()

    @classmethod
    def init_input_backend(cls, window):
        """Swap to the GLFW-callback input backend (event-queued, frame-rate
        independent). Call once after the imgui GlfwRenderer is created so our
        callbacks chain onto (and preserve) imgui's."""
        try:
            cls.backend = GlfwQueueBackend(cls.event_handler, window)
        except Exception as e:
            print(f"GlfwQueueBackend unavailable, keeping ImGuiBackend: {e}")
        # 3D mouse: the spacenavd socket reader (events/space_mouse.py), a
        # process-lifetime thread; its per-frame pump runs beside the
        # backend's below. A view subscribes with `space_mouse_changed=None`.
        try:
            from meltygui.core.input.space_mouse import start as start_space_mouse
            start_space_mouse()
        except Exception as e:
            print(f"Space mouse unavailable: {e}")


    @classmethod
    def post_to_render(cls, fn):
        """Queue `fn` to run on the render thread between frames (drained at
        end_frame). Safe from any thread; wakes the loop so an idle app runs
        it promptly. For work that must not race a frame in progress — e.g.
        mutating a live view-model tree that frame walkers iterate."""
        with cls._render_tasks_lock:
            cls._render_tasks.append(fn)
        request_render()

    @classmethod
    def _drain_render_tasks(cls):
        if not cls._render_tasks:
            return
        with cls._render_tasks_lock:
            tasks, cls._render_tasks = cls._render_tasks, []
        for fn in tasks:
            try:
                fn()
            except Exception as e:
                print(f"[meltygui] render task failed: {e}")
                print_stack_trace(exception=e)


    @classmethod
    def end_frame(cls):
        """Flush GPU deletes and posted tasks, then draw notifications and check geometry."""
        if glfw_utils.frames_left > 0:
            request_render()

        if cls.graphics_backend is not None:
            cls.graphics_backend.flush_deletes()
        else:
            from meltygui.core.graphics.gl_state import GLState
            GLState.flush_deletes()

        cls._drain_render_tasks()

        import meltygui.core.runtime.gc_manager as gc_manager
        gc_manager.tick()

        cls.overlay_top_channel()

        Melty.paint_rank = 0
        style = imgui.get_style()
        style.item_spacing = Melty.original_spacing
        style.window_padding = Melty.original_window_padding
        style.frame_padding = Melty.original_frame_padding

        if Toggles.developer_mode:
            draw_notifications()

        # Every window's edge pass has run: check this frame's edge motion
        # against the pointer's (diagnostics/edge_motion_guard).
        from meltygui.core.diagnostics.edge_motion_guard import check_frame
        check_frame()
        from meltygui.core.diagnostics import geometry_jitter
        geometry_jitter.check_frame()

        # Drop key events now that every view has rendered.
        cls.frame_key_events = []

    @classmethod
    def overlay_top_channel(cls):
        """The overlay draw list, routed to its top (global, unmasked)
        channel while the per-window channels are split."""
        overlay = imgui.get_overlay_draw_list()
        if cls._overlay_channels_active:
            overlay.channels_set_current(cls.max_layer - 1)
        return overlay

    @classmethod
    def finalize_overlay_channels(cls):
        """Capture per-channel index counts, then merge the foreground draw
        list's channels. MUST run before imgui.end_frame(): ImGui's render path
        requires channels to be merged, and leaving them split collapses the
        per-channel content. We use cumulative index counts (not command
        counts) as boundaries because ChannelsMerge drops trailing empty
        commands and can fuse a channel's first command into the previous
        channel's last command — index counts survive both."""
        if not cls._overlay_channels_active:
            return
        overlay = imgui.get_overlay_draw_list()
        cum_idx = 0
        idx_boundaries = []
        per_channel = []
        for ch in range(cls.max_layer):
            overlay.channels_set_current(ch)
            n = overlay.idx_buffer_size
            per_channel.append(n)
            cum_idx += n
            idx_boundaries.append(cum_idx)
        overlay.channels_merge()
        cls._overlay_channel_ranges = cls._resolve_channel_command_ranges(
            overlay, idx_boundaries
        )
        cls._overlay_channels_active = False



    @classmethod
    def post_frame(cls, imgui_impl, window, present=True):
        """Render the frame and hand it to the window. `present=False` draws it and keeps it
        back (a first frame that waits for its fonts, Surface._frame); a native host
        presents its own drawable."""
        if cls.graphics_backend is not None:
            cls._post_native_frame()
        else:
            cls._post_gl_frame(imgui_impl, window, present)
        if cls.font_mgr is not None:
            cls.font_mgr.dispatch()     # what the frame asked for bakes beside the frames that follow

    @classmethod
    def _post_gl_frame(cls, imgui_impl, window, present):
        import OpenGL.GL as gl
        # TEMP perf (present-stall hunt): CPU split of each frame segment
        # plus GPU timestamps at the same boundaries. The CPU numbers say
        # where THIS thread blocked; the GPU numbers (read DEPTH frames late,
        # never blocking) say which segment's draw calls the GPU actually
        # spent the stall executing - a swap that blocks for 500ms with all
        # CPU segments cheap is pure backpressure, and only the GPU split
        # can name the flooding pass.
        import meltygui.core.diagnostics.perf_trace as _pt
        from meltygui.core.diagnostics.gpu_frame_timer import GPU_TIMER as _gt
        _pp = time.perf_counter
        _gt.begin(_pt.enabled(), cls.frame_count)
        _gt.stamp("t0")
        _ps_t0 = _pp()
        imgui_impl.begin_frame_split()
        imgui.render()

        # The REAL framebuffer: imgui's display_size is the content inset by
        # the shadow margin (frame_inset); captures, masks and the filters
        # run over the whole surface.
        fb_w, fb_h = cls.framebuffer_size or imgui.get_io().display_size
        draw_data = imgui.get_draw_data()
        _ps_t1 = _pp()
        imgui_impl.render_except_overlay(draw_data)
        # The renderer paints into the inset viewport; everything below
        # (filters, and reading GL_VIEWPORT for the FB-0 size) is full-frame.
        gl.glViewport(0, 0, int(fb_w), int(fb_h))
        _gt.stamp("ui")
        _ps_t2 = _pp()
        Melty.cache.finalize_captures((int(fb_w), int(fb_h)))
        # The frameless window's shadow margin sees only the content's
        # silhouette in the depth mask (an overhanging window would cast
        # its own shadows out there - see clear_mask_outside).
        _inset = int(cls.frame_inset or 0)
        _ox, _oy = (int(v) for v in (cls.frame_origin or (0, 0)))
        if _inset > 0 or _ox or _oy:
            Melty.cache.clear_mask_outside(_ox, _oy, int(fb_w) - _inset, int(fb_h) - _inset)
        _gt.stamp("captures")
        _ps_t3 = _pp()
        
        _scene_fb = Melty.default_framebuffer()
        if Toggles.filter_brightness:
            Melty.filter.brightness_contrast(
                         input_framebuffer=_scene_fb,
                         output_framebuffer=_scene_fb,
                         brightness=Toggles.brightness,
                         contrast=Toggles.contrast,
                         width=int(fb_w),
                         height=int(fb_h)
                     )


        if Toggles.filters:
         
            # if Toggles.draw_melty:
            total_layers = 1.0 / ((Melty.max_layer - 1.0) * (Melty.max_depth - 1.0)) * 100.0
            diff = (total_layers * 65535.0)
            # The shadow passes sample the R16 rank mask DIRECTLY and scale at
            # sample time (depth_scale) instead of going through a normalize()
            # pre-pass. That pass rendered the depth map into an RGBA8 filter
            # texture: one 8-bit quantum was ~6.6 of shadow_cast's 16 depth
            # slices, so quantized caster/receiver gaps flipped between k and
            # k+1 quanta whenever a window's z slot (~3.26 quanta) changed —
            # shadow intensity visibly wandered on every z reorder — and the
            # [0,1] clamp flattened all depths above layer ~78. Direct R16
            # sampling keeps ~0.3-quantum resolution, has no clamp, and drops
            # a full-screen pass.
            depth_scale = 1.0 / total_layers

            # Render the (expensive) shadow_cast pass at a reduced resolution.
            # shadow_cast's math is in UV space, so a low-res mask produces the
            # same soft shadow with far fewer fragment invocations. The composite
            # filter samples the shadow map as a sampler2D (GL_LINEAR), so it
            # upscales automatically over the full-res UI.
            downscale = max(1, int(Toggles.shadow_downscale))
            shadow_size = (
                max(1, int(fb_w) // downscale),
                max(1, int(fb_h) // downscale),
            ) if downscale > 1 else None

            shadow_raw = Melty.filter.shadow_cast(
                Melty.cache._full_mask_tex,
                max_steps=diff / 2.0,
                depth_scale=depth_scale,
                output_size=shadow_size,
                light_dir=tuple(Toggles.shadow_light_dir),
                height_scale=float(Toggles.shadow_height_scale),
                blur_scale=float(Toggles.shadow_blur_scale),
                blur_exponent=float(Toggles.shadow_blur_exponent),
                blur_samples=max(1, int(Toggles.shadow_blur_samples)),
                hit_strength=float(Toggles.shadow_hit_strength),
                hit_falloff=float(Toggles.shadow_hit_falloff),
                shadow_strength=float(Toggles.shadow_strength),
            )

            if not Toggles.draw_legacy:
                # Resolution of the shadow map when composited - controls the
                # bilateral upsample so the low-res shadow sticks to the crisp
                # rounded-rect edges instead of fringing.
                composite_shadow_size = shadow_size or (int(fb_w), int(fb_h))
                # Glow rects as light sources: hand the composite the low-res
                # glow buffer (add_glow marks, stamped in finalize_captures
                # PASS 6). glow_strength=0 skips the path in the shader, so an
                # empty/absent glow costs nothing. Still bind a complete
                # texture for Apple's driver, even when the branch is off.
                _glow_tex = (Melty.cache.glow_tex
                             if Melty.cache.glow_active else None)
                _glow_on = _glow_tex is not None and Toggles.glow
                # The frameless window's frame (titlebar.frame_geometry):
                # outside the content's rounded rect the composite emits the
                # shadow as premultiplied alpha - the OS window's shadow IS
                # this pass, cast by the root's mark / the frame add_shadow.
                from meltygui.core.windowing.titlebar import frame_geometry
                _f_origin, _f_radius, _f_size = frame_geometry(int(fb_w), int(fb_h))
                Melty.filter.shadow_composite(
                    input_framebuffer=_scene_fb,
                    output_framebuffer=_scene_fb,
                    shadow_map=shadow_raw,
                    frame_origin=_f_origin,
                    frame_radius=_f_radius,
                    frame_size=_f_size,
                    depth_map=Melty.cache._full_mask_tex,
                    depth_scale=depth_scale,
                    shadow_opacity=float(Toggles.shadow_opacity),
                    shadow_color=tuple(Toggles.shadow_color),
                    shadow_size=(float(composite_shadow_size[0]),
                                 float(composite_shadow_size[1])),
                    depth_sharpness=float(Toggles.shadow_edge_sharpness),
                    glow_map=_glow_tex if _glow_on else shadow_raw,
                    glow_strength=(float(Toggles.glow_strength)
                                   if _glow_on else 0.0),
                    glow_shadow_cut=float(Toggles.glow_shadow_cut),
                    # Specular rim on the lit edge - same light_dir as the
                    # cast pass so highlight and shadow stay opposite.
                    light_dir=tuple(Toggles.shadow_light_dir),
                    specular_bevel=float(Toggles.specular_bevel),
                    specular_roughness=float(Toggles.specular_roughness),
                    specular_strength=float(Toggles.specular_opacity),
                    specular_fade=float(Toggles.specular_fade),
                    specular_fade_rel=float(Toggles.specular_fade_rel),
                    # Window-to-window lookup for the fade origin: rank mask
                    # + rect table built in _build_window_mask. Texture 0
                    # (before the first mask build) samples as 0 → fade 1.
                    win_mask=Melty.cache._win_mask_tex or 0,
                    win_rects=Melty.cache._win_rects_tex or 0,
                    specular_depth_falloff=float(
                        Toggles.specular_depth_falloff),
                    specular_slope_tol=float(Toggles.specular_slope_tol),
                )

        # Debug: replace the frame with the raw low-res glow light buffer -
        # shows exactly what PASS 6 stamped, independent of the composite.
        if Toggles.glow_debug_view:
            _gdbg = Melty.cache.glow_tex
            if _gdbg is not None:
                Melty.filter.passthrough(_gdbg, output_framebuffer=_scene_fb)

        _gt.stamp("filters")
        _ps_t4 = _pp()
        # Overlay last, so it sits on top of the shadow pass
        # (the split renderer's intended slot: "below overlay" is everything above).
        imgui_impl.render_overlay_only(draw_data)
        # The frameless OS window's frame alpha - the last thing rendered
        # (titlebar.composite_window_frame): content opaque, corners/margin
        # cut (the shadow pass above has put the shadow there).
        from meltygui.core.windowing.titlebar import composite_window_frame
        from meltygui.core.windowing.titlebar import wants_transparent_framebuffer
        if wants_transparent_framebuffer():
            gl.glViewport(0, 0, int(fb_w), int(fb_h))
            composite_window_frame(int(fb_w), int(fb_h))
        # Encode the linear HDR scene for the swapchain.
        import meltygui.core.graphics.scene_target as scene_target
        import meltygui.core.graphics.wayland_color as wayland_color
        wayland_color.sync(window)        # surface tag follows Toggles.HDR.output
        scene_target.present(int(fb_w), int(fb_h))
        _gt.stamp("overlay")
        _ps_t5 = _pp()

        # Code queued by mcp_eval.request_eval / request_call runs here, on the
        # render thread with the GL context current.
        from meltygui.core.automation.mcp_eval import process_evals
        process_evals()

        # Push this frame's resolved pointer shape to GLFW: imgui's own
        # request (titlebar edges, widgets) first, else the topmost hover
        # subscription's cursor= (gl_gui/mouse_cursor.py). Same thread as
        # every other GLFW call here.
        import meltygui.core.input.mouse_cursor as mouse_cursor
        mouse_cursor.apply(window)

        _ps_t6 = _pp()
        if present:
            glfw.swap_buffers(window)
        _gt.stamp("post")
        _ps_t7 = _pp()
        # Fetch GPU split (a few frames old) - log if it was expensive,
        # plus a periodic heartbeat line so a silent log reads as "GPU quiet",
        # never as "timer dead" (which gets its own one-shot line below).
        _gres = _gt.end()
        if _gres is not None:
            _gf, _gsegs = _gres
            _gtot = sum(_gsegs.values())
            if _gtot >= 20.0 or _gf % 300 == 0:
                _pt.trace("gpu frame split", frame=_gf,
                          total_ms=round(_gtot, 1),
                          **{k: round(v, 1) for k, v in _gsegs.items()})
        if _gt._dead and not getattr(cls, "_gpu_timer_dead_logged", False):
            cls._gpu_timer_dead_logged = True
            _pt.trace("gpu frame timer DEAD (GL error) — no gpu splits this session")
        if (_ps_t7 - _ps_t0) * 1000.0 >= 30.0:
            _pt.trace("present split (cpu)",
                      render=round((_ps_t1 - _ps_t0) * 1000.0, 1),
                      ui=round((_ps_t2 - _ps_t1) * 1000.0, 1),
                      captures=round((_ps_t3 - _ps_t2) * 1000.0, 1),
                      filters=round((_ps_t4 - _ps_t3) * 1000.0, 1),
                      overlay=round((_ps_t5 - _ps_t4) * 1000.0, 1),
                      cursor=round((_ps_t6 - _ps_t5) * 1000.0, 1),
                      swap=round((_ps_t7 - _ps_t6) * 1000.0, 1))

    @classmethod
    def _post_native_frame(cls):
        """The same UI/capture/composition order on the native graphics owner."""
        renderer = cls.graphics_backend
        renderer.begin_frame_split()
        imgui.render()
        draw_data = imgui.get_draw_data()
        size = tuple(int(v) for v in cls.framebuffer_size)
        renderer.draw_backgrounds((), cls.style_context_root)   # clears the text-contrast context to the root
        renderer.render_except_overlay(draw_data)
        cls.cache.finalize_captures(size)
        renderer.compose_scene(cls.cache)
        renderer.render_overlay_only(draw_data)
        renderer.end_scene()
        from meltygui.core.automation.mcp_eval import process_evals
        process_evals()

    @classmethod
    def get_latest_mouse(cls):
        return imgui.get_io().mouse_pos


    @classmethod
    def cleanup(cls):
        import time as _time_mod
        _t_cleanup0 = _time_mod.monotonic()
        _ptrace("meltygui: cleanup start (teardown of the old session)")
        try:
            from meltygui.core.graphics.gl_state import GLState
            import meltygui.core.graphics.scene_target as scene_target
            scene_target.shutdown()
            GLState.shutdown_all()
        except Exception as e:
            print(f"[meltygui] gl_state shutdown failed: {e}")
        cls.filter.cleanup()
        Background.shutdown()
        FileWatch.shutdown()
        cls.glfw_window = None
        # Hand back VRAM freed by the teardown above (refcount-freed).
        # Deliberately NO gc.collect() here: a full pass at teardown walks AND
        # deallocates the whole old session synchronously and that made shutdown
        # take seconds. The next session's boot pass does that work.
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception as e:
            print(f"[meltygui] cuda empty_cache at cleanup failed: {e}")
        _ptrace(f"meltygui: cleanup done in "
                f"{(_time_mod.monotonic() - _t_cleanup0) * 1000:.0f}ms")


    @classmethod
    def register_global_hotkey(cls, key, mods, callback, text_focus_ok=False):
        """Bind `callback` to a keyboard shortcut that fires wherever the mouse
        is. `key` is a glfw.KEY_*, `mods` the exact glfw.MOD_* mask (0 for a
        bare key). `text_focus_ok=True` lets it fire while an imgui input owns
        the keyboard. Re-registering a (key, mods) replaces the callback, and
        overrides the undo/redo defaults."""
        mod_mask = glfw.MOD_CONTROL | glfw.MOD_SHIFT | glfw.MOD_ALT | glfw.MOD_SUPER
        cls.global_hotkeys[(key, mods & mod_mask)] = (callback, bool(text_focus_ok))

    @classmethod
    def fire_global_hotkeys(cls, keyboard_owned=False):
        """begin_frame's drain: every press edge in frame_key_events whose
        (key, exact modifiers, lock bits masked off) is bound runs its
        callback. Ctrl+Z undoes and Ctrl+Shift+Z / Ctrl+Y redo the shared
        UndoManager stack (the editor's steps live there, editor/history.py)
        unless an app registered the chord. `keyboard_owned` mutes bindings
        without text_focus_ok. A raising callback is printed, never
        propagated into the frame. Returns True when anything fired."""
        if not cls.frame_key_events:
            return False
        from meltygui.state.core_undo import UndoManager
        control = glfw.MOD_CONTROL
        history_hotkeys = {
            (glfw.KEY_Z, control): (UndoManager.undo, True),
            (glfw.KEY_Z, control | glfw.MOD_SHIFT): (UndoManager.redo, True),
            (glfw.KEY_Y, control): (UndoManager.redo, True),
        }
        mod_mask = glfw.MOD_CONTROL | glfw.MOD_SHIFT | glfw.MOD_ALT | glfw.MOD_SUPER
        fired = False
        for key, mods in list(cls.frame_key_events):
            chord = (key, mods & mod_mask)
            entry = cls.global_hotkeys.get(chord, history_hotkeys.get(chord))
            if entry is None:
                continue
            callback, text_focus_ok = entry
            if keyboard_owned and not text_focus_ok:
                continue
            try:
                callback()
            except Exception:
                import traceback
                traceback.print_exc()
            fired = True
        return fired

    @classmethod
    def init_complete(cls):
        return cls.frame_count > 2




    @classmethod
    def init(cls, **kwargs):
        for key, value in kwargs.items():
            setattr(cls, key, value)

        FileWatch.start()

        # Register EVERY project .py for external-change tracking (dirs on the
        # observer + code-file baselines), not just files views load - one
        # O(files) call, off-thread so startup doesn't pay for it.
        _threading.Thread(target=FileWatch.watch_project_files,
                          name="project-file-watch-warm", daemon=True).start()

        cls.global_attrs["style_manager"] = getattr(cls, "style_manager", None)


# First import only: until here Core.melty is the MockMelty recorder, whose
# pre-init interactions replay onto the real class. On a hotswap reinit
# Core.melty is already the (previous) Melty class - no recorder, nothing
# to replay - and the line would AttributeError, blocking the reload.
if hasattr(Core.melty, "replay"):
    applied, skipped = Core.melty.replay(Melty)
Core.melty = Melty
