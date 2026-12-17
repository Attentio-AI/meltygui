"""R2. A moving block must follow its call even when the number of pushes is unchanged."""
from contextlib import nullcontext

import numpy
import meltygui_imgui as imgui

from conftest import _ensure_gl_context
from meltygui.core.rendering.retained_gui_prototype import RetainedGui
from meltygui.core.styling.relative_style import style
from test_relative_style import light, pixels, rules, typeface


def test_reuse_composite_until_the_next_edit(rules):
    import weakref
    from test_relative_style import row, surface

    owner, levels = surface({1: 0})
    rules["app:view1"] = row(lambda parent, delta: parent)
    capture = owner.captures[1]

    def paint(step):
        capture.begin_view(50, 50, 0, 0, b"chip")
        owner.stack.append(1)
        with style(background=lambda parent, delta: parent + delta + step):
            handle = weakref.ref(capture.told[-1][1])
        owner.stack.pop()
        capture.end_view(True)
        capture.told.clear()
        return handle

    first = paint(0.1)
    assert first() is not None and paint(0.1)() is first()
    assert paint(0.2)() is not None and first() is None
    levels.release()

def test_font_pair_uses_the_intermediate_difference(rules, typeface):
    from meltygui import gui

    seen = {}

    @gui(height=None)
    def label():
        seen["child"] = imgui.get_font_size()
        imgui.text("Child")

    def app():
        with style(font_size=[lambda: 24, lambda: 16]):
            with style(font_size=[lambda: 26, lambda parent, delta: parent + delta]):
                seen["parent"] = imgui.get_font_size()
                label()

    host = typeface(app)
    host.settle()
    print("Resolved points", seen)
    assert seen == {"parent": 26, "child": 18}


def test_direct_helper_and_equal_value(rules):
    from conftest import begin_frame, end_frame
    from meltygui.core.styling.layout_basis import trace

    class Look:
        gap = 12

    class Proof:
        gap = 12

    def spacing(owner):
        return owner.gap

    def draw(first, other):
        imgui.dummy(24, first.gap)
        imgui.dummy(24, spacing(first))
        imgui.dummy(24, other.gap)

    begin_frame()
    imgui.begin("measures")
    capture = imgui.DrawCapture("measures")
    try:
        capture.begin_view(160, 200, 0, 0, b"measures")
        imgui.core._show_hierarchy(capture, True)
        probe = trace(draw, Look, Proof)
        changes = {}
        for name in probe.inputs:
            changes[name] = [r.values[3] - r.values[1] for r in probe.tape.forward(**{name: 1})]
        print("Owners and slopes", probe.inputs, changes)
        assert sorted(changes.values()) == [[0, 0, 1], [1, 1, 0]]
    finally:
        capture.end_view(True)
        capture.close()
        imgui.end()
        end_frame()


def test_new_difference_crosses_a_cached_capture(rules):
    from editor_host import Host
    from meltygui import gui

    seen = []

    def keep(parent, delta):
        seen.append((parent[0], delta[0], (parent + delta)[0]))
        return parent + delta

    @gui(width=60, height=60)
    def child():
        imgui.get_window_draw_list().add_rect_filled(0, 0, 60, 60, (0.5,) * 3, 12)

    @gui(width=140, height=140)
    def panel():
        imgui.get_window_draw_list().add_rect_filled(0, 0, 140, 140, (0.1,) * 3, 18)
        child(left=30, top=30)

    def app():
        with style(radius=[lambda: 24, lambda: 16]):
            with style(radius=[lambda: 26, keep]):
                panel()

    host = Host(app)
    try:
        for _ in range(3):
            host.frame()
        print("Radius relationship", seen)
        assert (26, -8, 18) in seen
    finally:
        host.close()


def test_hosted_spacing_uses_the_same_pitch(tmp_path, rules, monkeypatch):
    import sys
    monkeypatch.setitem(sys.modules, "meltygui.core.styling.layout_style", None)
    from editor_host import Host
    from meltygui import gui_module

    path = tmp_path / "guest.py"
    path.write_text("""
import glfw, imgui
while True:
    glfw.wait_events()
    imgui.new_frame()
    imgui.begin_child('guest', 200, 150)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (12, 12))
    imgui.button("Left", 35, 20)
    first = imgui.get_item_rect_max()
    imgui.same_line()
    imgui.button("Right", 35, 20)
    gap_x = imgui.get_item_rect_min().x - first.x
    imgui.button("Below", 35, 20)
    gap_y = imgui.get_item_rect_min().y - first.y
    imgui.pop_style_var()
    imgui.end_child()
""")
    guest = gui_module(path, background=False, live=False)
    clear = style(margin=lambda parent, delta: (parent + delta) * (1, 1, 0, 0))
    double = style(margin=lambda parent, delta: (parent + delta) * (2, 2, 1, 1))

    def app(stage):
        with clear if stage else nullcontext(), double if stage == 2 else nullcontext():
            guest(width=220, height=180)

    host = Host(app, stage=0)
    try:
        module = next(iter(host.cache.bindings.values())).state.app
        for stage, gap in ((0, 12), (1, 6), (2, 12), (1, 6), (0, 12)):
            host.frame(stage=stage)
            assert module.error is None
            print("Guest stage and gap", stage, module.namespace["gap_x"], module.namespace["gap_y"])
            assert module.namespace["gap_x"] == module.namespace["gap_y"] == gap
    finally:
        host.close()


def test_last_stop_keeps_labels_close(rules):
    from editor_host import Host
    from meltygui import gui

    positions = {}

    @gui(height=None)
    def group(input_value: int):
        imgui.dummy(20, 10)
        gap = imgui.get_cursor_pos_y() - imgui.get_item_rect_max().y
        positions[input_value] = gap - imgui.get_style().item_spacing.y
        imgui.dummy(20, 10)

    @gui(height=None)
    def column(input_value: int):
        with style(inside={group: style(margin=[(0, 0, 0, input_value), 0])}):
            group(0)
            group(1)

    host = Host(lambda: column(12))
    try:
        for _ in range(3):
            host.frame()
        assert positions == {0: 0, 1: 0}
    finally:
        host.close()


def test_local_gap_at_real_item_spacing(rules, monkeypatch):
    import sys
    from meltygui.core.styling.relative_style import Levels

    # No ancestral rule lookup or optional source measurement may participate.
    monkeypatch.delattr(Levels, "rule")
    for name in ("layout_style", "layout_trace", "layout_basis"):
        monkeypatch.setitem(sys.modules, "meltygui.core.styling." + name, None)
    from editor_host import Host
    from meltygui import gui

    results = {}
    clear = style(margin=lambda parent, delta: (parent + delta) * (1, 1, 0, 0))
    double = style(margin=lambda parent, delta: (parent + delta) * (2, 2, 1, 1))

    @gui(height=None)
    def row(input_value: int):
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (12, 12))
        imgui.dummy(32, 16)
        first = imgui.get_item_rect_max()
        imgui.same_line()
        imgui.dummy(32, 16)
        x = imgui.get_item_rect_min().x
        imgui.dummy(32, 16)
        y = imgui.get_item_rect_min().y
        results[input_value] = (x - first.x, y - first.y)
        imgui.pop_style_var()

    @gui(height=None)
    def all_rows(input_value: int):
        row(0, width=input_value)
        with clear:
            row(1, width=input_value)
            with double:
                row(2, width=input_value)
                with style(margin=-8):
                    row(3, width=input_value)

    host = Host(all_rows, input_value=420)
    assert not host.cache.executor.end_frame()
    try:
        for width in (400, 286, 285, 286, 400):
            results.clear()
            for _ in range(3):
                host.frame(input_value=width)
                assert not host.cache.executor.end_frame()
            print("Width and gaps", width, results)
            assert results == {0: (12, 12), 1: (6, 6), 2: (12, 12), 3: (-4, -4)}
            idle = host.cache.executor.runs
            host.frame()
            assert idle == host.cache.executor.runs
            assert not host.cache.executor.end_frame()
    finally:
        host.close()


def test_move_both_layers_between_cached_calls(rules, monkeypatch):
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, "auto_cache", False)
    _ensure_gl_context()
    cache = RetainedGui(calibration=False)
    cache.melty_colors()
    nodes = {}
    runs = []
    lift = style(background=0.1)
    twice = style(background=lambda parent, delta: (parent + delta) * 2)

    @cache.gui(width=24, height=24)
    def chip(input_value: int):
        nodes[input_value] = cache.current
        runs.append(input_value)
        imgui.get_window_draw_list().add_rect_filled(0, 0, 24, 24, (0.2, 0.2, 0.2))

    @cache.gui(width=100, height=40)
    def pair():
        for i in (0, 1):
            with lift if active == i else nullcontext(), twice if active == i else nullcontext():
                chip(i, key=i, left=30 * i, top=0)

    def frame():
        runs.clear()
        cache._take_later()
        cache.flush()
        with cache.frame():
            pair()
        cache.flush()
        assert len(set(runs)) == len(runs)

    try:
        for active in (None, 0, 1, None):
            cache.invalidate(pair)
            for _ in range(3):
                frame()
            for i, node in nodes.items():
                rgb = pixels(cache, node, 24, 24)[10, 10, :3]
                numpy.testing.assert_allclose(rgb, light(0.6 if i == active else 0.2), atol=0.025)
            assert len(nodes) == 2 and not runs
    finally:
        cache.close()
