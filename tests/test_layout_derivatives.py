"""Entry Points style geometry, compared with ordinary untraced ImGui calls."""
from pathlib import Path
from runpy import run_path

import pytest
from conftest import begin_frame, end_frame

from meltygui import imgui

pytestmark = pytest.mark.style_internal  # Recorder tapes are this engine's differentiation

example = run_path(str(Path(__file__).parents[1] / "tools/layout/layout_derivatives.py"))


@pytest.mark.parametrize("part", [0.0, 0.5, 1.0])
def test_what_pushes_the_panel_card_and_next_cursor(part):
    begin_frame()
    imgui.begin("layout test")
    capture = imgui.DrawCapture("chat")
    try:
        def draw(call):
            capture.begin_view(280, 240, 0, 0, b"panel")
            imgui.core._show_hierarchy(capture, True)
            result = call()
            capture.end_view(True)
            return result

        tape = draw(lambda: example["record"](part))
        assert not tape.losses
        leaves = [r.leaf for r in tape.records if r.kind == "fill"]
        assert len(set(leaves)) == 2 and None not in leaves
        row = example["row"]
        base = draw(lambda: row(part, 80))
        assert [r.values[3] for r in tape.records if r.kind == "fill"] == list(base[:2])
        assert tape.records[-1].values[1] == base[2]
        for name, args, expected in [
            ("shared", (88, 0, 0), (part, 1, part)),
            ("reserve", (80, 8, 0), (0, 0, 1)),
            ("paint", (80, 0, 8), (0, 1, 0)),
        ]:
            if part == 0 and name == "reserve":
                # Stay on the clamped branch of max(1, shown).
                args, expected = (80, -8, 0), (0, 0, 0)
            measured = draw(lambda args=args: row(part, *args))
            actual = tuple((b - a) / 8 for a, b in zip(base, measured, strict=True))
            assert example["response"](tape, **{name: 1}) == actual == expected
    finally:
        capture.close()
        imgui.end()
        end_frame()


def test_one_recording_predicts_the_panel_through_collapse_and_reopening():
    begin_frame()
    imgui.begin("replay")
    capture = imgui.DrawCapture("chat")
    try:
        def draw(call):
            capture.begin_view(280, 240, 0, 0, b"panel")
            imgui.core._show_hierarchy(capture, True)
            try:
                return call()
            finally:
                capture.end_view(True)

        tape = draw(lambda: example["record"](0.5))
        ids = [r.leaf for r in tape.records]
        points = [1, .75, .5, .125, .01, 0, .25, 1]
        for height in (24, 80, 120):
            for part in points:
                point = tape.at(shared=height, part=part)
                actual = draw(lambda p=part, h=height: example["row"](p, h))
                records = point.records
                assert [r.leaf for r in records] == ids
                assert (records[1].values[3], records[3].values[3], records[4].values[1]) == pytest.approx(actual)
                d = point.forward(shared=1)
                assert d[1].values[3] == pytest.approx(part)
                assert d[3].values[3] == 1
                assert d[4].values[1] == pytest.approx(part if (height + 8) * part >= 1 else 0)
        measures = {"panel": ((1, 1), (1, 3)), "gap": ((2, 3), (4, 1))}
        assert tape.sweep([{"part": p} for p in points], measures, {"grow": {"shared": 1}}) == {
            ("panel", "grow"): pytest.approx(points)}
    finally:
        capture.close()
        imgui.end()
        end_frame()


def test_nested_gui_records_once_and_queries_leave_the_view_cached():
    from editor_host import Host

    from meltygui import gui
    from meltygui.core.styling.relative_style import style

    runs = []

    @gui(height=None)
    def panel(input_value: float):
        runs.append(example["record"](input_value))
        return False, input_value

    @gui()
    def parent(input_value: float):
        with style(hierarchy=True):
            panel(input_value, name="chat", width=280)
        return False, input_value

    host = Host(lambda part: parent(part, name="parent", width=320, height=180), part=0.5)
    try:
        first, = runs
        host.frame()  # Resolve the wrapped height and retained style.
        count = len(runs)
        assert all(r.leaf is not None for r in first.records if r.kind == "fill")
        for part in (1, .25, 0, .5):
            point = first.at(part=part)
            assert point.forward(shared=1)[1].values[-1] == part
        assert len(runs) == count
        assert example["response"](first, shared=1) == (0.5, 1, 0.5)
        host.frame()
        assert len(runs) == count
        host.frame(part=1.0)
        assert len(runs) == count + 1
        assert example["response"](runs[-1], shared=1) == (1, 1, 1)
        assert example["response"](first, shared=1) == (0.5, 1, 0.5)
    finally:
        host.close()
