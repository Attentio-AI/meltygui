"""The same original elements, offsets and signed constraints across layout callers."""
from itertools import pairwise

import pytest
from conftest import begin_frame, end_frame
from editor_host import Host
from meltygui_imgui.layout import Record, Recorder
from test_layout_axes import columns, partition
from test_layout_styles import ROWS, feed, fills, painted, scope_of, solved, styles  # noqa: F401

from meltygui import gui, imgui, style
from meltygui.core.styling.layout_children import Children
from meltygui.core.styling.layout_inspector import _controllers, _measurements
from meltygui.core.styling.layout_relations import Elements, Rates, containment


@pytest.mark.style_internal
def test_unknown_width_is_not_evidence_of_a_resize():
    begin_frame()
    imgui.begin("Unknown width", flags=imgui.WINDOW_NO_SAVED_SETTINGS)
    try:
        with Recorder() as tape:
            x = tape.seed("left", 10)
            imgui.get_window_draw_list().add_rect_filled(x, 10, tape.unknown(100), 30, 0xffffffff)
    finally:
        imgui.end()
        end_frame()
    # We can pick the left edge, but cannot tell how the span changes.
    assert _controllers(tape, {"left": 10}, (0, 0, "fill")) == (["left"], True)

    rates = Rates(tape, {"left": (None, (0, 0)), "top": (None, (0, 1)), "width": ((0, 0), (0, 2))},
                  {"back": {"left": -0.5}})
    assert rates["left", "back"] == -0.5
    assert rates["top", "back"] == 0.
    assert rates["width", "back"] is None
    assert rates["bottom", "back"] is None
    assert rates["left", "unsampled"] is None


@pytest.mark.style_internal
def test_hosted_unknown_size_cannot_prove_a_fixed_slot(monkeypatch):
    children = Children()
    children.scope = object()
    children.partitions = 0
    monkeypatch.setattr(imgui.core, "_layout_space", lambda scope: (0, 0, 6, 0))

    def slots(span):
        return [("left", 0, children.tape.unknown(40)), ("right", 50, span - 50)]

    children.builders = {"slots": (0, None, slots)}
    begin_frame()
    imgui.begin("Allocation", flags=imgui.WINDOW_NO_SAVED_SETTINGS)
    try:
        assert children.allocate("slots", 100) == [("left", 0, 40), ("right", 50, 50)]
        assert children.partitions == 0
    finally:
        imgui.end()
        end_frame()


@pytest.mark.style_internal
@pytest.mark.parametrize("gap", [7, -5, -10])
def test_one_recording_for_native_margins_local_solves_and_inspection(gap):
    view = gui(height=None)(solved(feed))

    def app():
        with style(margin=[0, 0, (0, 0, 0, gap)]):
            return view(ROWS, width=190)

    host = Host(app)
    try:
        node, scope = scope_of(host, view.__gui_definition__[0])
        layout = view.__gui_definition__[0].measurement
        probe, placed = layout.probe, layout.applied
        tape = probe.tape
        panel, *faces = [i for i, r in enumerate(tape.records) if r.kind == "fill"]
        hits = [i for i, r in enumerate(tape.records) if r.kind == "invisible"]
        if gap < -8:
            # An 8 px dummy cannot move the next cursor back by 10.
            assert placed is None
            assert all(probe.solve(face, bottom=gap) is None for face in faces)
            return
        inputs = _measurements(probe)
        for n, (face, hit) in enumerate(zip(faces, hits, strict=True)):
            group = probe.visual.elements.face(face)
            assert group.index == face and panel in group.parents
            assert hit not in group.members and tape.records[hit].values == group.bounds
            local = probe.solve(face, bottom=gap)
            assert local.changes == pytest.approx({"spacing": gap})
            # The inspector's paired offset moves both sizing and drawing.
            weights = inputs[f"spacing [row {n+1}]"].weights
            response = tape.forward(**weights)
            assert response[panel].values[3] == 1
            assert response[hit].values == (0, 0, 0, 0)
            assert local.records[panel].values[3] == tape.records[panel].values[3] + gap
            assert placed.records[face].values == placed.records[hit].values
            assert placed.records[face].values[1] == (48 + gap) * n
        height = 8 + len(ROWS) * (48 + gap)
        assert placed.records[panel].values[3] == host.cache.graph.rect(node)[3] == height
        host.cache.graph.invalidate_node(node)
        host.frame()
        assert layout.probe is probe and layout.applied is placed
        assert host.cache.graph.rect(node)[3] == height
    finally:
        host.close()


@pytest.mark.parametrize("gap", [7, -5])
def test_bottom_margin_moves_later_cards_their_hits_and_the_view_edge(gap):
    view = gui(height=None)(feed)

    def app():
        with style(margin=painted(0, (0, 0, 0, gap))):
            return view(ROWS, width=190, left=0, top=0)

    host = Host(app)
    try:
        node, capture = scope_of(host, feed)
        height = 8 + len(ROWS) * (48 + gap)
        for _ in range(2):
            panel, = fills(capture, 0xff335588)
            cards = fills(capture, 0xff554433)
            assert panel[3] == host.cache.graph.rect(node)[3] == height
            assert [card[1] for card in cards] == [(48 + gap) * n for n in range(len(ROWS))]
            host.cache.graph.invalidate_node(node)
            host.frame()
        # Hits follow the paint: the space between cards misses, 2 px above each bottom hits.
        for card, below in pairwise(cards):
            host.click((card[0] + card[2]) / 2, (card[3] + below[1]) / 2)
            assert not host.result[0]
        for card in cards:
            host.click((card[0] + card[2]) / 2, card[3] - 2)
            assert host.result[0]
    finally:
        host.close()


@pytest.mark.style_internal
def test_original_membership_stays_in_one_window_and_excludes_allocations():
    # Same leaf IDs in another batch. An allocation shorter than the
    # original paint is neither a paint parent nor an inferred clip.
    records = (
        Record("fill", 1, 7, 10, (0, 0, 120, 50)),
        Record("fill", 2, 7, 10, (0, 0, 120, 50)),
        Record("invisible", 1, 9, None, (0, 0, 120, 30)),
        Record("text", 1, 7, 11, (4, 4, 28, 16)),
        Record("text", 2, 7, 11, (4, 4, 28, 16)),
        Record("dummy", 1, 7, None, (0, 30, 0, 55)),
    )
    elements = Elements(records)
    assert list(elements.groups()) == [{0, 3}, {1, 4}]
    face = elements.face(3)
    assert face.index == 0 and face.bounds == records[0].values
    assert face.allocation(records, [2], 1) == (30, None)
    assert elements.face(2) is elements.face(5) is None


def test_fixed_partition_guard_preserves_negative_gaps():
    view = gui(height=100)(solved(partition))
    rows = columns()

    def app():
        with style(margin=[0, 0, (0, 0, -16, 0)]):
            return view(rows, width=300, left=0, top=0)

    host = Host(app)
    try:
        node, capture = scope_of(host, view.__gui_definition__[0])
        for _ in range(2):
            # Both flexible slots grow 16 px. The 10 px gaps become 6 px overlaps.
            assert fills(capture, 0xff123456) == [(0, 0, 300, 88)]
            assert fills(capture, 0xff664455) == [(0, 8, 136, 80), (130, 8, 170, 80), (164, 8, 300, 80)]
            host.cache.graph.invalidate_node(node)
            host.frame()
        # The grown slots take clicks where the gaps were.
        for x in (125, 175):
            host.click(x, 34)
            assert host.result[0]
    finally:
        host.close()


@pytest.mark.style_internal
def test_fixed_partition_solve_never_materializes_the_full_replay(monkeypatch):
    materialized = []
    forward = Recorder.forward

    def count(tape, **weights):
        materialized.append(weights)
        return forward(tape, **weights)

    monkeypatch.setattr(Recorder, "forward", count)
    view = gui(height=100)(solved(partition))
    rows = columns()

    def app():
        with style(margin=[0, 0, (0, 0, -16, 0)]):
            view(rows, width=300)

    host = Host(app)
    try:
        node, scope = scope_of(host, view.__gui_definition__[0])
        for _ in range(2):
            placed = view.__gui_definition__[0].measurement.applied
            # Both flexible slots grow 16 px. The 10 px gaps become 6 px overlaps.
            panel, *faces = [r.values for r in placed.records if r.kind == "fill"]
            assert panel == (0, 0, 300, 88)
            assert faces == [(0, 8, 136, 80), (130, 8, 170, 80), (164, 8, 300, 80)]
            assert faces == [r.values for r in placed.records if r.kind == "invisible"]
            host.cache.graph.invalidate_node(node)
            host.frame()
        probe = view.__gui_definition__[0].measurement.probe
        first = next(i for i, r in enumerate(probe.tape.records) if r.kind == "fill" and r.values[1] == 8)
        assert probe.solve(first, right=-16)
        # Only finite replay needs all the records, including at a negative request.
        assert not materialized
    finally:
        host.close()


@pytest.mark.style_internal
def test_containment_only_checks_originally_contained_spans():
    # Resizing a moving parent is fine. Existing overflow and missing
    # clip information cannot establish a containment constraint.
    assert containment((0, 80), (5, 75), (-10, 70), (-5, 65)) is True
    assert containment((0, 80), (5, 75), (-10, 70), (-5, 75)) is False
    assert containment((0, 80), (5, 85), (0, 70), (5, 85)) is None
    assert containment((0, 80), (5, 75), (0, None), (5, 75)) is None
