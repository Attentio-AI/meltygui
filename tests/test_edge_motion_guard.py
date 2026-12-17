"""The edge motion guard: while a button is held, no edge outruns or lags the pointer.

Run: .venv/bin/pytest tests/test_edge_motion_guard.py -q
"""
import pytest

from meltygui.core.diagnostics import edge_motion_guard as guard
from meltygui.core.layout import edge_constraints
from meltygui.core.melty import Melty
from meltygui.core.windowing import os_frame




class Rig:
    """A window's native frame pair (the edges the guard samples), a pointer, and the guard's reports."""

    def __init__(self, monkeypatch):
        self.native = {"x": [{"x": 100.0}, {"x": 700.0}], "y": [{"y": 50.0}, {"y": 450.0}]}
        self.left, self.right = self.native["x"]
        self.pointer = [400.0, 200.0]
        self.down = True
        self.reports = []
        monkeypatch.setattr(os_frame, "_enabled", lambda: True)
        monkeypatch.setattr(os_frame, "edges", lambda axis: self.native[axis])
        monkeypatch.setattr(os_frame, "applied_origin", lambda axis: 0.0)
        monkeypatch.setattr(guard, "_enabled", lambda: True)
        monkeypatch.setattr(guard, "_button_down", lambda: self.down)
        self.native_resize = False
        monkeypatch.setattr(guard, "_native_resize_live", lambda: self.native_resize)
        monkeypatch.setattr(guard, "_pointer", lambda origin: tuple(self.pointer))
        monkeypatch.setattr(guard, "_emit", self.reports.append)
        guard._STATE.update(gestures={}, watch=set(), watch_until=-1, writes=[], watching=False)
        monkeypatch.setattr(guard, "_surface", lambda: None)
        monkeypatch.setitem(os_frame._STATE, "unapplied", [0.0, 0.0])
        self.clock = [1000.0]
        monkeypatch.setattr(guard, "_now", lambda: self.clock[0])
        Melty.frame_count = 100
        self.frame()                                    # the press frame: baselines

    def frame(self, dx=0.0, edge=None, move=0.0, dy=0.0, axis="x"):
        Melty.frame_count += 1
        self.pointer[0] += dx
        self.pointer[1] += dy
        if edge is not None:
            edge[axis] += move
        guard.check_frame()

    def kinds(self):
        return [v["kind"] for report in self.reports for v in report["violations"]]


@pytest.fixture
def rig(monkeypatch):
    return Rig(monkeypatch)


def test_edge_following_the_pointer_is_silent(rig):
    for _ in range(10):
        rig.frame(dx=30.0, edge=rig.right, move=30.0)
    assert rig.reports == []


def test_contact_stop_and_opposite_edge_flip_are_silent(rig):
    rig.frame(dx=30.0, edge=rig.right, move=12.0)         # contact frame: part of the way
    rig.frame(dx=30.0, edge=rig.right, move=0.0)          # blocked: standing still
    rig.frame(dx=30.0, edge=rig.left, move=-30.0)           # blocked far edge: the near edge gives instead
    assert rig.reports == []


def test_contact_start_then_full_speed_is_silent(rig):
    rig.frame(dx=30.0)                                      # a pushed edge not yet reached
    rig.frame(dx=30.0, edge=rig.right, move=18.0)           # contact: picks up part way
    for _ in range(4):
        rig.frame(dx=30.0, edge=rig.right, move=30.0)       # then at the pointer's speed
    assert rig.reports == []


def test_contact_end_then_still_is_silent(rig):
    for _ in range(4):
        rig.frame(dx=30.0, edge=rig.right, move=30.0)
    rig.frame(dx=30.0, edge=rig.right, move=9.0)          # meets a barrier part way
    for _ in range(4):
        rig.frame(dx=30.0)                                  # blocked: still
    assert rig.reports == []


def test_acknowledgement_lag_alternation_is_silent(rig):
    # A native move landing a frame before the pointer's local shift makes
    # the measured pointer alternate 2x / 0 while the edge moves x each frame.
    for k in range(12):
        rig.frame(dx=0.0 if k % 2 else 24.0, edge=rig.right, move=12.0)
    assert rig.reports == []


def test_edge_lagging_a_fast_hand_is_reported(rig):
    for _ in range(4):
        rig.frame(dx=30.0, edge=rig.right, move=22.0)     # 73% of the hand, chunk after chunk
    assert rig.kinds() == ["slower than the pointer"]
    violation = rig.reports[0]["violations"][0]
    assert [c["kind"] for c in violation["chunks"]] == ["partial", "partial", "partial"]


def test_edge_lagging_a_slow_hand_is_reported(rig):
    # Under the per-frame tolerance every frame looks still; the chunks add up.
    for _ in range(60):
        rig.frame(dx=1.5, edge=rig.right, move=1.1)
    assert "slower than the pointer" in rig.kinds()


def test_part_way_between_two_moving_chunks_is_reported(rig):
    for move in (30.0, 12.0, 30.0, 30.0):
        rig.frame(dx=30.0, edge=rig.right, move=move)
    assert rig.kinds() == ["slower than the pointer"]


def test_edge_trailing_the_hand_by_one_frame_is_silent(rig):
    steps = [26.0, 32.0, 26.0, 40.0, 30.0, 36.0, 28.0]
    previous = 26.0
    for dx in steps:
        rig.frame(dx=dx, edge=rig.right, move=previous)   # this frame moves by last frame's pointer step
        previous = dx
    assert rig.reports == []


def test_edge_faster_than_the_pointer_is_reported_with_state(rig):
    rig.frame(dx=30.0, edge=rig.right, move=30.0)
    rig.frame(dx=30.0, edge=rig.right, move=200.0)
    assert rig.kinds() == ["faster than the pointer"]
    report = rig.reports[0]
    violation = report["violations"][0]
    assert violation["edge"] == "native far" and violation["step"] == 200.0
    assert report["native"]["mode"] in ("walls", "feed", "x11")
    assert any("check_frame" in line for line in report["stack"])


def test_edge_creeping_farther_than_the_pointer_is_reported(rig):
    for _ in range(30):
        rig.frame(dx=10.0, edge=rig.right, move=13.0)     # each step within the 3-frame allowance
    assert "farther than the pointer" in rig.kinds()


def test_edge_jitter_under_a_still_pointer_is_reported(rig):
    rig.frame(dx=30.0, edge=rig.right, move=30.0)
    for _ in range(guard.RECENT_FRAMES):
        rig.frame(dx=0.0)
    rig.frame(dx=0.0, edge=rig.right, move=20.0)
    rig.frame(dx=0.0, edge=rig.right, move=-20.0)
    assert rig.kinds()[:1] == ["faster than the pointer"]


def test_new_edges_and_release_reset_baselines(rig):
    late = rig.native["x"][1] = {"x": 650.0}                # the frame pair now holds a new edge
    rig.frame(dx=5.0)                                        # first seen: no report
    rig.down = False
    rig.frame(dx=0.0, edge=late, move=250.0)                 # released: the gesture ends at once
    rig.down = True
    rig.frame(dx=0.0)                                        # new press: fresh baselines
    rig.frame(dx=5.0, edge=late, move=5.0)
    assert rig.reports == []


def test_reports_are_capped_per_gesture(rig):
    for _ in range(guard.MAX_REPORTS_PER_GESTURE + 5):
        rig.frame(dx=1.0, edge=rig.right, move=50.0)
    assert len(rig.reports) == guard.MAX_REPORTS_PER_GESTURE


def test_solver_stack_is_captured_for_watched_edges(rig):
    rig.frame(dx=30.0, edge=rig.right, move=200.0)        # first report arms the watch
    assert guard.watching()
    graph = edge_constraints.EdgeGraph([(rig.left, rig.right, 60.0, None)])
    Melty.frame_count += 1
    rig.pointer[0] += 30.0
    assert edge_constraints.solve_edge(graph, rig.right, rig.right["x"] + 150.0)
    guard.check_frame()
    writes = rig.reports[-1]["solver_writes"]
    assert writes and any("solve_edge" in line for line in writes[0]["stack"])
    Melty.frame_count += guard.WATCH_FRAMES + 1
    rig.down = False
    guard.check_frame()
    assert not guard.watching()


def test_row_edges_are_checked_on_their_axis(rig):
    bottom = rig.native["y"][1]
    rig.frame(dy=20.0)
    rig.frame(dy=20.0, edge=bottom, move=20.0, axis="y")
    rig.frame(dy=20.0, edge=bottom, move=90.0, axis="y")
    assert [(v["axis"], v["kind"]) for v in rig.reports[0]["violations"]] == [("y", "faster than the pointer")]
    assert rig.reports[0]["violations"][0]["edge"] == "native far"


def test_each_surface_keeps_its_own_gesture(rig, monkeypatch):
    class Child:
        title = "picker"
    child = Child()
    picker_native = {"x": [{"x": 0.0}, {"x": 400.0}], "y": [{"y": 0.0}, {"y": 300.0}]}
    far = picker_native["x"][1]
    active = [None]
    monkeypatch.setattr(guard, "_surface", lambda: active[0])
    monkeypatch.setattr(os_frame, "edges", lambda axis: (picker_native if active[0] is child else rig.native)[axis])
    rig.frame(dx=30.0, edge=rig.right, move=30.0)             # root surface gesture under way
    active[0] = child
    rig.frame(dx=30.0)                                           # child's first frame: baselines only
    assert rig.reports == [] and len(guard._STATE["gestures"]) == 2
    rig.frame(dx=30.0, edge=far, move=200.0)
    assert [r["surface"] for r in rig.reports] == ["picker"]
    active[0] = None
    rig.frame(dx=30.0, edge=rig.right, move=90.0)              # root: 90 within its 3-frame allowance
    rig.frame(dx=30.0, edge=rig.right, move=30.0)
    assert len(rig.reports) == 1


def test_lag_under_our_own_request_in_flight_is_reported(rig, monkeypatch):
    # Until 09-18 this asserted NO report: a pending native request switched
    # judgement off, and a push into the display wall files one every frame -
    # the guard was blind to the very gestures it exists for.
    monkeypatch.setitem(os_frame._STATE, "unapplied", [-30.0, 0.0])    # a near-edge push in flight
    rig.frame(dx=-30.0)
    for _ in range(30):
        rig.frame(dx=-30.0, edge=rig.left, move=-15.0)
    assert "slower than the pointer" in rig.kinds()
    assert all(v["edge"] == "native near" for report in rig.reports for v in report["violations"])


def test_compositor_resize_with_the_hand_on_a_button_is_still_judged(rig):
    rig.frame(dx=-30.0)
    for _ in range(30):
        rig.left["x"] -= 30.0                                            # no request of ours: the compositor moves it
        rig.frame(dx=-30.0, edge=rig.right, move=-15.0)                  # judged against the hand
    assert "slower than the pointer" in rig.kinds()
    assert all(v["edge"] != "native near" for r in rig.reports for v in r["violations"])


def test_trailing_by_one_chunk_under_acceleration_is_silent(rig):
    speeds = [30.0, 36.0, 42.0, 48.0, 54.0, 60.0, 66.0]
    previous = 30.0
    for dx in speeds:
        rig.frame(dx=dx, edge=rig.right, move=previous)
        previous = dx
    assert rig.reports == []


def test_lagging_edge_is_reported_while_a_native_move_is_pending(rig, monkeypatch):
    monkeypatch.setitem(os_frame._STATE, "unapplied", [-12.0, 0.0])
    for _ in range(12):
        rig.frame(dx=30.0, edge=rig.right, move=22.0)
    assert set(rig.kinds()) == {"slower than the pointer"}


def test_native_edge_outrunning_the_held_pointer_is_reported(rig):
    """The OS right edge flying out under a right-drag (Lukas 09-18): with a
    button held the hand is the reference, not the native edge that moved."""
    rig.frame(dx=-4.0)
    for _ in range(6):
        rig.right["x"] += 40.0
        rig.frame(dx=-4.0)
    flagged = {(v["edge"], v["kind"]) for report in rig.reports for v in report["violations"]}
    assert ("native far", "faster than the pointer") in flagged


class NativeRig(Rig):
    """A compositor-driven resize: no button, the native far edge moves."""

    def __init__(self, monkeypatch):
        super().__init__(monkeypatch)
        self.down = False
        self.native_resize = True
        self.frame()                                            # arms the native-driven gesture

    def native_frame(self, far=0.0, edge=None, move=0.0, axis="x", dx=0.0):
        self.native["x"][1]["x"] += far
        self.frame(dx=dx, edge=edge, move=move, axis=axis)


@pytest.fixture
def native(monkeypatch):
    return NativeRig(monkeypatch)


def test_native_resize_arms_a_native_driven_gesture(native):
    assert guard._STATE["gestures"] and next(iter(guard._STATE["gestures"].values()))["driver"] == "native"


def test_native_edges_themselves_are_never_judged(native):
    for _ in range(4):
        native.native_frame(far=-40.0)
    assert native.reports == []


def test_native_gesture_survives_a_pause_between_configure_bursts(native):
    native.native_frame(far=-30.0)
    native.native_resize = False                                 # the settle window closed
    native.clock[0] += 0.3
    native.native_frame(far=-30.0)                               # the next burst
    native.native_resize = True
    for _ in range(3):
        native.native_frame(far=-30.0)
    assert len(guard._STATE["gestures"]) == 1


def test_native_gesture_ends_after_the_idle_time(native):
    native.native_resize = False
    native.clock[0] += guard.IDLE_S + 0.1
    native.frame(edge=native.right, move=200.0)
    assert native.reports == [] and not guard._STATE["gestures"]


def test_button_flicker_during_a_native_resize_keeps_one_gesture(native):
    # An edge drag crossing the window edge drops and re-takes the press;
    # the native resize keeps landing throughout. Baselines must survive.
    for k in range(9):
        native.down = bool(k % 2)
        # The hand on the button travels with the edge the compositor moves.
        native.native_frame(far=-30.0, dx=-30.0 if native.down else 0.0)
    assert len(guard._STATE["gestures"]) == 1


def test_pointer_gesture_ends_at_release_before_the_idle_time(rig):
    rig.frame(dx=30.0, edge=rig.right, move=30.0)
    rig.down = False
    rig.clock[0] += 0.2                                        # under IDLE_S: still ends at once
    rig.frame()
    assert not guard._STATE["gestures"]


def test_between_frame_regrab_restarts_guard_without_disabling_reports(rig, monkeypatch):
    from meltygui.core.input.input_handler import InputHandler
    handler = InputHandler()
    monkeypatch.setattr(Melty, 'event_handler', handler)
    handler.feed_down('right_mouse', 100, 100, t=10.)
    rig.frame()
    start = guard._STATE['gestures'][id(None)]['start_frame']
    handler.feed_up('right_mouse', 100, 100, t=11.)
    handler.feed_down('right_mouse', 100, 100, t=12.)
    rig.frame()
    assert guard._STATE['gestures'][id(None)]['start_frame'] > start
    rig.frame(edge=rig.right, move=30.)
    assert rig.reports
