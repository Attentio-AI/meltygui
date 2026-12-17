"""The OS window's frame edges in screen coordinates, between the display's walls.

Each frame begin_frame folds what the window system did into the model (a
compositor move or resize, our own requests landing), the background right-drag
queues drags of the frame's own edges (queue_drag), a @gui root solves them with
its views (prototype_snapshot / prototype_commit, gui_native_collision.py) and a
root without one through solve, and flush sends the result as one size and move
request. An available adjustment path AND geometry decide whether the native
frame can move; "walls" mode means it cannot. The GLFW, Wayland and Cocoa
adapters honor those capabilities. ``docs/WINDOW_COLLISION_COLUMNS.md`` is the
behavior contract.
"""
import meltygui.core.windowing.window_api as glfw

# Smallest OS window a drag of its own edges leaves (content px) without a @gui
# root: a drag past it pushes the other edge instead of collapsing the window.
MIN_SIZE = (320.0, 200.0)
# Frames a requested move may stay unseen in the feed before the observed
# position is taken as the truth (a compositor refusal we didn't predict).
INFLIGHT_FRAMES = 12

_AXIS = {"x": 0, "y": 1}

# Survives hotswap (a re-exec reuses the existing dict); the edge dicts keep
# their identity across frames. surface.py swaps it per OS window.
_STATE = globals().get("_STATE") or {
    "edges": {"x": [{"x": 0.0}, {"x": 0.0}], "y": [{"y": 0.0}, {"y": 0.0}]},
    "screen": {"x": [{"x": 0.0}, {"x": 0.0}], "y": [{"y": 0.0}, {"y": 0.0}]},
    "mode": "walls", "generation": 0,
    "expected": [None, None], "inflight": [None, None], "size_expected": [None, None],
    "pending": {"x": [], "y": []}, "frame": -1,
}
# The OS near edge's motion the surface has not applied yet: a solve moves the
# model edge in frame N, the surface moves at frame N+1's start (apply_rebase).
_STATE.setdefault("unapplied", [0.0, 0.0])
# A move we asked for before the feed's first read (the launch frame): folded
# into the first observation so it never reads as the compositor's.
_STATE.setdefault("own_move_pending", [0.0, 0.0])
_STATE.setdefault("window_id", None)
# The feed's own far edge (x + width) per axis as last observed: a foreign
# change is classified against THIS (one frame edge), not against our size.
_STATE.setdefault("feed_far", [None, None])
# The move we last asked for per axis (flush). A foreign move that exactly
# cancels it is the compositor REFUSING it (a gap we don't see: the
# floating-window top gap, a bar), and the edge we tried to move is walled
# there: `learned` = [near_or_None, far_or_None] per axis. Confirmed limits
# survive release; forget them when the work area changes or the compositor
# actually lets the edge pass. Relearning on every drag makes a 1px bounce.
_STATE.setdefault("last_offset", [0, 0])
# Outstanding content sizes, oldest first. Retire an acknowledged prefix
# so an older request cannot rewind a newer drag, but a later compositor
# resize to a previously used size is still accepted. The size observation
# may stay unchanged while a request is in flight, bounded by its age.
_STATE.setdefault("size_requests", {"x": [], "y": []})
_STATE.setdefault("size_observed", [None, None])
_STATE.setdefault("size_request_frame", [None, None])
_STATE.setdefault("learned", {"x": [None, None], "y": [None, None]})
_STATE.setdefault("learned_area", None)
_STATE.setdefault("move_requests", {"x": [], "y": []})
_STATE.setdefault("pending_surface_collision", False)
# The right-drag of the frame's own edges per axis (solve): its start and the hand's totals.
_STATE.setdefault("gestures", {})


def _trace(msg):
    from meltygui.core.runtime.toggles import Toggles
    if Toggles.Melty.push_os_window_edges_trace:
        print(f"[os_frame] {msg}")


def reset(reason="new window"):
    """Forget the previous window: expected position, in-flight moves and
    learned walls. A new window met the old one's numbers as a giant
    foreign change (08-27)."""
    _STATE["expected"] = [None, None]
    _STATE["inflight"] = [None, None]
    _STATE["size_expected"] = [None, None]
    _STATE["unapplied"] = [0.0, 0.0]
    _STATE["own_move_pending"] = [0.0, 0.0]
    _STATE["pending"] = {"x": [], "y": []}
    _STATE["gestures"] = {}
    _STATE["last_offset"] = [0, 0]
    _STATE["learned"] = {"x": [None, None], "y": [None, None]}
    _STATE["learned_area"] = None
    _STATE["size_requests"] = {"x": [], "y": []}
    _STATE["size_observed"] = [None, None]
    _STATE["size_request_frame"] = [None, None]
    _STATE["move_requests"] = {"x": [], "y": []}
    _STATE["pending_surface_collision"] = False
    _STATE["window_id"] = None
    _STATE["feed_far"] = [None, None]
    _STATE["generation"] += 1
    _trace(f"reset ({reason})")


def _enabled():
    from meltygui.core.runtime.toggles import Toggles
    return bool(Toggles.Melty.push_os_window_edges)


def mode():
    """"feed" (Wayland), "x11" (GLFW), "cocoa" (Melty Windows agreement)
    or "walls" (no reliable native adjustment: the OS edges are immovable)."""
    return _STATE["mode"]


def available():
    return _STATE["mode"] != "walls"


def edges(axis):
    """The OS frame pair on ``axis`` (screen coords; content coords in
    walls mode)."""
    return _STATE["edges"][axis]


# ---------------------------------------------------------------------------
# Observe
# ---------------------------------------------------------------------------

def _observe():
    """((x, y), (work_x, work_y, work_w, work_h), mode, (far_x, far_y),
    window_id) of the content rect on screen — the far edges from the
    SAME source as the position (the feed's own width / height; glfw's on
    X11) — or None without both geometry and a native adjustment path."""
    from meltygui.core.melty import Melty
    if Melty.native_surface is not None:
        return None  # UIKit owns fixed view bounds; use the existing walls model.
    import meltygui.core.windowing.titlebar as titlebar
    window = titlebar._studio_window()
    if not titlebar.can_adjust_window_edges(window):
        return None
    if titlebar.sys.platform == "darwin":
        from meltygui.core.windowing import melty_windows
        return melty_windows.observe(window)
    if titlebar._on_wayland():
        import meltygui.core.windowing.geometry_feed as geometry_feed
        # the Hyprland backend reports the SURFACE: shrink by the shadow
        # inset to the content (a no-op on the GNOME feed's geometry rect)
        rect, area = geometry_feed.frame_rect(inset=titlebar.window_inset()), geometry_feed.resize_workarea()
        if rect is None or area is None:
            return None
        frame = geometry_feed._current_frame() or {}     # the ACTIVE surface's window (extension.py)
        return ((float(rect[0]), float(rect[1])), tuple(float(v) for v in area), "feed",
                (float(rect[0] + rect[2]), float(rect[1] + rect[3])), frame.get("id"))
    try:
        x, y = glfw.get_window_pos(window)
        w, h = glfw.get_window_size(window)
        wa_l, wa_t, wa_r, wa_b = titlebar._workarea_for(window)
    except Exception:
        return None
    return ((float(x), float(y)), (wa_l, wa_t, wa_r - wa_l, wa_b - wa_t), "x11",
            (float(x + w), float(y + h)), id(window))


def _set_mode(new_mode):
    if _STATE["mode"] != new_mode:
        _STATE["mode"] = new_mode
        if new_mode == "walls":
            # The old coordinate space and requests no longer describe
            # geometry we can apply. Never replay their pending motion.
            reset("native adjustments unavailable")
            return
        _STATE["generation"] += 1
        _STATE["gestures"] = {}
        _STATE["expected"] = [None, None]
        _STATE["inflight"] = [None, None]
        _STATE["size_expected"] = [None, None]
        _STATE["size_requests"] = {"x": [], "y": []}
        _STATE["size_observed"] = [None, None]
        _STATE["size_request_frame"] = [None, None]
        _STATE["learned_area"] = None
        _trace(f"mode → {new_mode}")


def _observe_size(axis, size):
    """Retire acknowledged requests; only outstanding sizes may lag the model."""
    i = _AXIS[axis]
    recent = _STATE["size_requests"][axis]
    previous = _STATE["size_observed"][i]
    _STATE["size_observed"][i] = size
    sent = _STATE["size_request_frame"][i]
    if sent is not None and _STATE["frame"] - sent > INFLIGHT_FRAMES:
        recent.clear()
    matches = [k for k, requested in enumerate(recent) if abs(size - requested) < 1.0]
    if matches:
        del recent[:matches[-1] + 1]
    elif previous is None or abs(size - previous) >= 1.0:
        recent.clear()                   # a new, unrequested compositor size
    if not recent:
        _STATE["size_request_frame"][i] = None
    return bool(recent)


def begin_frame():
    """Start of the frame, right after Melty.display_size is stamped: bring
    the OS model up to date with what is real — the content size (our own
    resizes land at frame start, a compositor's through the resize
    callback) and the observed position — and fold in what we did not
    request."""
    from meltygui.core.melty import Melty
    _STATE["frame"] = Melty.frame_count
    display = Melty.display_size
    if not display or not display[0] or not display[1]:
        return
    size = (float(display[0]), float(display[1]))
    observed = _observe() if _enabled() else None
    if observed is None:
        _set_mode("walls")
        for axis, i in _AXIS.items():
            near, far = _STATE["edges"][axis]
            near[axis], far[axis] = 0.0, size[i]
        return
    (pos, area, new_mode, feed_far, window_id) = observed
    _set_mode(new_mode)
    if _STATE["window_id"] is not None and window_id != _STATE["window_id"]:
        reset(f"window {_STATE['window_id']} → {window_id}")
    _STATE["window_id"] = window_id
    if _STATE.get("learned_area") != tuple(area):
        _STATE["learned"] = {"x": [None, None], "y": [None, None]}
        _STATE["learned_area"] = tuple(area)
    if not _any_button_down():
        _STATE["last_offset"] = [0, 0]
    for axis, i in _AXIS.items():
        scr_near, scr_far = _STATE["screen"][axis]
        scr_near[axis], scr_far[axis] = area[i], area[i] + area[i + 2]
        near, far = _STATE["edges"][axis]
        requested_size = (bool(_STATE["size_requests"][axis])
                          and _STATE["size_expected"][i] is not None
                          and abs(feed_far[i] - pos[i] - _STATE["size_expected"][i]) < 1.0)
        size_pending = _observe_size(axis, size[i])
        expected = _STATE["expected"][i]
        if expected is None:                      # first sight
            # A launch-fit move requested before this sight lands a frame
            # or two later: see the model where it will be, or the landing
            # reads as a foreign near resize.
            pending = _STATE["own_move_pending"][i]
            _STATE["own_move_pending"][i] = 0.0
            at = pos[i] + pending
            near[axis], far[axis] = at, at + size[i]
            _STATE["expected"][i] = at
            if pending:
                _STATE["inflight"][i] = Melty.frame_count
            _STATE["size_expected"][i] = size[i]
            _STATE["feed_far"][i] = feed_far[i]
            _trace(f"{axis}: first sight near={pos[i]:.0f} size={size[i]:.0f}")
            continue
        # Position: our requests land a frame or two later; before then the
        # model already has them and the observation is behind.
        if pos[i] != expected:
            flight = _STATE["inflight"][i]
            asked = _STATE["last_offset"][i]
            # A move whose SIZE landed at a different position is not
            # necessarily "still landing": the compositor can clamp only
            # part of a move, or shift a resize to respect its own inset.
            # Fold that constraint in now, read off the FEED's own far edge
            # (its size = far - pos): only the compositor's committed state
            # shows the new size at the old position.
            refused = (asked and (pos[i] - expected) * asked < 0
                       and _STATE["size_expected"][i] is not None
                       and abs((feed_far[i] - pos[i]) - _STATE["size_expected"][i]) < 1.0)
            # An older requested box is an in-flight reply, not a refusal of
            # the latest move. Rebasing to it would send the offset twice.
            moves = _STATE["move_requests"][axis]
            observed_box = (pos[i], feed_far[i] - pos[i])
            older_reply = any(abs(observed_box[0] - at) < 1.0 and abs(observed_box[1] - extent) < 1.0
                              for at, extent in moves)
            if older_reply:
                refused = False
            constrained = requested_size and _any_button_down() and not older_reply
            if flight is not None and Melty.frame_count - flight <= INFLIGHT_FRAMES and not (refused or constrained):
                pass                              # still landing
            else:
                _STATE["move_requests"][axis].clear()
                d = pos[i] - expected
                _STATE["expected"][i] = pos[i]
                _STATE["inflight"][i] = None
                far_seen = _STATE["feed_far"][i]
                far_held = far_seen is not None and abs(feed_far[i] - far_seen) < 1.0
                _STATE["feed_far"][i] = feed_far[i]
                _foreign_change(axis, d, size[i], far_held, constrained=constrained)
                continue
        else:
            _STATE["inflight"][i] = None
            _STATE["move_requests"][axis].clear()
            # A native box can be acknowledged before the compositor applies
            # its decoration clamp. While pressing into the display boundary,
            # retain the requested direction: the later 1px correction is a
            # refusal, not a foreign move that grants another pixel of growth.
            asked = _STATE["last_offset"][i]
            at_wall = ((asked < 0 and pos[i] <= scr_near[axis] + 0.5)
                       or (asked > 0 and feed_far[i] >= scr_far[axis] - 0.5))
            if not at_wall:
                _STATE["last_offset"][i] = 0
            _STATE["feed_far"][i] = feed_far[i]
        # Size: ours lands at frame start (size_expected); anything else is
        # the compositor's - the far edge moved. While an older request of ours
        # lands, the model already holds the newest one.
        if size[i] != far[axis] - near[axis] and not size_pending:
            if _STATE["size_expected"][i] != size[i]:
                _trace(f"{axis}: foreign far edge {far[axis]:.0f} → {near[axis] + size[i]:.0f}")
            far[axis] = near[axis] + size[i]
        if not size_pending:
            _STATE["size_expected"][i] = size[i]
    for axis in _AXIS:
        _walls_to_edges(axis)


def _walls_to_edges(axis):
    """An OS edge already PAST the screen wall (the window dragged partly off
    the screen by the compositor's own move; Hyprland's reserved strip
    moving the work area's edge under it) is where it is: the wall on that
    side moves out to the edge for this frame's solves. Left at the work
    area, a drag snapped the edge back onto the wall and the window
    teleported by the whole overhang (09-09)."""
    if _STATE["mode"] == "walls":
        return
    near, far = _STATE["edges"][axis]
    scr_near, scr_far = _STATE["screen"][axis]
    learned = _STATE["learned"][axis]
    # Keep confirmed native limits across gestures; changing the work area
    # or accepting a native move past the limit invalidates them.
    if learned[0] is not None and near[axis] < learned[0] - 1.5:
        learned[0] = None
    if learned[1] is not None and far[axis] > learned[1] + 1.5:
        learned[1] = None
    if learned[0] is not None:
        scr_near[axis] = max(scr_near[axis], learned[0])
    if learned[1] is not None:
        scr_far[axis] = min(scr_far[axis], learned[1])
    scr_near[axis] = min(scr_near[axis], near[axis])
    scr_far[axis] = max(scr_far[axis], far[axis])


def _foreign_change(axis, d, size, far_held, constrained=False):
    """The window's near edge is ``d`` px from where we expected it and we
    asked for nothing: the compositor moved or resized the window.
    ``far_held`` — the feed's own far edge (x + width) did not move → a
    NEAR RESIZE. Otherwise a MOVE by ``d`` (a frame drag in progress moves
    with it) plus whatever the far edge did on top. Classified from ONE
    source on purpose: the feed's position against our own size read as a
    resize whenever the two were a frame apart."""
    i = _AXIS[axis]
    near, far = _STATE["edges"][axis]
    near[axis] += d
    if far_held:
        _trace(f"{axis}: foreign near resize {d:+.0f}")
    else:
        _trace(f"{axis}: foreign move {d:+.0f}")
        gesture = _STATE["gestures"].get(axis)
        if gesture is not None:
            gesture["snap"] = [value + d for value in gesture["snap"]]
    far[axis] = near[axis] + size
    asked = _STATE["last_offset"][i]
    learned = _STATE["learned"][axis]
    if constrained or (asked and d * asked < 0):
        # The compositor constrained our move/resize, possibly only partly:
        # the displaced edge is clamped THERE. Learn that wall for the
        # gesture and pull the OTHER edge back inside the work area, or the
        # next flip grew it by one more screen size.
        scr_near, scr_far = _STATE["screen"][axis]
        if d > 0:
            learned[0] = near[axis]
            far[axis] = min(far[axis], scr_far[axis])
        else:
            learned[1] = far[axis]
            near[axis] = max(near[axis], scr_near[axis])
        _trace(f"{axis}: move/resize constrained (offset {asked:+.0f}) — wall learned at "
               f"{learned[0] if d > 0 else learned[1]:.0f}")
    else:
        # This accepted, independent native move proves a saved constraint
        # no longer applies (for example, decoration policy changed).
        if learned[0] is not None and near[axis] < learned[0] - 0.5:
            learned[0] = None
        if learned[1] is not None and far[axis] > learned[1] + 0.5:
            learned[1] = None
    _STATE["size_expected"][i] = size


# ---------------------------------------------------------------------------
# Solve
# ---------------------------------------------------------------------------

def applied_origin(axis):
    """The surface's content origin on ``axis`` in SCREEN coords as it is
    APPLIED right now: the model's near edge less the motion not yet
    landed (apply_rebase). 0 with the OS level off."""
    if not _enabled():
        return 0.0
    near, _far = _STATE["edges"][axis]
    return float(near[axis] - _STATE["unapplied"][_AXIS[axis]])


def queue_drag(axis, index, inc):
    """A cursor-driven drag of the OS window's own frame edge (``index`` 0
    = near / left / top, 1 = far) by ``inc`` px — the background right-drag
    (titlebar). Solved this frame by the @gui root or by solve."""
    if inc and available():
        _STATE["pending"][axis].append((int(index), float(inc)))


def prototype_snapshot():
    """Platform observations/requests for the Rust geometry authority."""
    pairs = tuple(tuple(edge[axis] for edge in _STATE["edges"][axis]) for axis in ("x", "y"))
    screen = tuple(tuple(edge[axis] for edge in _STATE["screen"][axis]) for axis in ("x", "y"))
    pending = tuple(tuple(_STATE["pending"][axis]) for axis in ("x", "y"))
    _STATE["pending"] = {"x": [], "y": []}
    return pairs, screen, _STATE["mode"], _STATE["window_id"], pending


def prototype_commit(pairs):
    """Commit one Rust solution; begin_frame/flush still own OS acknowledgements."""
    for i, axis in enumerate(("x", "y")):
        near, far = _STATE["edges"][axis]
        _STATE["unapplied"][i] += pairs[i][0] - near[axis]
        near[axis], far[axis] = pairs[i]


def solve():
    """Frame start for a root without @gui geometry (a plain ImGui body, a
    @gui root's first frame): the background right-drags (queue_drag) move
    the OS frame's edges by themselves. Sticky, like Hyprland's right-drag
    (Lukas 09-13): an edge goes to the gesture's start plus the hand's total,
    so travel lost at a screen wall returns with the hand. An edge stops at
    its wall and pushes the other edge to keep MIN_SIZE; an outward push
    refused at a wall grows the other side by the rest."""
    from meltygui.core.melty import Melty
    if not _enabled() or _STATE["frame"] != Melty.frame_count:
        return
    from meltygui.core.input.input_handler import pointer_press_token
    press = pointer_press_token()
    released = not _any_button_down()
    gestures = _STATE["gestures"]
    for axis, i in _AXIS.items():
        own, _STATE["pending"][axis] = _STATE["pending"][axis], []
        gesture = gestures.get(axis)
        if gesture is not None and press is not None and gesture.setdefault("press", press) != press:
            del gestures[axis]                            # a new press starts a new gesture
            gesture = None
        if not own or _STATE["mode"] == "walls":
            if released:
                gestures.pop(axis, None)
            continue
        near, far = _STATE["edges"][axis]
        start = near[axis]
        if gesture is None:
            gesture = gestures[axis] = {"snap": [near[axis], far[axis]], "totals": [0.0, 0.0], "press": press}
        for index, inc in own:
            gesture["totals"][index] += inc
        near[axis], far[axis] = gesture["snap"]
        low, high = (edge[axis] for edge in _STATE["screen"][axis])
        floor = min(MIN_SIZE[i], gesture["snap"][1] - gesture["snap"][0])
        for index, total in enumerate(gesture["totals"]):
            if total:
                _drag(near, far, axis, index, gesture["snap"][index] + total, low, high, floor)
        if released:
            gestures.pop(axis, None)          # the release frame's own increment replayed, then done
        moved = near[axis] - start
        if moved:
            _STATE["unapplied"][i] += moved
            _trace(f"{axis}: OS near edge moved {moved:+.0f} (frame drag)")


def _drag(near, far, axis, index, target, low, high, floor):
    """Edge ``index`` of the frame to ``target`` between the walls ``low`` and ``high``."""
    if index == 0:
        near[axis] = min(max(target, low), high - floor)
        far[axis] = min(max(far[axis], near[axis] + floor), high)
        refused = near[axis] - target
        if refused > 0:
            far[axis] = min(far[axis] + refused, high)
    else:
        far[axis] = max(min(target, high), low + floor)
        near[axis] = max(min(near[axis], far[axis] - floor), low)
        refused = target - far[axis]
        if refused > 0:
            near[axis] = max(near[axis] - refused, low)


def content_size(display):
    """The size an app's root should be laid out at THIS frame: the OS
    model's (far - near per axis) once begin_frame has run for the frame,
    else the display's. They differ only while our own resize request is
    in flight (Hyprland answers the IPC resize a frame or two later); laid
    out at the lagging display size the root was pulled back to the old
    size for a frame and pushed out again the next (Lukas 09-13). Foreign
    sizes are folded into the model at begin_frame, so this never hides one."""
    from meltygui.core.melty import Melty
    if not _enabled() or _STATE["frame"] != Melty.frame_count:
        return display
    out = []
    for axis, i in _AXIS.items():
        near, far = _STATE["edges"][axis]
        size = far[axis] - near[axis]
        out.append(float(display[i]) if size <= 0 else float(size))
    return tuple(out)


def expect_own_move(dx, dy):
    """A window move WE requested outside flush — titlebar's launch fit
    (apply_pending_surface_size: the size and the move that keeps the
    content inside the work area, one commit). Book it like flush books
    its own: the expected position moves with it (in flight, so the feed's
    late report is not a foreign change) and the model's edges with it.
    Before the feed's first sight the move is parked for begin_frame."""
    from meltygui.core.melty import Melty
    for axis, i in _AXIS.items():
        d = float((dx, dy)[i])
        if not d:
            continue
        if _STATE["expected"][i] is None:
            _STATE["own_move_pending"][i] += d
            _trace(f"{axis}: own move {d:+.0f} parked for first sight")
            continue
        _STATE["expected"][i] += d
        _STATE["inflight"][i] = Melty.frame_count
        near, far = _STATE["edges"][axis]
        near[axis] += d
        far[axis] += d
        _trace(f"{axis}: own move {d:+.0f} (launch fit)")


def apply_rebase():
    """Frame START, from titlebar.apply_pending_surface_size — the moment
    the queued size and move are applied: the surface's origin has caught
    up with the model (applied_origin)."""
    for axis, i in _AXIS.items():
        if _STATE["unapplied"][i]:
            _trace(f"{axis}: origin moved {_STATE['unapplied'][i]:+.0f} with the surface")
            _STATE["unapplied"][i] = 0.0


def _any_button_down():
    """A mouse button is held — a hand gesture is alive (a sticky drag's lifetime)."""
    from meltygui.core.melty import Melty
    handler = getattr(Melty, "event_handler", None)
    if handler is None:
        return False
    try:
        return any(handler.is_down(b) for b in ("left_mouse", "right_mouse", "middle_mouse"))
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Apply
# ---------------------------------------------------------------------------

def flush():
    """End of the frame: the model's size / position → ONE surface request,
    applied at the next frame's start (titlebar.apply_pending_surface_size:
    size + attach-offset move in one commit). Returns the requested content
    size or None."""
    from meltygui.core.melty import Melty
    if not _enabled() or not available():
        return None
    import meltygui.core.windowing.titlebar as titlebar
    window = titlebar._studio_window()
    display = Melty.display_size
    if window is None or not display:
        return None
    size, offset = [0, 0], [0, 0]
    changed = False
    for axis, i in _AXIS.items():
        near, far = _STATE["edges"][axis]
        want = far[axis] - near[axis]
        size[i] = int(round(want))
        if size[i] != float(display[i]):
            changed = True
        recent = _STATE["size_requests"][axis]
        if recent and recent[-1] != size[i]:
            changed = True              # cancel the older request even at the observed size
        if _STATE["mode"] != "walls":
            expected = _STATE["expected"][i]
            if expected is not None and abs(near[axis] - expected) > 0.5:
                moves = _STATE["move_requests"][axis]
                previous = (expected, _STATE["size_expected"][i])
                if not moves or moves[-1] != previous:
                    moves.append(previous)
                # Keep a bounded history even if the OS feed stalls.
                del moves[:-INFLIGHT_FRAMES * 2]
                offset[i] = int(round(near[axis] - expected))
                _STATE["expected"][i] = expected + offset[i]
                _STATE["inflight"][i] = Melty.frame_count
                changed = True
        _STATE["size_expected"][i] = float(size[i])
    if not changed:
        return None
    for axis, i in _AXIS.items():
        recent = _STATE["size_requests"][axis]
        if (recent or size[i] != _STATE["size_observed"][i]) and (not recent or recent[-1] != size[i]):
            recent.append(float(size[i]))
            _STATE["size_request_frame"][i] = Melty.frame_count
    for i in range(2):
        if offset[i]:
            # A size-only follow-up must not overwrite the unacknowledged move.
            _STATE["last_offset"][i] = offset[i]
    inset = int(titlebar.window_inset())
    surface = (size[0] + 2 * inset, size[1] + 2 * inset)
    if _STATE["mode"] == "x11":
        if offset[0] or offset[1]:
            try:
                x, y = glfw.get_window_pos(window)
                glfw.set_window_pos(window, x + offset[0], y + offset[1])
            except Exception:
                pass
        titlebar.request_surface_size(window, *surface, collision=True)
    else:
        titlebar.request_surface_size(window, *surface, offset=tuple(offset) if any(offset) else None,
                                      collision=True)
    _trace(f"flush: content {size} offset {offset} → surface {surface}")
    return tuple(size)
