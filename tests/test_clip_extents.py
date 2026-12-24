"""A clip's width and height travel with its left and top."""
import pytest

from meltygui import columns, gui, imgui, rows, style
from meltygui.core.styling import clip_stack
from test_clip_stack import Scene, scene
from test_layout_styles import fills


def test_anchored_size_and_reversal():
    nodes, hits = [], []

    @gui
    def card(cache=None, event=None):
        nodes.append(cache.current)
        if event.left_mouse_down():
            hits.append(True)

    def body(width, height):
        card(left=14, top=20, width=200, height=80)

    h = scene(body)
    try:
        g = h.cache.graph
        for rule, rect in (
            ((20, 0, 10, 0), (34, 20, 210, 80)),
            ((90, 49, 30, 1), (104, 69, 230, 81)),
            ((-5, 6, 0, 0), (9, 26, 200, 80)),
            ((0, 0, -50, -20), (14, 20, 150, 60)),
            (3, (17, 23, 203, 83)),
            (None, (14, 20, 200, 80)),
        ):
            h.frame(input_value=rule)
            assert g.rect(nodes[-1]) == rect
            count = h.cache.executor.runs
            h.frame()
            assert h.cache.executor.runs == count
        h.frame(input_value=(20, 0, 10, 0))
        h.click(24, 35)
        h.click(241, 35)
        h.click(245, 35)
        assert hits == [True]
    finally:
        h.close()


def test_callable_receives_width_and_height_through_two_layers():
    nodes = {}

    @gui
    def block(input_value, cache=None):
        nodes[input_value] = cache.current
        if input_value:
            block(0, left=10, top=12, width=80, height=30)

    @gui
    def root():
        with style(clip=(4, 6, 8, 10)), style(clip=lambda parent, delta: parent + delta * .5):
            block(1, left=20, top=30, width=200, height=120)

    h = Scene(root, left=0, top=0, width=360, height=220)
    try:
        g = h.cache.graph
        assert g.rect(nodes[1]) == (12, 18, 104, 65)
        assert g.rect(nodes[0]) == (7, 9, 44, 20)
        h.cache.invalidate_node(nodes[1])
        h.frame()
        assert g.rect(nodes[0]) == (7, 9, 44, 20)
    finally:
        h.close()


def test_nested_raw_and_retained_clips_keep_independent_spans():
    nodes, hits = [], []

    @gui
    def chip(event=None, cache=None):
        nodes.append(cache.current)
        if event.left_mouse_down():
            hits.append(True)

    def body(width, height):
        draw = imgui.get_window_draw_list()
        imgui.push_clip_rect(10, 20, 280, 180, True)
        draw.push_clip_rect(30, 40, 160, 140, True)
        draw.add_rect_filled(50, 60, 65, 75, 0xff223344)
        draw.pop_clip_rect()
        chip(left=110, top=60, width=80, height=40)
        imgui.pop_clip_rect()

    h = scene(body)
    try:
        h.frame(input_value=(8, 5, 10, 6))
        clips = clip_stack.tree(h.cache)
        assert [r.now for r in clips] == [(18, 25, 280, 166), (46, 50, 140, 106), (126, 70, 90, 46)]
        assert fills(h.capture(), 0xff223344) == [(66, 70, 81, 85)]
        h.click(115, 73)
        h.click(214, 114)
        assert hits == [True]
    finally:
        h.close()


@pytest.mark.parametrize("split", [rows, columns])
def test_pure_translation_keeps_pane_sizes(split):
    nodes = {}

    @gui
    def tile(input_value, cache=None):
        nodes[input_value] = cache.current

    def body(width, height):
        for i, pane in enumerate(split(2, padding=10)):
            with pane:
                tile(i, key=i)

    h = scene(body)
    try:
        graph = h.cache.graph
        before = [graph.rect(nodes[i]) for i in range(2)]
        h.frame(input_value=(4, 3, 0, 0))
        for i, (x, y, w, d) in enumerate(before):
            assert graph.rect(nodes[i]) == (x+8, y+6, w, d)
        h.frame(input_value=None)
        assert [graph.rect(nodes[i]) for i in range(2)] == before
    finally:
        h.close()


@pytest.mark.parametrize("shared", [False, True])
def test_clamp_grows_for_descendants_then_shrinks_on_a_solo_redraw(shared, monkeypatch):
    from meltygui.core.runtime.toggles import Toggles
    from test_retained_gui_gpu import pixels

    monkeypatch.setattr(Toggles.Rust, 'auto_cache', shared)
    nodes, hits, sizes = {}, [], []
    show = [True]

    @gui
    def child(cache=None, event=None, width=0, height=0):
        nodes['child'] = cache.current
        imgui.get_window_draw_list().add_rect_filled(0, 0, width, height, 0xff0000ff)
        if event.left_mouse_down():
            hits.append(True)

    @gui
    def group(cache=None, width=0, height=0):
        nodes['group'] = cache.current
        if show[0]:
            child(left=-45, top=-40, width=180, height=135)

    @gui
    def container(cache=None, width=0, height=0):
        nodes['container'] = cache.current
        sizes.append((width, height))
        group(left=10, top=10, width=70, height=40)

    @gui
    def root():
        with style(clip=0):
            container(left=60, top=55, width=100, height=70)

    h = Scene(root, left=0, top=0, width=300, height=200)
    try:
        graph, gpu = h.cache.graph, h.cache.gpu
        root_id, = h.cache.root_ids
        h.frame()
        for present in (True, False, True):
            show[0] = present
            h.cache.invalidate_node(nodes['group'])
            h.frame()
            assert graph.rect(nodes['container']) == (60, 55, 100, 70)
            assert graph.clip_rect(nodes['container']) == (
                (25, 25, 205, 160) if present else (60, 55, 160, 125))
            output = pixels(gpu.texture(root_id), 300, 200)[::-1]
            for x, y in ((30, 30), (201, 156)):
                assert (output[y, x, 0] > 220) == present
                hits.clear()
                h.click(x, y)
                assert len(hits) == int(present)
            h.frame()
            count = h.cache.executor.runs
            h.frame()
            assert h.cache.executor.runs == count
        assert set(sizes) == {(100, 70)}
    finally:
        h.close()


def test_translated_fill_expands_once_and_reverses():
    nodes = {}

    @gui
    def content(cache=None):
        nodes[1] = cache.current

    @gui
    def panel(cache=None):
        nodes[0] = cache.current
        content()

    def body(width, height):
        panel(left=20, top=20, width=200, height=100)

    h = scene(body)
    try:
        for dx in (20, 50, 0, 20):
            h.frame(input_value=[0, (dx, 8, 0, 0)])
            h.frame()
            g = h.cache.graph
            assert g.rect(nodes[0]) == (20, 20, 200, 100)
            assert g.rect(nodes[1]) == (dx, 8, 200, 100)
            assert g.clip_rect(nodes[0]) == (20, 20, 220+dx, 128)
    finally:
        h.close()


def test_raw_clip_can_expand_a_retained_parent_and_still_receive_input():
    from test_retained_gui_gpu import pixels
    nodes, hits = [], []

    @gui
    def panel(cache=None):
        nodes.append(cache.current)
        imgui.push_clip_rect(30, 20, 140, 90, True)
        imgui.set_cursor_screen_pos((101, 68))
        if imgui.invisible_button('outside', 24, 18):
            hits.append(True)
        imgui.get_window_draw_list().add_rect_filled(101, 68, 125, 86, 0xff00ff00)
        imgui.pop_clip_rect()

    def body(width, height):
        panel(left=30, top=50, width=80, height=60)

    h = scene(body)
    try:
        h.frame(input_value=0)
        h.frame()
        assert h.cache.graph.clip_rect(nodes[-1]) == (30, 50, 170, 140)
        root, = h.cache.root_ids
        assert pixels(h.cache.gpu.texture(root), 360, 240)[::-1][124, 140, 1] > 220
        h.click(140, 124)
        assert hits == [True]
    finally:
        h.close()


@pytest.mark.parametrize("outer, inner, size, rect", [
    (columns, rows, (190, None), (20, 15, 210, 65)),
    (rows, columns, (None, 120), (20, 15, 70, 135)),
])
def test_wrapped_panes_clamp_to_the_measured_cells(outer, inner, size, rect):
    nodes = []

    @gui
    def panel(cache=None):
        nodes.append(cache.current)
        for pane in outer(2, padding=0):
            with pane:
                for cell in inner(2, mins=25, padding=0):
                    with cell:
                        imgui.text("row")

    h = scene(lambda w, d: panel(left=20, top=15, width=size[0], height=size[1]))
    try:
        for rule in (None, 0, (4, 3, 0, 0), None):
            h.frame(input_value=rule)
            x, y, r, b = rect
            expected = (x+4, y+3, r+12, b+9) if rule else rect
            assert h.cache.graph.clip_rect(nodes[-1]) == expected
    finally:
        h.close()


def test_scroll_stops_growth():
    nodes = {}

    @gui
    def line(cache=None):
        nodes[1] = cache.current

    @gui(scroll=True)
    def viewport(cache=None):
        nodes[0] = cache.current
        line(left=0, top=40, width=120, height=100)

    h = scene(lambda w, d: viewport(left=10, top=10, width=120, height=80))
    try:
        h.frame(input_value=0)
        h.frame()
        assert h.cache.graph.clip_rect(nodes[0]) == (10, 10, 130, 90)
        assert h.cache.graph.clip_rect(nodes[1]) == (10, 50, 130, 90)
    finally:
        h.close()
