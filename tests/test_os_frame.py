"""core/windowing/os_frame.py: the OS window's frame edges in screen coordinates,
between the display's walls. A @gui root solves them with its views (gui_native_collision,
tested in test_gui_collision_layout.py); everything else here is the frame pair alone:

  - the OS window's own right-drag (queue_drag): grows, flips at the screen, sticky
  - foreign changes from the feed: a near RESIZE or a MOVE, classified from the feed's own far edge
  - a requested move stays "in flight" until the feed shows it (or times out)
  - compositor refusals and clamps teach walls; late replies are ours
  - no position (no extension): the display edges are immovable walls

Run: .venv/bin/python -m pytest tests/test_os_frame.py -q
"""
import pytest

from meltygui.core.melty import Melty
from meltygui.core.runtime.toggles import Toggles
from meltygui.core.windowing import os_frame, titlebar as tb



class Studio:
    """A fake screen: the OS window's content rect on it, the work area,
    the requests the model files."""

    def __init__(self, x=400.0, y=300.0, w=3000.0, h=1500.0, area=(0.0, 0.0, 3840.0, 2160.0)):
        self.pos = [x, y]
        self.size = [w, h]
        self.feed_size = [w, h]                     # the compositor's own size: lands with the move (land())
        self.area = area
        self.requests = []
        self.mode = "feed"

    def observe(self):
        if self.mode is None:
            return None
        return (tuple(self.pos), self.area, self.mode,
                (self.pos[0] + self.feed_size[0], self.pos[1] + self.feed_size[1]), getattr(self, "window_id", 1))

    def request(self, window, w, h, offset=None, collision=False):
        self.requests.append((w, h, tuple(offset) if offset else None))
        if getattr(self, "size_lag", 0):
            # the compositor answers `size_lag` frames later: sizes queue up
            self._queued = getattr(self, "_queued", []) + [[[float(w), float(h)], getattr(self, "_frame", 0)]]
            self._offset = offset
            return
        # what the next frame start does: the size lands, the move a
        # frame later (land())
        self.size = [float(w), float(h)]
        self._offset = offset

    def land(self):
        self._frame = getattr(self, "_frame", 0) + 1
        queued = getattr(self, "_queued", None)
        while queued and self._frame - queued[0][1] >= getattr(self, "size_lag", 0):
            self.size = queued.pop(0)[0]          # a request lands `size_lag` frames after it was made, oldest first
        self.feed_size = list(self.size)          # the compositor processed the request: its size shows
        offset = getattr(self, "_offset", None)
        if offset and getattr(self, "refuse_moves", False):
            self._offset = None                   # ... but it keeps the position (a clamp we don't know)
            return
        if offset:
            self.pos = [self.pos[0] + offset[0], self.pos[1] + offset[1]]
            self._offset = None


@pytest.fixture
def studio(monkeypatch):
    st = Studio()
    monkeypatch.setattr(Toggles.Melty, "push_os_window_edges", True)
    monkeypatch.setattr(Toggles.Melty, "push_os_window_edges_trace", False)
    monkeypatch.setattr(os_frame, "_observe", st.observe)
    monkeypatch.setattr(tb, "request_surface_size", st.request)
    monkeypatch.setattr(tb, "_studio_window", lambda: object())
    monkeypatch.setattr(tb, "window_inset", lambda: 0)
    monkeypatch.setattr(Melty, "frame_count", 10, raising=False)
    fresh = dict(mode="walls", expected=[None, None], inflight=[None, None],
                 size_expected=[None, None], pending={"x": [], "y": []},
                 unapplied=[0.0, 0.0], own_move_pending=[0.0, 0.0],
                 window_id=None, feed_far=[None, None], gestures={},
                 last_offset=[0, 0], learned={"x": [None, None], "y": [None, None]}, learned_area=None,
                 size_requests={"x": [], "y": []}, size_observed=[None, None], size_request_frame=[None, None],
                 move_requests={"x": [], "y": []}, pending_surface_collision=False)
    os_frame._STATE.update(fresh, generation=os_frame._STATE["generation"] + 1)
    st.frame = _frame_maker(st)
    yield st
    os_frame._STATE.update(fresh)


def _frame_maker(st):
    def frame():
        """One frame of a root without @gui geometry: land last frame's move,
        begin (feed + size), poll the background drag, solve, flush the request."""
        Melty.frame_count += 1
        st.land()
        os_frame.apply_rebase()                    # apply_pending_surface_size's hook
        Melty.display_size = tuple(st.size)
        os_frame.begin_frame()
        tb.poll_os_window_drag()
        os_frame.solve()
        return os_frame.flush()
    return frame


def os_x():
    near, far = os_frame.edges("x")
    return near["x"], far["x"]


def os_y():
    near, far = os_frame.edges("y")
    return near["y"], far["y"]


@pytest.fixture
def hand(monkeypatch):
    """A mouse button held for the whole test (the sticky gesture's lifetime)."""
    monkeypatch.setattr(os_frame, "_any_button_down", lambda: True)
def test_os_window_right_drag_grows_then_flips_at_the_screen(studio):
    # no root windows: the OS window's own drag solves against the screen alone
    studio.frame()                                   # observe native adjustment support first
    os_frame.queue_drag("x", 1, 300)
    assert studio.frame() == (3300, 1500)
    assert os_x() == (400.0, 3700.0) and studio.requests[-1] == (3300, 1500, None)
    os_frame.queue_drag("x", 1, 300)                 # 140 of room left: the rest moves the studio
    studio.frame()
    assert os_x() == (240.0, 3840.0) and studio.requests[-1] == (3600, 1500, (-160, 0))
    # top-left mode drags the near edge; it can't collapse below MIN_SIZE
    os_frame.queue_drag("x", 0, 5000)
    studio.frame()
    near, far = os_x()
    assert far - near == os_frame.MIN_SIZE[0] and far == 3840.0
    # the y axis is the same machinery, independent
    assert os_frame.edges("y")[0]["y"] == 300.0


def test_foreign_near_resize_is_folded_in_without_a_request(studio):
    studio.frame()
    # the compositor resizes from the LEFT: x +250, width -250 (far edge still)
    studio.pos[0] += 250.0
    studio.size[0] -= 250.0
    studio.frame()
    assert os_x() == (650.0, 3400.0)
    assert studio.requests == []                        # nothing of ours to request


def test_foreign_move_carries_the_frame_along(studio):
    studio.frame()
    studio.pos[0] += 500.0                              # a Super+drag: same size, new place
    studio.frame()
    assert os_x() == (900.0, 3900.0) and studio.requests == []


def test_a_requested_move_stays_in_flight_until_the_feed_shows_it(studio, monkeypatch):
    studio.frame()
    os_frame.queue_drag("x", 1, 600)                    # far edge blocked at the screen: flips
    studio.frame()                                      # requests the -160 move
    assert os_frame._STATE["expected"][0] == 240.0 and os_frame._STATE["inflight"][0] is not None
    # the feed hasn't shown it yet (land() is skipped): the model keeps 240
    monkeypatch.setattr(studio, "land", lambda: None)
    studio.frame()
    assert os_x()[0] == 240.0 and os_frame._STATE["inflight"][0] is not None
    # ... for INFLIGHT_FRAMES; then the observed position is the truth again
    for _ in range(os_frame.INFLIGHT_FRAMES + 1):
        studio.frame()
    assert os_x()[0] == 400.0 and os_frame._STATE["inflight"][0] is None


def test_without_a_position_the_display_edges_are_walls(studio):
    studio.mode = None
    studio.frame()
    assert os_frame.mode() == "walls" and os_x() == (0.0, 3000.0)
    os_frame.queue_drag("x", 1, 400)                    # 400 past the display: not taken
    studio.frame()
    assert os_x() == (0.0, 3000.0) and studio.requests == []
    assert os_frame._STATE["pending"]["x"] == []


def test_background_right_drag_is_solved_in_the_same_frame(studio, monkeypatch):
    """poll_os_window_drag at frame start: the event's increment reaches the
    OS edge in THIS frame's solve, not the next."""
    from types import SimpleNamespace
    from unittest.mock import MagicMock
    handler = MagicMock()
    handler.is_down.return_value = True
    monkeypatch.setattr(Melty, "event_handler", handler, raising=False)
    monkeypatch.setattr(Melty, "events", {tb._RESIZE_ID: {"non_blocking_right_mouse_dragged": SimpleNamespace(total_dx=80.0, total_dy=0.0)}}, raising=False)
    tb._rdrag = None
    try:
        studio.frame()                                  # the drag is polled + solved in this frame
        assert os_x() == (400.0, 3480.0) and studio.requests[-1] == (3080, 1500, None)
    finally:
        tb._rdrag = None
        monkeypatch.setattr(Melty, "events", {}, raising=False)


def test_a_new_window_never_meets_the_old_windows_numbers(studio):
    """An app restart in the same process (or the feed switching windows):
    the model resets to first sight instead of reading the new window's
    position as a giant foreign change of the old one."""
    studio.frame()
    os_frame.queue_drag("x", 1, 600)                    # leaves a booked move + expected position
    studio.frame()
    assert os_frame._STATE["unapplied"][0] == -160.0
    os_frame.reset("restart")
    assert os_frame._STATE["unapplied"] == [0.0, 0.0]   # the booked re-base died with the old window
    studio.window_id = 2
    studio.pos = [1500.0, 800.0]
    studio.size = [2000.0, 1000.0]
    studio.land = lambda: None
    studio.frame()
    assert os_x() == (1500.0, 3500.0)
    assert os_frame._STATE["unapplied"] == [0.0, 0.0] and os_frame._STATE["expected"][0] == 1500.0
    assert studio.requests[-1][0] == 3600                # nothing new requested since
    # the feed switching windows mid-session (no init) is caught by the id too
    studio.window_id = 3
    studio.pos = [700.0, 800.0]
    studio.frame()
    assert os_x()[0] == 700.0


def test_foreign_change_is_classified_from_the_feeds_own_far_edge(studio):
    """The feed's position and our size can be a frame apart: a move whose
    size change reaches us first must not read as a near resize."""
    studio.frame()
    # the feed reports a move (+500) and, on the same rect, a smaller width;
    # our content size is still the old one this frame
    studio.pos[0] += 500.0
    studio.size[0] -= 500.0
    saved = studio.size[0]
    studio.size[0] += 500.0                             # display_size lags: still 3000
    studio.frame()
    assert os_x()[0] == 900.0
    studio.size[0] = saved
    studio.frame()
    assert os_x() == (900.0, 3400.0)


def test_an_os_edge_already_past_the_screen_wall_is_the_wall(studio):
    """The window dragged partly off the screen by the compositor (Hyprland:
    a hand move; the work area's reserved strip): its OS edge sits PAST
    the screen wall. The wall is then where the edge is: a drag further
    out is blocked and flips (the other side grows), a drag inward moves
    it, never a snap back onto the wall, which teleported the window by
    the whole overhang and grew it by as much on the other side (09-09)."""
    studio.pos[0] = -375.0                                  # 475 past the work area's left edge (100)
    studio.area = (100.0, 0.0, 7580.0, 2160.0)
    studio.frame()
    assert os_x() == (-375.0, 2625.0)
    os_frame.queue_drag("x", 0, -80)                        # top-left drag outward: blocked, flips
    studio.frame()
    assert os_x() == (-375.0, 2705.0) and studio.requests[-1] == (3080, 1500, None)
    os_frame.queue_drag("x", 0, 80)                         # inward: the edge moves, the window with it
    studio.frame()
    assert os_x() == (-295.0, 2705.0) and studio.requests[-1] == (3000, 1500, (80, 0))
    studio.frame()                                          # the move lands
    assert studio.pos[0] == -295.0
    # the far side the same way: the window's bottom below the work area
    studio.pos[1], studio.size[1] = 700.0, 1500.0           # bottom at 2200, 40 past the wall (2160)
    studio.frame()
    os_frame.queue_drag("y", 1, 50)                         # bottom-right drag down: blocked, flips upward
    studio.frame()
    assert os_y() == (650.0, 2200.0) and studio.requests[-1] == (3000, 1550, (0, -50))


def test_a_refused_move_teaches_the_wall_and_the_far_edge_never_ratchets_past_the_screen(studio, hand):
    """The studio at y=1 (Hyprland's floating top clamp; the work area says
    0) with its bottom on the display's bottom: the background right-drag
    pushed down is blocked, the flip asks to move up 1 and grow 1, the
    compositor grows it but keeps y=1 — the bottom is 1 px below the
    display. Before: read back as a foreign move with the bottom "where it
    is", the next frame flipped by 1 again — 1 px per frame below the
    display for as long as the hand pushed (09-13). Now the refused move
    teaches the wall, the bottom is pulled back onto the work area, and
    every further frame holds."""
    studio.pos = [400.0, 1.0]
    studio.size = [3000.0, 2159.0]                   # bottom on the work area's bottom (2160)
    studio.refuse_moves = True
    studio.frame()
    for k in range(6):
        os_frame.queue_drag("y", 1, 20)
        studio.frame()
        assert studio.pos[1] == 1.0
        assert studio.pos[1] + studio.size[1] <= 2160.0 + 1.0, (k, studio.pos, studio.size)
    for _ in range(3):
        studio.frame()
    assert studio.pos[1] + studio.size[1] == 2160.0 and os_y() == (1.0, 2160.0)


@pytest.mark.parametrize('axis', ['x', 'y'])
@pytest.mark.parametrize('inset', [1., 2.])
def test_compositor_clamp_after_acknowledgement_does_not_retry_on_next_drag(
        studio, hand, monkeypatch, axis, inset):
    """The requested origin lands before a compositor decoration clamp does."""
    i = 0 if axis == 'x' else 1
    limit = studio.area[i + 2]
    studio.pos[i] = inset
    studio.size[i] = studio.feed_size[i] = limit - inset
    studio.frame()
    os_frame.queue_drag(axis, 1, 20.)
    studio.frame()
    studio.frame()  # Native reply briefly acknowledges origin zero.
    assert studio.pos[i] == 0.
    studio.pos[i] = inset   # The compositor clamps it on the following update.
    os_frame.queue_drag(axis, 1, 20.)
    studio.frame()
    assert os_frame._STATE['learned'][axis][0] == inset
    assert studio.size[i] == limit - inset
    assert os_frame.edges(axis)[0][axis] == inset
    studio.frame()

    for _ in range(2):
        monkeypatch.setattr(os_frame, '_any_button_down', lambda: False)
        studio.frame()
        monkeypatch.setattr(os_frame, '_any_button_down', lambda: True)
        # A new gesture shrinks and fills the display again. Its confirmed
        # native boundary must not bounce back to zero and relearn the inset.
        for delta in (-100., 120., 20., 0., 0.):
            if delta:
                os_frame.queue_drag(axis, 1, delta)
            studio.frame()
            assert os_frame.edges(axis)[0][axis] == inset
            assert studio.size[i] <= limit - inset


@pytest.mark.parametrize('change', ['workarea', 'native_move'])
def test_confirmed_compositor_wall_expires_when_its_boundary_changes(studio, hand, change):
    studio.pos[1] = 1.
    studio.size[1] = studio.feed_size[1] = 2159.
    studio.frame()
    os_frame._STATE['learned']['y'][0] = 1.
    if change == 'workarea':
        studio.area = (0., -100., 3840., 2260.)
    else:
        studio.pos[1] = 0.  # An actual native move proves zero is now allowed.
    studio.frame()
    assert os_frame._STATE['learned']['y'][0] is None


@pytest.mark.parametrize('axis', ['x', 'y'])
@pytest.mark.parametrize('side', [0, 1])
def test_partial_compositor_move_does_not_expand_the_opposite_screen_wall(studio, hand, monkeypatch, axis, side):
    """Size lands, but a compositor inset allows only part of the flip's move.
    The old exact-refusal check missed this and promoted the overhang to a wall.
    """
    i = 0 if axis == 'x' else 1
    limit = studio.area[i + 2]
    studio.pos[i] = 100. if side == 0 else 0.
    studio.size[i] = limit - 100.
    land = studio.land
    def clamped_land():
        land()
        studio.pos[i] = (max(32., studio.pos[i]) if side == 0 else
                         min(limit - 32. - studio.feed_size[i], studio.pos[i]))
    monkeypatch.setattr(studio, 'land', clamped_land)
    studio.frame()
    os_frame.queue_drag(axis, 1 - side, 200. if side == 0 else -200.)
    studio.frame()
    for _ in range(3):
        studio.frame()
        near, far = os_frame.edges(axis)
        assert near[axis] >= 0.
        assert far[axis] <= limit
    assert os_frame._STATE['learned'][axis][side] == (32. if side == 0 else limit - 32.)


def test_size_only_followup_preserves_unacknowledged_move(studio, hand):
    studio.pos[1], studio.size[1] = 100., 2060.
    studio.frame()
    os_frame.queue_drag('y', 1, 50.)
    studio.frame()
    assert os_frame._STATE['last_offset'][1] == -50.
    # Before the compositor reports the move, another size is queued with no
    # new translation. Its zero offset must not hide a subsequent refusal.
    os_frame.edges('y')[1]['y'] -= 1.
    os_frame.flush()
    assert os_frame._STATE['last_offset'][1] == -50.


def test_the_os_windows_own_sticky_drag_flips_by_the_hand_not_the_residual(studio, hand):
    """The background right-drag pushed past the screen's right wall: the
    far edge stops, the FLIP moves the near edge out — by the hand's step
    each frame, never by the accumulated travel past the wall (the sticky
    replay restores BOTH OS edges before re-solving; restoring only the
    dragged one re-applied the whole residual to the other edge every
    frame: the app grew to the display in four frames, 09-13)."""
    studio.frame()
    last_near = os_x()[0]
    for k in range(10):
        os_frame.queue_drag("x", 1, 100)               # 440 of room: the wall from the 5th step
        studio.frame()
        near, far = os_x()
        assert far <= 3840.0
        assert last_near - near <= 100.0 + 1e-6, (k, near, last_near)
        last_near = near
    assert os_x() == (0.0, 3840.0)                      # 440 out, 400 flipped, 160 swallowed
    for _ in range(10):
        os_frame.queue_drag("x", 1, -100)
        studio.frame()
    assert os_x() == (400.0, 3400.0)                    # and all the way back


def test_an_older_request_landing_late_is_ours_not_the_compositors(studio, hand):
    """A request goes out every drag frame and the compositor answers two
    frames later: the OLDER request lands while the newer is in flight.
    It is ours: the model keeps the newest, the drag keeps growing, not
    a foreign resize snapping the model back (the app crawled 16 px per
    200 of hand with a popover open, 09-13)."""
    studio.size_lag = 2
    studio.frame()
    for k in range(1, 9):
        os_frame.queue_drag("x", 1, 50.0)
        studio.frame()
        assert os_x()[1] == 3400.0 + 50.0 * k, (k, os_x(), studio.size)
    for _ in range(4):
        studio.frame()
    assert studio.size[0] == 3400.0 and os_x() == (400.0, 3800.0)


def test_acknowledged_resize_does_not_mask_compositor_return_to_previous_size(studio):
    studio.frame()
    os_frame.queue_drag('x', 1, 100)
    studio.frame()
    studio.frame()
    assert studio.size[0] == 3100.0
    assert not os_frame._STATE['size_requests']['x']
    before = len(studio.requests)
    studio.size[0] = 3000.0
    studio.frame()
    assert os_x() == (400.0, 3400.0)
    assert studio.size[0] == 3000.0
    assert len(studio.requests) == before


def test_idle_flush_does_not_record_unsent_sizes(studio):
    for _ in range(4):
        studio.frame()
    assert not studio.requests
    assert os_frame._STATE['size_requests'] == {'x': [], 'y': []}


def test_unanswered_resize_eventually_accepts_compositor_size(studio):
    studio.size_lag = 1000
    studio.frame()
    os_frame.queue_drag('x', 1, 100)
    studio.frame()
    for _ in range(os_frame.INFLIGHT_FRAMES + 2):
        studio.frame()
    assert os_x() == (400.0, 3400.0)
    assert not os_frame._STATE['size_requests']['x']


def test_return_to_observed_size_cancels_pending_growth(studio, hand):
    studio.size_lag = 3
    studio.frame()
    os_frame.queue_drag('x', 1, 100)
    studio.frame()
    os_frame.queue_drag('x', 1, -100)
    studio.frame()
    assert studio.requests[-1][0] == 3000
    for _ in range(5):
        studio.frame()
    assert studio.size[0] == 3000.0
    assert os_x() == (400.0, 3400.0)


@pytest.mark.parametrize('axis', ['x', 'y'])
def test_idle_release_forgets_os_sticky_snapshot(studio, monkeypatch, axis):
    down = [True]
    monkeypatch.setattr(os_frame, '_any_button_down', lambda: down[0])
    studio.frame()
    os_frame.queue_drag(axis, 1, 100)
    studio.frame()
    studio.frame()  # request settled while the hand is still down
    down[0] = False
    studio.frame()  # release without any movement to solve
    assert axis not in os_frame._STATE['gestures']
    i = 0 if axis == 'x' else 1
    studio.pos[i] += 200  # user moves the GLFW window between drags
    studio.frame()
    before = tuple(edge[axis] for edge in os_frame.edges(axis))
    down[0] = True
    os_frame.queue_drag(axis, 1, 20)
    studio.frame()
    assert tuple(edge[axis] for edge in os_frame.edges(axis)) == (before[0], before[1] + 20)


def test_background_release_applies_only_its_remaining_motion(studio, monkeypatch):
    from types import SimpleNamespace
    studio.frame()
    handler = SimpleNamespace(is_down=lambda button: False, pointer_press_token=lambda: None)
    monkeypatch.setattr(Melty, 'event_handler', handler)
    monkeypatch.setattr(Melty, 'events', {tb._RESIZE_ID: {
        'non_blocking_right_mouse_dragged': SimpleNamespace(total_dx=100.0, total_dy=0.0)}})
    monkeypatch.setattr(tb, '_rdrag', {'index': (1, 1), 'x': 80.0, 'y': 0.0})
    tb.poll_os_window_drag()
    assert os_frame._STATE['pending']['x'] == [(1, 20.0)]
    assert tb._rdrag is None


@pytest.mark.parametrize('axis,edge', [('x', 0), ('x', 1), ('y', 0), ('y', 1)])
def test_edge_push_at_size_floor_accepts_delayed_move_replies(studio, hand, monkeypatch, axis, edge):
    """A window at the frame's floor (min(MIN_SIZE, its size at the press)): an edge drag moves it."""
    index = 0 if axis == 'x' else 1
    studio.size = list(os_frame.MIN_SIZE)
    studio.feed_size = list(os_frame.MIN_SIZE)
    studio.frame()
    initial = studio.pos[index]
    observations = [studio.observe()] * 2
    def delayed_observe():
        observations.append(studio.observe())
        return observations.pop(0)
    monkeypatch.setattr(os_frame, '_observe', delayed_observe)
    step = 20. if edge == 0 else -20.
    for number in range(10):
        os_frame.queue_drag(axis, edge, step)
        studio.frame()
        assert os_frame._STATE['expected'][index] == initial + step * (number + 1)
        assert os_frame._STATE['learned'][axis] == [None, None]
    for _ in range(4):
        studio.frame()
    assert studio.pos[index] == initial + step * 10
    assert studio.size[index] == os_frame.MIN_SIZE[index]
    assert not os_frame._STATE['move_requests'][axis]


@pytest.mark.parametrize('mode', ['feed', 'cocoa'])
def test_regrab_at_display_wall_starts_from_current_native_frame(studio, monkeypatch, mode):
    from meltygui.core.input.input_handler import InputHandler
    handler = InputHandler()
    monkeypatch.setattr(Melty, 'event_handler', handler)
    studio.mode = mode
    studio.frame()
    handler.feed_down('right_mouse', 500, 500, t=10.)
    os_frame.queue_drag('x', 1, 600.)
    studio.frame()
    near, far = os_x()
    assert far == 3840.
    handler.feed_up('right_mouse', 1100, 500, t=11.)
    handler.feed_down('right_mouse', 1100, 500, t=12.)
    os_frame.queue_drag('x', 1, -10.)
    studio.frame()
    assert os_x() == (near, far - 10.)


@pytest.mark.parametrize('press,corner', [((100, 100), (0, 0)), ((900, 100), (1, 0)), ((100, 700), (0, 1)), ((900, 700), (1, 1)),
                                          ((299, 239), (0, 0)), ((300, 240), (1, 1))])
def test_background_right_drag_takes_the_window_corner_nearest_the_press(studio, monkeypatch, press, corner):
    """The quadrant rule with the OS window as the cell: 30% of 1000 x 800 is 300 and 240 px."""
    from types import SimpleNamespace
    studio.frame()
    handler = SimpleNamespace(is_down=lambda button: True, pointer_press_token=lambda: 1, press_position=lambda button: press)
    monkeypatch.setattr(tb.imgui, 'get_io', lambda: SimpleNamespace(display_size=(1000, 800)))
    monkeypatch.setattr(Melty, 'event_handler', handler)
    monkeypatch.setattr(Melty, 'events', {tb._RESIZE_ID: {
        'non_blocking_right_mouse_dragged': SimpleNamespace(total_dx=20.0, total_dy=10.0)}})
    monkeypatch.setattr(tb, '_rdrag', None)
    os_frame._STATE['pending'] = {'x': [], 'y': []}
    tb.poll_os_window_drag()
    assert os_frame._STATE['pending'] == {'x': [(corner[0], 20.0)], 'y': [(corner[1], 10.0)]}
    assert tb._EDGE_CURSOR[tb._CORNER[tb._rdrag['index']]]


def test_background_right_drag_band_is_at_most_400_px(monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(tb.imgui, 'get_io', lambda: SimpleNamespace(display_size=(3000, 2000)))
    corner = lambda at: tb._corner(SimpleNamespace(press_position=lambda button: at))
    assert corner((399, 399)) == (0, 0) and corner((400, 400)) == (1, 1)


def test_background_double_right_drag_takes_the_top_left_from_anywhere(studio, monkeypatch):
    from types import SimpleNamespace
    studio.frame()
    handler = SimpleNamespace(is_down=lambda button: True, pointer_press_token=lambda: 1, press_position=lambda button: (900, 700))
    monkeypatch.setattr(Melty, 'event_handler', handler)
    monkeypatch.setattr(Melty, 'events', {tb._RESIZE_ID: {
        'non_blocking_right_mouse_double_dragged': SimpleNamespace(total_dx=20.0, total_dy=10.0)}})
    monkeypatch.setattr(tb, '_rdrag', None)
    os_frame._STATE['pending'] = {'x': [], 'y': []}
    tb.poll_os_window_drag()
    assert os_frame._STATE['pending'] == {'x': [(0, 20.0)], 'y': [(0, 10.0)]}
