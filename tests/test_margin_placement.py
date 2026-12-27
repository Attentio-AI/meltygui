"""Public margins on ordinary flow and caller-allocated rectangles."""
import pytest
import numpy as np
from editor_host import Host
from test_relative_style import raster

from meltygui import gui, imgui, style
from meltygui.core.runtime.toggles import Toggles
from meltygui.rust import draw_any, draw_button


@pytest.fixture(autouse=True)
def textures(style_rules, monkeypatch):
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)


def bounds(host):
    root, = host.cache.root_ids
    ys, xs = np.nonzero(raster(host.cache, root)[..., 3] > .2)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


@pytest.mark.parametrize('mode', ['imgui', 'draw', 'button', 'dict'])
@pytest.mark.parametrize('margin', [4, [4, 4], lambda: 4, lambda parent, delta: parent + delta + 4])
def test_filling_controls_share_visible_perimeter(mode, margin):
    data = {'a': 1, 'b': 2}
    sizes = []

    @gui
    def panel(width=0., height=0.):
        sizes.append((width, height, *imgui.get_content_region_available()))
        imgui.get_window_draw_list().add_rect_filled(0, 0, width, height, 0xffffffff)

    @gui(width=280, height=140)
    def page():
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8., 4.))
        with style(margin=margin):
            if mode == 'imgui':
                imgui.button("Hello", *imgui.get_content_region_available())
            elif mode == 'draw':
                panel()
            elif mode == 'button':
                draw_button("Hello", height=1e8)
            else:
                draw_any(data)
        imgui.pop_style_var()

    host = Host(lambda: page(left=0, top=0))
    try:
        # The 280 x 140 body moves intact. Its far sides meet the parent clip.
        assert bounds(host) == (4, 4, 280, 140)
        if mode == 'draw':
            assert sizes == [(280, 140, 280, 140)]
        if mode != 'imgui':
            root, = host.cache.root_ids
            child, = host.cache.graph.info(root)['children']
            assert host.cache.graph.rect(child) == (4, 4, 280, 140)
    finally:
        host.close()


@pytest.mark.parametrize('margin', [6, [6, 6], lambda: 6])
def test_dictionary_keys_and_fields_share_a_row(margin):
    data = {'One': 1, 'Two': 2, 'Three': 3}

    @gui
    def page(input_value):
        with style(margin=input_value):
            draw_any(data)

    host = Host(lambda amount: page(amount, width=350, height=180, left=0, top=0), amount=0)
    try:
        cache = host.cache
        def rows():
            return [cache.graph.rect(node) for node, (_, _, fn) in cache.records.items()
                    if fn.__name__ == 'draw_int']

        first, second, _ = rows()
        for amount, m in ((margin, 6), (0, 0)):
            host.frame(amount=amount)
            image = raster(cache, next(iter(cache.root_ids)))
            for i, (x, y, w, h) in enumerate(rows()):
                assert h == first[3]
                assert y == first[1] + m + i * (second[1] - first[1] + 2 * m)
                # Bright label pixels sit on the same line as the matching number.
                assert image[int(y + m):int(y + m + h), :100, :3].max() > .4
    finally:
        host.close()


@pytest.mark.parametrize('cached', [False, True])
def test_position_defaults_and_call_overrides_apply_once(cached):
    seen = []

    @gui(use_cache=cached, width=40, height=18, left=10, top=15)
    def cell(input_value, left=None, top=None, width=0., height=0.):
        seen.append((left, top, width, height))
        imgui.button("target", width, height)

    @gui
    def parent(input_value):
        with style(margin=(6, 8, 2, 1)):
            cell(input_value, **({'top': 25} if input_value else {}))

    host = Host(lambda change: parent(change, width=240, height=165, left=0, top=0), change=False)
    try:
        for change in (False, True, False):
            host.frame(change=change)
            assert seen[-1] == (16, 33 if change else 23, 40, 18)
    finally:
        host.close()


@pytest.mark.parametrize('amount, expected', [
    (10, (30, 30, 100, 40)), ((2, 3, 5, 7), (22, 23, 100, 40)),
    (lambda: 10, (30, 30, 100, 40)), ([10, 1], (30, 30, 100, 40)),
    (-4, (16, 16, 100, 40)),
])
def test_placed_view_rect_pixels_and_input_reverse(amount, expected):
    seen, clicks = [], []

    @gui
    def chip(width=0., height=0., cache=None, event=None):
        seen.append((cache.current, width, height, *imgui.get_content_region_available()))
        imgui.get_window_draw_list().add_rect_filled(0, 0, width, height, 0xffffffff)
        if event.left_mouse_down():
            clicks.append((event.x, event.y))

    @gui(width=200, height=120)
    def page(input_value):
        with style(margin=input_value):
            chip(left=20, top=20, width=100, height=40)

    host = Host(lambda value: page(value, left=0, top=0), value=0)
    try:
        for value, rect in [(amount, expected), (None, (20, 20, 100, 40)), (amount, expected)]:
            host.frame(value=value)
            x, y, w, h = rect
            node, *size = seen[-1]
            assert host.cache.graph.rect(node) == rect
            assert size == [w, h, w, h]
            assert bounds(host) == (x, y, x + w, y + h)
            host.cache.graph.invalidate_node(node)
            host.frame()
            assert host.cache.graph.rect(node) == rect
            assert bounds(host) == (x, y, x + w, y + h)
            runs = host.cache.executor.runs
            host.frame()
            assert host.cache.executor.runs == runs
        host.click(x - 1, y + 1)
        host.click(x + w, y + 1)
        host.click(x + 1, y + 1)
        assert clicks == [(1, 1)]
    finally:
        host.close()


@pytest.mark.parametrize('mode', ['button', 'hit', 'custom', 'dummy'])
@pytest.mark.parametrize('amount,gap', [(4, 12), ([4, 4], 12), (lambda: 4, 8),
                                       (lambda kind, parent, delta: parent + delta + 4, 12)])
def test_perimeter_starts_at_zero_only_siblings_split_spacing(mode, amount, gap):
    positions = []

    @gui(width=None, height=None)
    def pair():
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (4., 4.))
        with style(margin=amount):
            for i in range(2):
                x, y = imgui.get_cursor_screen_pos()
                if mode == 'button':
                    imgui.button(str(i), 50, 20)
                elif mode == 'dummy':
                    imgui.dummy(50, 20)
                else:
                    imgui.invisible_button(str(i), 50, 20)
                    if mode == 'custom':
                        imgui.get_window_draw_list().add_rect_filled(x, y, x + 50, y + 20, 0xffffffff)
                positions.append(tuple(imgui.get_item_rect_min()))
        imgui.pop_style_var()

    host = Host(lambda: pair(left=0, top=0))
    try:
        assert positions == [(4, 4), (4, 24 + gap)]
        root, = host.cache.root_ids
        assert host.cache.graph.rect(root)[2:] == (58, 48 + gap)
        if mode == 'custom':
            assert bounds(host) == (4, 4, 54, 44 + gap)
    finally:
        host.close()


@pytest.mark.parametrize('size,expected', [
    ((None, None), (30, 30, 50, 20)), ((100, None), (30, 30, 100, 20)),
    ((None, 40), (30, 30, 50, 40)), ((1e8, 1e8), (30, 30, 180, 100)),
])
def test_placed_axes_keep_their_sizes_independently(size, expected):
    nodes = []

    @gui
    def cell(cache=None):
        nodes.append(cache.current)
        imgui.dummy(50, 20)

    @gui
    def page():
        with style(margin=10):
            cell(left=20, top=20, width=size[0], height=size[1])

    host = Host(lambda: page(width=200, height=120, left=0, top=0))
    try:
        assert host.cache.graph.rect(nodes[0]) == expected
    finally:
        host.close()
