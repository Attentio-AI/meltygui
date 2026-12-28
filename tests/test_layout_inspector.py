"""The inspector queries real tapes, including a retained drawing behind a floating readout."""
import pytest
from conftest import begin_frame, end_frame
from editor_host import Host
from meltygui_imgui.layout import Recorder

from meltygui import gui, imgui, inspect_layout, style
from meltygui.core.styling.layout_basis import prepare
from meltygui.core.styling.layout_inspector import (
    _choices,
    _controllers,
    _hit,
    _response,
    _segments,
    _status,
)
from meltygui.view.common.layout_inspector_view import _stroke

pytestmark = pytest.mark.style_internal  # inspect_layout reads this engine's prepare() probes and tapes


def _row(width, focus, gap):
    draw = imgui.get_window_draw_list()
    start = (width - focus) / 2
    draw.add_rect_filled(12, 20, start - gap, 70, 0xff227744)
    draw.add_rect_filled(start, 20, start + focus, 70, 0xff771133)
    draw.add_rect_filled(start + focus + gap, 20, width - 12, 70, 0xff888811)


def test_picking_one_edge_only_materializes_the_chosen_direction(monkeypatch):
    begin_frame()
    imgui.begin("many")
    inputs = {f"item {i}": 18 for i in range(32)}
    try:
        with Recorder() as tape:
            draw = imgui.get_window_draw_list()
            move = tape.seed("offset", 10)
            for i, (name, size) in enumerate(inputs.items()):
                y = move + i * 20
                draw.add_rect_filled(5, y, 80, y + tape.seed(name, size), 0xff886644)
    finally:
        imgui.end()
        end_frame()

    calls = []
    forward = tape.forward

    def count(**weights):
        calls.append(weights)
        return forward(**weights)

    monkeypatch.setattr(tape, "forward", count)
    edge = 29, 3, "fill"
    state, response = _response(tape, {"offset": 10, **inputs}, _segments(tape.records), (), edge)
    assert state[0] == "item 29" and state[3] == 2
    assert response[29].values == (0, 0, 0, 1)
    assert calls == [{"item 29": 1}]


def test_prepared_row_cycles_real_sources_and_keeps_their_sign():
    plan = prepare(_row, visual=True)
    begin_frame()
    imgui.begin("row")
    try:
        probe = plan(440, 120, 16)
    finally:
        imgui.end()
        end_frame()
    assert {"width": 440, "focus": 120, "gap": 16}.items() <= probe.inputs.items()
    tape = probe.tape
    edges = _segments(tape.records)
    assert len(edges) == 12
    edge = _hit(edges, 143, 45)
    assert edge == (0, 2, "fill")
    assert _hit(edges, 144, 78) is None
    assert _hit(edges, 28, 45) is None
    names, _ = _controllers(tape, probe.inputs, edge)
    assert {"width", "focus", "gap"} <= set(names)
    selection, responses = (), {}
    for rank in range(1, len(names) + 1):
        selection, response = _response(tape, probe.inputs, edges, selection, edge)
        assert f"{rank}/{len(names)}" in _status(selection, response, {})
        responses[selection[0]] = response
        saved, _ = _response(tape, probe.inputs, edges, selection)
        assert saved is selection
    assert len(responses) == len(names) and set(responses) == set(names)
    assert responses["width"][0].values[2] == .5
    assert responses["gap"][0].values[2] == -1
    focus = responses["focus"]
    assert focus[0].values == (0, 0, -0.5, 0)
    assert focus[1].values == (-0.5, 0, 0.5, 0)
    assert focus[2].values == (0.5, 0, 0, 0)
    assert _stroke(1)[0] != _stroke(-1)[0]
    assert _stroke(0)[1] < _stroke(0.5)[1] < _stroke(1)[1] < _stroke(2)[1]


def test_visual_panel_pairs_row_sources_across_reversed_sizing_and_paint(monkeypatch):
    from test_layout_inverse import panel

    plan = prepare(panel, visual=True)
    rows = [{"uid": key} for key in "abc"]
    passes = []
    forward = Recorder.forward

    def counted(tape, **weights):
        passes.append(weights)
        return forward(tape, **weights)

    monkeypatch.setattr(Recorder, "forward", counted)

    @gui
    def preview(selection=(), event=None, draw_state=None):
        probe = plan(rows)
        draw_state.selection = inspect_layout(probe, event, selection, primary=True, bar=(0, 300, 620))

    host = Host(lambda: preview(name="panel", left=0, top=0, width=620, height=520))

    def reading():
        return next(value for value, args in host.cache.invocations.values() if args.get("name") == "Derivatives")

    try:
        item = reading()
        expected = tuple(f"{name} [{row}]" for row in "abc" for name in ("one", "two"))
        assert tuple(name for name in item.choices if name in expected) == expected
        panel_box, first, second, last = (i for i, r in enumerate(item.tape.records) if r.kind == "fill")
        bottom = item.tape.records[second].values[3]
        passes.clear()
        host.frame((112, bottom))
        assert len(passes) == 1 and len(passes[0]) == 2
        host.frame()
        assert len(passes) == 1
        host.click(112, bottom)
        item = reading()
        assert item.selection[0] == "one [b]"
        assert item.response[panel_box].values[3] == 1.25
        assert item.response[first].values == (0, 0, 0, 0)
        assert item.response[second].values == (0, 0, 0, 1.25)
        assert item.response[last].values == (0, 1.25, 0, 1.25)
        item.choose("two [b]")
        assert item.response[panel_box].values[3] == 1.25
        assert item.response[second].values == (0, 0, 0, 0)
        assert item.response[last].values == (0, 1.25, 0, 1.25)
        assert item.response[-1].values == (0, 1.25)
    finally:
        host.close()


def test_visual_offsets_keep_primary_inputs_and_ignore_unpaired_paint():
    from test_layout_inverse import panel

    def wrapped(rows, width):
        imgui.dummy(width, 6)
        panel(rows)

    plan = prepare(wrapped, visual=True)

    @gui
    def preview(event=None):
        probe = plan([{"uid": "A"}], 280)
        inspect_layout(probe, event, bar=(0, 260, 620))

    host = Host(lambda: preview(name="mixed", left=0, top=0, width=620, height=500))
    try:
        item = next(value for value, args in host.cache.invocations.values() if args.get("name") == "Derivatives")
        assert item.choices == ("width", "one [A]", "two [A]")
        assert item.selection[0] == "width"
        assert item.response[0].values == (0, 0, 1, 0)
    finally:
        host.close()


def test_source_menu_prefers_the_sized_box_over_its_neighbours_and_wrap():
    begin_frame()
    imgui.begin("box")
    try:
        with Recorder() as tape:
            height = tape.seed("title", 32)
            focus = tape.seed("focus", 120)
            draw = imgui.get_window_draw_list()
            draw.add_rect_filled(12, 100, 400, 160 + height, 0xff000000)
            draw.add_rect_filled(24, 112, 388, 112 + height, 0xff333333)
            _row(440, focus, 16)
    finally:
        imgui.end()
        end_frame()
    edges = _segments(tape.records)
    inputs = {"title": 32, "focus": 120}
    title, _ = _response(tape, inputs, edges, ())
    assert title[1] == (1, 3, "fill")
    center, _ = _response(tape, inputs, edges, ("focus", None, 0, 0, False))
    assert center[1] == (3, 2, "fill")


def test_no_measurements_stale_pick_fixed_and_unknown_are_distinct():
    begin_frame()
    imgui.begin("fixed")
    try:
        with Recorder() as tape:
            imgui.dummy(tape.unknown(50), tape.seed("height", 12))
        with Recorder() as empty:
            imgui.get_cursor_screen_pos()
        with Recorder() as unseeded:
            imgui.dummy(unseeded.unknown(64), 32)
    finally:
        imgui.end()
        end_frame()
    edges = _segments(tape.records)
    inputs = {"height": 12}
    old = ("missing", (12, 3, "fill"), 0, 1, False)
    selection, response = _response(tape, inputs, edges, old)
    assert selection[:2] == ("height", (0, 3, "dummy"))
    assert _status(selection, response, {0: "Row"}) == "Row  bottom"
    for side, label in ((2, "Unknown"), (0, "Fixed")):
        edge = (0, side, "dummy")
        selection, response = _response(tape, inputs, edges, selection, edge)
        assert label in _status(selection, response, {})
        assert selection[3] == 0
    assert _stroke(None)[0] != _stroke(0)[0]
    assert not _segments(empty.records)
    selection, response = _response(empty, {}, {}, selection)
    assert _status(selection, response, {}) == "No measured inputs"
    _, response = _response(unseeded, {}, _segments(unseeded.records), ())
    assert response[0].values == (0, 0, None, 0)


def test_long_input_list_keeps_each_recorded_key():
    names = tuple(f"height#{i}" for i in range(33))
    choices = _choices(names)
    assert tuple(key for group in choices.values() for key in group) == names
    assert choices["25 - 33"][names[-1]] == names[-1]


def test_view_queries_only_on_input_and_keeps_the_original_layout():
    runs = []
    samples = []
    plan = prepare(_row, visual=True)

    @gui
    def body(input_value: bool, selection=(), draw_state=None, event=None):
        runs.append(input_value)
        if input_value:
            probe = plan(440, 120, 16)
            cursor = imgui.get_cursor_screen_pos()
            draw_state.selection = inspect_layout(probe, event, selection)
            assert imgui.get_cursor_screen_pos() == cursor
            samples.append((draw_state.selection, probe))
        else:
            _row(440, 120, 16)
        return False, input_value

    @gui
    def nested(input_value: bool):
        with style(hierarchy=True):
            return body(input_value, name="row", left=18, top=24, width=440, height=90)

    host = Host(lambda active: nested(active, name="preview", left=0, top=0, width=620, height=400), active=False)
    try:
        assert not samples
        host.frame(active=True)
        host.frame()
        assert samples[-1][1].tape.records[0].leaf is not None
        assert samples[-1][0][0] == "width"
        start = len(runs)
        for _ in range(4):
            host.frame()
        assert len(runs) == start
        host.frame((178, 68))
        assert not host.cache.imgui_input.left
        host.click(178, 68)
        assert samples[-1][0][0] == "width"
        host.io.mouse_down[2] = True
        host.frame()
        host.io.mouse_down[2] = False
        host.frame()
        assert samples[-1][0][0] == "focus"
        assert samples[-1][0][1] == (1, 0, "fill")
        assert not host.cache.imgui_input.left
        host.frame(active=False)
        count = len(samples)
        host.frame((100, 42))
        assert len(samples) == count
    finally:
        host.close()


def test_click_a_docked_source_and_an_edge_once_per_frame():
    history = []
    cursors = []
    plan = prepare(_row)

    @gui
    def preview(selection=(), event=None, draw_state=None):
        probe = plan(440, 120, 16)
        cursor = imgui.get_cursor_screen_pos()
        state = inspect_layout(probe, event, selection, primary=True, bar=(0.0, 100.0, 620.0))
        cursors.append((cursor, imgui.get_cursor_screen_pos()))
        draw_state.selection = state
        history.append(state)

    host = Host(lambda: preview(name="preview", left=0, top=0, width=620, height=310))

    def frame(position, down=False):
        host.frame(position=position, down=down)
        twice = host.cache.executor.end_frame()
        assert not twice, [host.cache.records[node][2].__name__ for node in twice]

    try:
        host.cache.executor.end_frame()
        frame((70, 48))
        assert not host.cache.imgui_input.left
        frame((160, 48))
        frame((160, 48), True)
        frame((160, 48))
        assert history[-1][0] == "focus"
        frame((140, 121))
        frame((140, 121), True)
        frame((140, 121))
        assert host.cache.focus.stack
        frame((140, 176))
        frame((140, 176), True)
        frame((140, 176))
        assert not host.cache.focus.stack
        assert history[-1][0] == "gap"
        assert history[-1][1] == (0, 2, "fill")
        for original, actual in cursors:
            assert actual == original
        initial = len(history)
        for _ in range(4):
            frame((140, 176))
        assert len(history) == initial
    finally:
        host.close()
