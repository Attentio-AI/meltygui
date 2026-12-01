"""Per-window screenshots of the live Melty studio.

The launcher MCP server runs in the same process as the studio (the studio
renders on a worker thread), but the GL context is only current on that render
thread. So capture is a hand-off:

  * request_capture(name)  — called from the MCP thread; enqueues a request,
    wakes the render loop, and blocks until it's fulfilled.
  * process_captures(window) — called once per frame from Melty.post_frame on
    the render thread (just before swap, so GL_BACK holds the finished frame);
    reads the named window's sub-rectangle and writes a PNG.

Capturing one window keeps the image small and legible (the real display can be
an ultra-wide spanning many windows).
"""

import threading
import time
from pathlib import Path

from meltygui.core.runtime.paths import cache_root
SHOT_DIR = cache_root() / "screenshots"

_pending = []
_lock = threading.Lock()


def _shot_dir():
    """Output directory for screenshots — `Toggles.screenshots` (expanded),
    falling back to the in-repo `.melty/screenshots` if it can't be read."""
    try:
        from meltygui.core.runtime.toggles import Toggles
        configured = Toggles.screenshots
        if configured:
            return Path(configured).expanduser()
    except Exception:
        pass
    return SHOT_DIR


def list_window_names():
    """Names of currently-registered top-level windows (for error messages)."""
    from meltygui.core.melty import Melty
    return [mw.name for mw in Melty.registered_windows.values()
            if getattr(mw, "name", None) and getattr(mw, "draw_state", None) is not None]


# Frames to wait after fronting a window before reading pixels. apply_move_to_front
# runs in end_frame, and the bumped layer only affects the *next* frame's draw, so
# a couple of frames must render before the window is actually composited on top.
_SETTLE_FRAMES = 3


def _submit(req, timeout):
    """Enqueue `req`, wake the render loop, and block until it's fulfilled or
    `timeout` elapses. Returns (path, error); one is None."""
    with _lock:
        _pending.append(req)
    _nudge()
    if not req["event"].wait(timeout):
        with _lock:
            if req in _pending:
                _pending.remove(req)
        return None, (f"timed out after {timeout:.0f}s — is a studio session "
                      f"running and rendering? windows: {list_window_names()}")
    return req["path"], req["error"]


def request_capture(name, timeout=8.0):
    """Request a capture of window `name`. Returns (path, error); one is None.

    Safe to call off the render thread — blocks until the render thread fronts
    the window, lets it composite, captures it, or `timeout` elapses.
    """
    req = {"name": name, "stage": "front", "frames_left": 0,
           "path": None, "error": None, "event": threading.Event()}
    return _submit(req, timeout)


def request_tile_capture(name, timeout=8.0):
    """Like `request_capture`, but reads the window's cached offscreen blit tile
    straight from its FBO instead of the on-screen framebuffer.

    The tile holds the window's own composited pixels, so the capture is
    immune to whatever else is stacked on top of the window on screen (no
    fronting/settling needed). Falls back to `request_capture`'s
    front -> settle -> framebuffer-read flow if the window has no usable tile.

    Safe to call off the render thread.
    """
    req = {"name": name, "stage": "tile", "frames_left": 0,
           "path": None, "error": None, "event": threading.Event()}
    return _submit(req, timeout)


def _nudge():
    try:
        from meltygui.core.windowing.glfw_utils import request_render
        request_render()  # force the loop to render the next frame
    except Exception:
        pass


def process_captures(window):
    """Advance pending captures one frame. Call from the render thread
    (post_frame), before swap_buffers, with the GL context current.

    Each request walks: front (raise the window) -> settle (let it composite)
    -> capture. We pump one frame per step via request_render.
    """
    with _lock:
        if not _pending:
            return
        reqs = _pending[:]
        _pending.clear()

    from meltygui.core.melty import Melty
    unfinished = []
    for req in reqs:
        try:
            if req["stage"] == "tile":
                path = _capture_tile(req["name"])
                if path is not None:
                    req["path"] = path
                    req["event"].set()
                else:
                    # No cached tile for this window -> fall back to the on-screen
                    # front -> settle -> framebuffer-read flow.
                    req["stage"] = "front"
                    unfinished.append(req)
                continue
            if req["stage"] == "front":
                mw = _find_window(req["name"])
                if mw is None:
                    req["error"] = (f"no window named {req['name']!r}; "
                                    f"available: {list_window_names()}")
                    req["event"].set()
                    continue
                # A closed window early-returns from its render (draw None),
                # so open it. Clear both the draw_state flag and the stored
                # window_args, since the renderer re-applies kwargs["closed"]
                # each frame.
                mw.draw_state.closed = False
                if isinstance(mw.window_args, dict):
                    mw.window_args["closed"] = False
                Melty.move_window_to_front(mw.draw_state)
                req["stage"] = "settle"
                req["frames_left"] = _SETTLE_FRAMES
                unfinished.append(req)
            elif req["stage"] == "settle":
                req["frames_left"] -= 1
                if req["frames_left"] <= 0:
                    req["stage"] = "capture"
                unfinished.append(req)
            elif req["stage"] == "capture":
                req["path"] = _capture(window, req["name"])
                req["event"].set()
        except Exception as e:
            req["error"] = str(e)
            req["event"].set()

    if unfinished:
        with _lock:
            _pending.extend(unfinished)
        _nudge()  # keep frames coming while staged requests advance


_view_pending = []


def request_view_capture(draw_state, requested_frame, reopen_menu_ds=None,
                         on_captured=None):
    """Queue a deferred framebuffer capture of a single VIEW (any draw_state's
    on-screen rect), not a whole window. Serviced by process_take_screenshot_flags
    after `_SETTLE_FRAMES` -- enough frames for the window front-move to composite
    and the closed context menu to clear from the framebuffer.

    `requested_frame` is Melty.frame_count at request time. `reopen_menu_ds`, if
    given, is the context menu's draw_state to reopen once the shot lands.
    `on_captured`, if given, is called with the saved PNG path on the render
    thread once the shot lands (not called if the capture fails).
    Call on the render thread (from the menu's render).
    """
    _view_pending.append({
        "draw_state": draw_state,
        "requested_frame": requested_frame,
        "reopen_menu_ds": reopen_menu_ds,
        "on_captured": on_captured,
    })
    _nudge()


_region_pending = []


def request_region_capture(left, top, w, h, requested_frame, name="screenshot",
                           on_captured=None):
    """Queue a deferred framebuffer capture of an arbitrary on-screen box
    (window points) — the region screenshot tool's drag rectangle. Serviced
    by process_take_screenshot_flags after `_SETTLE_FRAMES`, so the frame the
    box was drawn on (crosshair / selection overlay) has cleared before the
    pixels are read. `on_captured(path)` runs on the render thread once the
    PNG is written. Call on the render thread."""
    _region_pending.append({
        "rect": (left, top, w, h), "requested_frame": requested_frame,
        "name": name, "on_captured": on_captured,
    })
    _nudge()


def _process_region_captures(window):
    if not _region_pending:
        return
    from meltygui.core.melty import Melty
    still = []
    for req in _region_pending:
        if Melty.frame_count - int(req["requested_frame"]) < _SETTLE_FRAMES:
            still.append(req)
            continue
        path = None
        try:
            path = _capture_points(window, *req["rect"], req["name"])
        except Exception as e:
            print(f"Screenshot (region) failed: {e}")
        if path is not None and req.get("on_captured") is not None:
            try:
                req["on_captured"](path)
            except Exception as e:
                print(f"Screenshot on_captured callback failed: {e}")
    _region_pending[:] = still
    if still:
        _nudge()


def process_take_screenshot_flags(window):
    """Service deferred per-view screenshots queued from the context menu (and
    the region tool's drag boxes — _process_region_captures). Call from the
    render thread (post_frame), with the GL context current.

    The context-menu screenshot button fronts the window, queues the view via
    request_view_capture, and closes the menu -- all during one frame's draw. We
    then wait `_SETTLE_FRAMES` so the front-move composites the window on top and
    the closed menu has cleared, then grab the view's rect and reopen the menu.
    Pumps frames while waiting.
    """
    _process_region_captures(window)
    if not _view_pending:
        return
    from meltygui.core.melty import Melty
    still = []
    for req in _view_pending:
        if Melty.frame_count - int(req["requested_frame"]) < _SETTLE_FRAMES:
            still.append(req)  # not settled yet
            continue
        ds = req["draw_state"]
        path = None
        try:
            path = _capture_view(window, ds)
        except Exception as e:
            name = getattr(ds, "name", None) or "view"
            print(f"Screenshot (view) failed for {name!r}: {e}")
        if path is not None and req.get("on_captured") is not None:
            try:
                req["on_captured"](path)
            except Exception as e:
                print(f"Screenshot on_captured callback failed: {e}")
        _reopen_context_menu_ds(req.get("reopen_menu_ds"))
    _view_pending[:] = still
    if still:
        _nudge()  # keep frames coming until the window is fronted & menu gone


def _reopen_context_menu_ds(menu_ds):
    """Reopen a context menu after its screenshot lands. The menu set `_reopen`
    on its own draw_state. Reopening means flipping the owning view's
    `context_menu_open` back on (its source of truth) and clearing the menu's
    `closed`, then re-rendering the owner."""
    if menu_ds is None or not getattr(menu_ds, "_reopen", False):
        return
    menu_ds._reopen = False
    menu_ds.closed = False
    owner = getattr(menu_ds, "_raw_input_value", None)  # the view that owns the menu
    if owner is not None:
        owner.context_menu_open = True
        try:
            owner.invalidate_up(max_depth=5)
        except Exception:
            pass
    _nudge()


def _find_window(name):
    from meltygui.core.melty import Melty
    wins = [mw for mw in Melty.registered_windows.values()
            if getattr(mw, "name", None) and getattr(mw, "draw_state", None) is not None]
    # Prefer an exact name; fall back to case-insensitive substring. In both
    # cases the last match is the most-recently-fronted window.
    exact = [mw for mw in wins if mw.name == name]
    if exact:
        return exact[-1]
    sub = [mw for mw in wins if name.lower() in mw.name.lower()]
    if sub:
        return sub[-1]
    return None


def _capture(window, name):
    """Grab a whole window's on-screen rect to a PNG (the MCP/window path)."""
    mw = _find_window(name)
    if mw is None:
        raise ValueError(f"no window named {name!r}; available: {list_window_names()}")
    return _capture_rect(window, mw.draw_state, mw.name)


def _capture_view(window, draw_state):
    """Grab a single VIEW's on-screen rect to a PNG. Same framebuffer read as
    `_capture`, but bounded to the given draw_state's rect rather than a whole
    top-level window -- so the context menu can shoot just the view it's for."""
    name = getattr(draw_state, "name", None) or "view"
    return _capture_rect(window, draw_state, name)


def _capture_rect(window, ds, name):
    """Read draw_state `ds`'s on-screen rect from GL_BACK and save it as a PNG
    named after `name`. The draw_state supplies the rect (left/top/width/height
    in window points); shared by the window and per-view capture paths."""
    left, top, w, h = ds.left, ds.top, ds.width, ds.height
    if not w or not h:
        raise ValueError(f"{name!r} has no size ({w}x{h}); is it open?")
    return _capture_points(window, left, top, w, h, name)


def _capture_points(window, left, top, w, h, name):
    """Read the on-screen rect (left/top/width/height in WINDOW POINTS) from
    GL_BACK and save it as a PNG named after `name`. The one framebuffer
    reader: window / view captures pass a draw_state's box, the region tool
    passes the user's drag box."""
    import meltygui.core.windowing.window_api as glfw
    import numpy as np
    import OpenGL.GL as gl
    from PIL import Image

    from meltygui.core.melty import Melty

    fb_w, fb_h = glfw.get_framebuffer_size(window)
    win_w, win_h = glfw.get_window_size(window)
    scale = (fb_w / win_w) if win_w else 1.0
    # Window points are CONTENT coordinates: in the transparent frameless
    # window the content sits inset by the shadow margin inside the
    # framebuffer (Melty.frame_origin, framebuffer px - the same offset the
    # masks / tile captures apply), so a box at the top of the screen read
    # the transparent margin above the content without this.
    origin_x, origin_y = (int(v) for v in (Melty.frame_origin or (0, 0)))

    # Rect in framebuffer pixels, clamped to the framebuffer.
    x0 = max(0, min(int(round(left * scale)) + origin_x, fb_w))
    y_top = max(0, min(int(round(top * scale)) + origin_y, fb_h))
    pw = max(1, min(int(round(w * scale)), fb_w - x0))
    ph = max(1, min(int(round(h * scale)), fb_h - y_top))
    y_bottom = fb_h - (y_top + ph)  # GL origin is bottom-left

    gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, 1)
    # A window that presents float buffers has no back buffer: its frame is read from the scene.
    import meltygui.core.graphics.scene_target as scene_target
    path = _shot_path(name)
    data = scene_target.read_presented(x0, y_bottom, pw, ph)
    if data is not None:
        _save_linear(path, np.flipud(data))
        return str(path)
    gl.glReadBuffer(gl.GL_BACK)
    data = gl.glReadPixels(x0, y_bottom, pw, ph, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE)

    if isinstance(data, bytes):
        arr = np.frombuffer(data, dtype=np.uint8)
    else:
        arr = np.asarray(data, dtype=np.uint8).ravel()
    arr = arr.reshape(ph, pw, 4)
    arr = np.flipud(arr)  # bottom-left -> top-left origin

    # A PQ window's back buffer holds Rec. 2020 PQ codes: the PNG says so, or a reader takes them for sRGB.
    from PIL import PngImagePlugin
    from meltygui.core.graphics import wayland_color
    notes = PngImagePlugin.PngInfo()
    if wayland_color.applied() == 'pq':
        notes.add(b'cICP', bytes((9, 16, 0, 1)))
    Image.fromarray(arr, "RGBA").save(path, pnginfo=notes)
    return str(path)


SHOT_WHITE = 203.0      # nits a colour of 1.0 is written at in an HDR screenshot (BT.2408, what readers divide by)


def _save_linear(path, linear):
    """Linear light (h, w, 4) float32, straight alpha, row 0 on top, as a PNG that loses nothing: 8-bit
    sRGB when every pixel is inside sRGB, else 16-bit Rec. 2020 PQ with a cICP chunk
    (image_load.write_png16), which keeps what is brighter than white or outside sRGB."""
    import numpy as np
    from PIL import Image
    rgb = linear[..., :3]
    if rgb.min() < -1e-3 or rgb.max() > 1.0 + 1e-3:
        from meltygui import image_load
        image_load.write_png16(path, linear, SHOT_WHITE)
        return
    rgb = np.clip(rgb, 0.0, 1.0)
    encoded = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * np.power(rgb, 1.0 / 2.4) - 0.055)
    out = np.empty(linear.shape, dtype=np.uint8)
    out[..., :3] = np.round(encoded * 255.0)
    out[..., 3] = np.round(np.clip(linear[..., 3], 0.0, 1.0) * 255.0)
    Image.fromarray(out, "RGBA").save(path)


def _shot_path(window_name):
    """A fresh timestamped PNG path under the configured shot dir (created)."""
    shot_dir = _shot_dir()
    shot_dir.mkdir(parents=True, exist_ok=True)
    safe = "".join(c if c.isalnum() else "_" for c in window_name)[:40] or "window"
    return shot_dir / f"{safe}_{int(time.time())}.png"


def _capture_tile(name):
    """Read window `name`'s cached offscreen blit tile straight from its FBO and
    save a PNG. Returns the path, or None if the window has no usable tile (the
    caller then falls back to the framebuffer capture).

    Reading the tile sidesteps window-overlay artifacts: the tile holds the
    window's own composited pixels regardless of what's stacked on top of it on
    screen. Must run on the render thread with the GL context current.
    """
    import numpy as np
    import OpenGL.GL as gl
    from PIL import Image
    from meltygui.core.melty import Melty
    from meltygui.core.cache.tile_cache import _tile_pixel_size

    mw = _find_window(name)
    if mw is None:
        return None
    ds = getattr(mw, "draw_state", None)
    cache = getattr(Melty, "cache", None)
    tile_id = getattr(ds, "_tile_id", None) if ds is not None else None
    tiles = getattr(cache, "_tiles", None) if cache is not None else None
    if tile_id is None or tiles is None:
        return None
    tile = tiles.get(tile_id)
    if tile is None:
        return None
    w, h = _tile_pixel_size(tile)
    if not w or not h or tile.fbo in (None, -1):
        return None

    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, tile.fbo)
    gl.glReadBuffer(gl.GL_COLOR_ATTACHMENT0)
    gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, 1)
    # Content is top-anchored in a possibly bottom-padded texture: the logical
    # w x h pixels live in the texture rows [alloc_h - h, alloc_h), not at y=0.
    alloc_h = _tile_pixel_size(tile, allocated=True)[1]
    # Tiles hold LINEAR scRGB (fp16, hdr_color.py): read floats, saved as they are (_save_linear).
    data = gl.glReadPixels(0, int(alloc_h) - int(h), int(w), int(h), gl.GL_RGBA, gl.GL_FLOAT)
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, Melty.default_framebuffer())  # restore main frame's target

    lin = np.flipud(np.asarray(data, dtype=np.float32).reshape(int(h), int(w), 4))  # GL origin is bottom-left -> top-left

    path = _shot_path(mw.name)
    _save_linear(path, lin)
    return str(path)
