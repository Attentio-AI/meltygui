"""Independent layout measurements from a single source-backed submission."""
from pathlib import Path
from runpy import run_path

import numpy as np
import pytest
from conftest import begin_frame, end_frame

from meltygui import imgui
from meltygui.core.styling.layout_basis import trace

pytestmark = pytest.mark.style_internal  # trace() and its records are this engine's source discovery

WRAP = {"height": ((2, 1), (2, 3))}


@pytest.fixture(autouse=True)
def frame():
    begin_frame()
    imgui.begin("basis")
    capture = imgui.DrawCapture("basis")
    try:
        capture.begin_view(400, 320, 0, 0, b"basis")
        imgui.core._show_hierarchy(capture, True)
        yield
    finally:
        capture.end_view(True)
        capture.close()
        imgui.end()
        end_frame()


def assert_no_motion(probe, name):
    if name in probe.inputs:
        for change in probe.tape.forward(**{name: 1}):
            assert not any(change.values[:4])


def test_native_handoff_increases_geometry_rank_and_keeps_original_view_untouched():
    calls = []

    def pair(a, b, ink):
        calls.append(1)
        with imgui.begin_group():
            imgui.dummy(40, a)
            imgui.same_line()
            imgui.dummy(40, b)
        imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, ink)

    probe = trace(pair, 72, 37, 0xffffffff)
    assert (probe.inputs["a"], probe.inputs["b"]) == (72, 37)
    assert_no_motion(probe, "ink")
    result = probe.explore({"a": (0, 100)}, WRAP)
    assert result.steps[0].geometry == ("a",)
    assert set(result.steps[0].basis) == {"a", "b"}
    assert set(result.steps[-1].geometry) == {"a", "b"}
    assert any(0 < s.values["a"] < 37 for s in result.steps)
    assert all(0 <= s.values["a"] <= 100 for s in result.steps)
    assert calls == [1]
    assert not result.recapture
    pair(20, 80, 0xffffffff)
    assert calls == [1, 1]


def test_guard_controls_invisible_output_and_never_speculatively_executes():
    calls = []

    def maybe(width, icon, label, log):
        available = width - icon
        if log:
            calls.append("debug")
        if available > label:
            calls.append("visible")
            imgui.dummy(50, 18)

    probe = trace(maybe, 80, 12, 100, 1)
    assert {"width": 80, "icon": 12, "label": 100}.items() <= probe.inputs.items()
    assert_no_motion(probe, "log")
    report = probe.explore({"width": (60, 160)})
    assert len(report.steps[0].basis) == 1
    assert not report.steps[0].geometry
    assert any(112 < p["width"] < 160 for p in report.recapture)
    assert calls == ["debug"]


def test_static_slice_named_constants_fields_and_aliases():
    class Look:
        pad = 4

    def tile(margin, look, unused):
        height = 24
        gap = margin + look.pad
        total = height + gap
        imgui.dummy(100, total)
        return unused

    probe = trace(tile, 5, Look, 40)
    assert {"height": 24, "margin": 5, "look.pad": 4}.items() <= probe.inputs.items()
    assert_no_motion(probe, "unused")
    step = probe.explore({}).steps[0]
    assert len(step.geometry) == len(step.basis) == 1
    assert np.count_nonzero(np.array(step.singular_values) > 1e-8) == 1


def test_early_return_is_a_decision_even_without_a_draw():
    def panel(width, inset):
        if width <= 2 * inset:
            return
        imgui.dummy(100, 30)

    probe = trace(panel, 10, 8)
    assert (probe.inputs["width"], probe.inputs["inset"]) == (10, 8)
    result = probe.explore({"width": (4, 100)})
    assert len(result.steps[0].basis) == 1
    assert any(16 < p["width"] < 17 for p in result.recapture)


def test_follow_reaching_definitions_and_updates():
    def tile(stale, width, gap):
        size = stale
        size = width
        size += gap
        imgui.dummy(size, 20)

    probe = trace(tile, 20, 30, 4)
    assert (probe.inputs["width"], probe.inputs["gap"]) == (30, 4)
    assert_no_motion(probe, "stale")
    assert probe.tape.forward(gap=1)[0].values[2] == 1

    def adjust(height, offset):
        height += offset
        imgui.dummy(80, height)

    probe = trace(adjust, 80, -8)
    assert (probe.inputs["height"], probe.inputs["offset"]) == (80, -8)


def test_in_place_literal_increment_and_bound_method():
    class Panel:
        height = 16

        def draw(self, width):
            width += 8
            imgui.dummy(width, self.height)

    probe = trace(Panel().draw, 36)
    assert (probe.inputs["width"], probe.inputs["self.height"]) == (36, 16)
    assert probe.tape.forward(width=1)[0].values[2] == 1


def test_increment_preserves_the_incoming_width():
    def tile(width):
        width += 8
        imgui.dummy(width, 20)

    probe = trace(tile, 36)
    assert probe.inputs["width"] == 36
    box = probe.tape.at(width=42).records[0].values
    assert box[2] - box[0] == 50


def test_probe_between_adjacent_decisions():
    def thresholds(width):
        if width > 112:
            imgui.dummy(40, 20)
        if width > 152:
            imgui.dummy(40, 20)

    report = trace(thresholds, 80).explore({"width": (60, 200)})
    assert any(112 < p["width"] < 152 for p in report.recapture)
    assert any(p["width"] > 152 for p in report.recapture)

    def narrow(h):
        imgui.dummy(40, min(30.01, max(30, h)))

    report = trace(narrow, 10).explore({"h": (1, 160)})
    assert any(30 < s.values["h"] < 30.01 for s in report.steps)
    assert report.steps[-1].geometry == ("h",)


def test_local_effect_wins_a_qr_tie_for_selected_edge():
    def pair(shared, local):
        draw = imgui.get_window_draw_list()
        draw.add_rect_filled(0, 0, shared + local, 20, 0xffffffff)
        draw.add_rect_filled(0, 50, shared, 70, 0xffffffff)

    probe = trace(pair, 50, 10)
    assert all(r.leaf is not None for r in probe.tape.records)
    assert probe.explore({}, {"top": ((0, 0), (0, 2))}).steps[0].basis == ("local",)
    assert set(probe.explore({}).steps[0].basis) == {"shared", "local"}


def test_joint_handoff_when_neither_input_can_cross_alone():
    def pair(a, b):
        imgui.dummy(20, max(a, b))

    result = trace(pair, 160, 0).explore({"a": (0, 160), "b": (0, 160)})
    assert set(result.steps[-1].geometry) == {"a", "b"}
    assert any(step.values["a"] < step.values["b"] for step in result.steps)


def test_a_tie_needs_one_sided_probes_and_both_sides_are_reachable():
    def tile(a, b):
        imgui.dummy(50, max(a, b))

    report = trace(tile, 24, 24).explore({"a": (12, 48)})
    assert report.steps[0].nonsmooth and not report.steps[0].geometry
    assert set(report.steps[-1].geometry) == {"a", "b"}
    assert not report.recapture


def test_different_units_and_incremental_rank_agree_with_stacked_jacobian():
    def scaled(height, scale, margin):
        imgui.dummy(scale * 1e6, height + margin)
        imgui.dummy(90, min(height, 30))

    probe = trace(scaled, 40, .001, 8)
    report = probe.explore({"height": (12, 64)})
    assert len(report.steps[0].geometry) == 2
    assert set(report.steps[-1].geometry) == set(probe.inputs)
    assert any(12 < s.values["height"] < 30 for s in report.steps)
    assert len(report.steps) <= 12


def test_partial_coverage_does_not_manufacture_independence():
    def panel(a, b):
        imgui.dummy(20, a)
        imgui.dummy(20, int(b))

    step = trace(panel, 24, 37).explore({}).steps[0]
    assert step.unknown and step.geometry == ("a",)


def test_empty_and_budget():
    def empty(only_a_colour):
        return only_a_colour

    probe = trace(empty, 0xff445566)
    assert not probe.tape.records
    assert not probe.explore({}).steps[0].basis
    with pytest.raises(ValueError):
        probe.explore({}, limit=0)
    with pytest.raises(KeyError):
        probe.explore({"missing": (1, 5)})


def test_draw_helpers_propagate_only_geometry_and_execute_once():
    calls = []

    def size(value):
        calls.append("measure")
        return max(value + 4, 30)

    def paint(h, colour):
        calls.append("paint")
        imgui.get_window_draw_list().add_rect_filled(0, 0, 80, h, colour)

    def draw(height, ink):
        paint(colour=ink, h=size(height))

    probe = trace(draw, 32, 0xffffffff)
    assert probe.inputs["height"] == 32
    assert_no_motion(probe, "ink")
    assert probe.tape.at(height=20).records[0].values[3] == 30
    assert probe.tape.at(height=39).forward(height=1)[0].values[3] == 1
    assert set(probe.explore({"height": (10, 90)}).steps[-1].basis) == {"height"}
    assert calls == ["measure", "paint"]


_SPACE = 18


def _unlinked():
    imgui.dummy(64, _SPACE)


def test_opaque_reader_marks_only_the_affected_direction():
    class Labels:
        @staticmethod
        def draw(space):
            assert type(space) is int
            imgui.dummy(80, space)

    def draw(width, show):
        imgui.dummy(width, _SPACE)
        if show:
            Labels.draw(_SPACE)

    from meltygui.core.styling.layout_basis import prepare

    plan = prepare(draw, helpers=())
    probe = plan(40, True)
    assert probe.tape.forward(_SPACE=1)[0].values[-1] == 1
    assert probe.tape.forward(_SPACE=1)[1].values[-1] is None
    assert probe.tape.at(_SPACE=24).records[1].values[-1] is None
    assert probe.tape.forward(width=1)[1].values[-1] == 0
    assert not plan(40, False).tape.losses


def test_callback_uses_the_same_global_before_a_direct_read():
    def invoke(paint):
        paint()

    def draw():
        invoke(_unlinked)
        imgui.dummy(70, _SPACE)

    probe = trace(draw)
    assert probe.tape.forward(_SPACE=1)[0].values[-1] is None
    assert probe.tape.at(_SPACE=21).records[0].values[-1] is None


def test_draw_returning_a_measurement_to_application_state_keeps_an_int():
    def choose(picked):
        imgui.dummy(64, 24)
        return picked

    def draw(state):
        state["selected"] = choose(state["selected"])

    state = {"selected": -1}
    probe = trace(draw, state)
    assert type(state["selected"]) is int and state["selected"] == -1
    assert probe.tape.records[0].kind == "dummy"


def test_integer_source_round_trips():
    def draw():
        imgui.dummy(40, _SPACE)

    probe = trace(draw)
    assert type(probe.inputs["_SPACE"]) is int
    assert probe.tape.at(_SPACE=22).records[0].values[-1] == 22


def test_ordinary_max_with_default_keeps_its_call_signature():
    def draw(width):
        available = max((v for v in (width,)), default=0)
        imgui.dummy(available, 20)

    probe = trace(draw, 35)
    assert probe.tape.records[0].values[2] == 35


def test_shared_fields_are_joined_by_owner_not_by_spelling_or_value():
    class Look:
        def __init__(self):
            self.pad = 5

    def measure(settings):
        return settings.pad * 2

    def draw(theme, other):
        imgui.dummy(100, measure(theme))
        imgui.dummy(100, theme.pad)
        imgui.dummy(100, measure(other))

    probe = trace(draw, Look(), Look())
    sizes = []
    for name in probe.inputs:
        changes = probe.tape.forward(**{name: 1})
        sizes.append([r.values[3] - r.values[1] for r in changes])
    assert sizes.count([0, 0, 2]) == sizes.count([2, 1, 0]) == 1


def test_class_default_is_shared_until_an_instance_overrides_it():
    class Base:
        height = 36

    class Look(Base):
        pass

    def draw(look):
        imgui.dummy(10, Base.height)
        imgui.dummy(20, look.height)

    look = Look()
    probe = trace(draw, look)
    assert probe.inputs["Base.height"] == 36
    if "look.height" in probe.inputs:
        assert probe.tape.forward(**{"look.height": 1})[-1].values[3] == 2
    assert probe.tape.forward(**{"Base.height": 1})[-1].values[3] == 2
    look.height = 36
    probe = trace(draw, look)
    assert probe.inputs["Base.height"] == probe.inputs["look.height"] == 36
    first, second = probe.tape.forward(**{"look.height": 1})
    assert (first.values[3], second.values[3]) == (0, 1)


def test_nested_receiver_and_local_lambda():
    class Sizer:
        def size(self, width):
            return min(30, width)

    class View:
        def __init__(self):
            self.sizer = Sizer()

        def draw(self, w):
            imgui.dummy(self.sizer.size(w), 20)

    probe = trace(View().draw, 28)
    assert probe.tape.at(w=34).forward(w=1)[0].values[2] == 0

    def drawing(w):
        imgui.dummy(add_gap(w), 10)

    add_gap = lambda h: h + 5
    assert trace(drawing, 16).tape.forward(w=1)[0].values[2] == 1


def test_method_calls_keyword_defaults_and_live_replacement():
    from meltygui.core.styling.layout_basis import prepare

    class View:
        def extent(self, h, *, gap=4):
            return h + gap

        def draw(self, height):
            imgui.dummy(100, self.extent(height))

    def twice(self, h, *, gap=6):
        return h * 2 + gap

    view = View()
    plan = prepare(view.draw)
    first = plan(24)
    assert first.tape.forward(height=1)[0].values[3] == 1
    View.extent = twice
    second = plan(20)
    assert second.tape.forward(height=1)[0].values[3] == 2
    assert second.tape.records[0].values[3] - second.tape.records[0].values[1] == 46
    assert first.tape.forward(height=1)[0].values[3] == 1


def test_keyed_measurements_drive_prepainted_panel_and_only_the_right_row():
    from meltygui.core.styling.layout_basis import prepare

    class Look:
        height = 48

    def tall():
        return Look.height

    def extent(task):
        return (tall() + 4) * task["open"]

    def paint(row):
        h = tall()
        x, y = imgui.get_cursor_screen_pos()
        imgui.dummy(100, max(1, (h + 4) * row["open"]))
        imgui.get_window_draw_list().add_rect_filled(x, y, x + 100, y + h, 0xffffffff)

    def panel(rows):
        total = 0
        for task in rows:
            total += extent(task)
        imgui.get_window_draw_list().add_rect_filled(0, 0, 120, total + 12, 0xffffffff)
        for row in rows:
            paint(row)
        imgui.get_cursor_screen_pos()

    def key(scope):
        return (scope["task"] if "task" in scope else scope["row"])["id"]

    plan = prepare(panel, per_item={tall: key})
    a, b = {"id": "a", "open": 1.0}, {"id": "b", "open": .5}
    assert not plan([]).tape.losses
    for rows in ([a, b], [b, a]):
        probe = plan(rows)
        assert not probe.tape.losses
        assert probe.inputs["tall['b']"] == 0
        assert probe.inputs["Look.height"] == 48
        point = probe.tape.at(**{"tall['b']": 8})
        for name, panel_change, heights in [
            ("Look.height", 1.5, [1, 1]),
            ("tall['b']", .5, [int(row is b) for row in rows]),
        ]:
            changes = point.forward(**{name: 1})
            panel_box, *cards = [r.values for r in changes if r.kind == "fill"]
            assert panel_box[3] == panel_change
            assert [v[3] - v[1] for v in cards] == heights
            assert cards[1][1] == heights[0] * rows[0]["open"]
            assert changes[-1].values[1] == panel_change
        assert point.records[0].values[3] == probe.tape.records[0].values[3] + 4
        assert point.records[-1].values[1] == probe.tape.records[-1].values[1] + 4


def test_live_placement_uses_one_native_draw_and_preserves_caller_inputs():
    from meltygui_imgui.layout import Recorder

    from meltygui.core.styling.layout_basis import prepare

    calls = []

    def gap():
        return 6

    def measure(row):
        return 30 + gap()

    def item(row):
        height = 30 + gap()
        imgui.invisible_button(row, 50, max(1, height))
        return imgui.get_item_rect_size().y

    def draw(rows):
        calls.append(1)
        total = 0
        for row in rows:
            total += measure(row)
        imgui.get_window_draw_list().add_rect_filled(0, 0, 80, total, 0xffffffff)
        result = []
        for name in rows:
            result.append(item(name))
        imgui.get_cursor_screen_pos()
        return result

    plan = prepare(draw, per_item={gap: lambda scope: scope["row"]})
    origin = imgui.get_cursor_screen_pos()
    probe = plan(("first", "second"))
    for delta in (18, -5, 0):
        imgui.set_cursor_screen_pos(origin)
        with Recorder() as oracle:
            result = plan.place({gap: {"first": delta}}, ("first", "second"))
        assert result == [36 + delta, 36]
        predicted = probe.tape.at(**{"gap['first']": delta}).records
        for live, replay in zip(oracle.records, predicted, strict=True):
            assert live.kind == replay.kind
            assert live.values == replay.values
            if live.kind == "invisible":
                assert live.scope == replay.scope
    assert plan.place({}, ("second",)) == [36]
    assert len(calls) == 5
    assert gap() == 6


def test_generator_sum_matches_the_drawing_loop_across_row_orders():
    from meltygui.core.styling.layout_basis import prepare

    def height():
        return 16

    def draw(rows):
        total = sum(height() * row["part"] for row in rows)
        imgui.dummy(120, total)
        for row in rows:
            imgui.dummy(80, height() * row["part"])
        return total

    plan = prepare(draw, per_item={height: lambda scope: scope["row"]["id"]})
    rows = [{"id": "a", "part": 1}, {"id": "b", "part": .5}]
    for data in (rows, rows[::-1]):
        probe = plan(data)
        assert probe.tape.forward(**{"height['b']": 1})[0].values[3] == .5
        assert plan.place({height: {"b": 8}}, data) == 28


def test_placement_skips_selectors_for_helpers_without_changes():
    from meltygui.core.styling.layout_basis import prepare

    def first():
        return 24

    def second():
        return 48

    def draw():
        imgui.dummy(first(), second())

    def unused(scope):
        raise AssertionError("unrelated selector ran")

    plan = prepare(draw, per_item={first: lambda scope: 0, second: unused})
    plan.place({first: {0: 8}})
    assert imgui.get_item_rect_size() == (32, 48)


def test_live_placement_rejects_an_unlinked_measurement():
    from meltygui.core.styling.layout_basis import prepare

    def unrelated():
        return 8

    def draw():
        imgui.dummy(10, 10)

    with pytest.raises(ValueError, match="unrelated"):
        prepare(draw, per_item={unrelated: lambda scope: 0})
    with pytest.raises(KeyError):
        prepare(draw).place({unrelated: {0: 1}})


def test_failure_does_not_leak_seeds_or_leave_the_recorder_entered():
    from meltygui.core.styling.layout_basis import prepare

    def draw(w):
        imgui.dummy(w, 8)
        if w < 0:
            raise ValueError("negative")

    plan = prepare(draw)
    with pytest.raises(ValueError, match="negative"):
        plan(-3)
    assert plan(17).inputs["w"] == 17


def test_entry_points_from_unmodified_draw_body():
    row = run_path(str(Path(__file__).parents[1] / "tools/layout/layout_derivatives.py"))["row"]
    probe = trace(row, .5, 80)
    assert {"height": 80, "part": .5, "reserve": 0, "paint": 0}.items() <= probe.inputs.items()
    report = probe.explore({"part": (0, 1)})
    assert any(0 < s.values["part"] < 1 / 88 for s in report.steps)
    assert not report.recapture
    assert len(report.steps[-1].geometry) == 4
    assert all(s.unknown == 0 for s in report.steps)
    assert len({r.leaf for r in probe.tape.records if r.kind == "fill"}) == 2
