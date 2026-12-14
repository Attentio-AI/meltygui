"""Independent layout measurements from a single source-backed submission."""
from pathlib import Path
from runpy import run_path

import numpy as np
import pytest
from conftest import begin_frame, end_frame

from meltygui import imgui
from meltygui.core.styling.layout_basis import trace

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
    assert probe.inputs == {"a": 72, "b": 37}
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
    assert probe.inputs == {"width": 80, "icon": 12, "label": 100}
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
    assert probe.inputs == {"height": 24, "margin": 5, "look.pad": 4}
    step = probe.explore({}).steps[0]
    assert len(step.geometry) == len(step.basis) == 1
    assert len(probe.inputs) == 3
    assert np.count_nonzero(np.array(step.singular_values) > 1e-8) == 1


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
    assert not probe.inputs
    assert not probe.explore({}).steps[0].basis
    with pytest.raises(ValueError):
        probe.explore({}, limit=0)
    with pytest.raises(KeyError):
        probe.explore({"missing": (1, 5)})


def test_entry_points_from_unmodified_draw_body():
    row = run_path(str(Path(__file__).parents[1] / "examples/layout_derivatives.py"))["row"]
    probe = trace(row, .5, 80)
    assert probe.inputs == {"height": 80, "part": .5, "reserve": 0, "paint": 0}
    report = probe.explore({"part": (0, 1)})
    assert any(0 < s.values["part"] < 1 / 88 for s in report.steps)
    assert not report.recapture
    assert len(report.steps[-1].geometry) == 4
    assert all(s.unknown == 0 for s in report.steps)
    assert len({r.leaf for r in probe.tape.records if r.kind == "fill"}) == 2
