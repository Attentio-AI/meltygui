"""Drive the public tab strip through the native input and cache paths."""
from os.path import basename

import pytest
from editor_host import Host

from meltygui.rust import draw_tab, draw_tabs

FILES = ('src/main.py', 'tests/main.py', 'README.md')


@pytest.fixture
def show():
    hosts = []

    def open_strip(**arguments):
        host = Host(draw_tabs, left=10.0, top=10.0, **arguments)
        hosts.append(host)
        host.frame()
        return host

    yield open_strip
    for host in hosts:
        host.close()


def boxes(host, view=draw_tab):
    body = view.__gui_definition__[0]
    graph = host.cache.graph
    return [graph.rect(node) for node, record in host.cache.records.items() if record[2] is body]


def press(host, index, shift=False):
    x, y, width, height = boxes(host)[index]
    point = (10.0 + x + width / 2, 10.0 + y + height / 2)
    executor = host.cache.executor
    executor.end_frame()
    host.io.key_shift = shift
    result = host.frame(point, True)
    assert not executor.end_frame()
    host.io.key_shift = False
    host.frame(point, False)
    assert not executor.end_frame()
    return result


def test_equal_captions_pick_the_original_objects(show):
    host = show(input_value=FILES[0], options=FILES, label=basename)
    changed, selected = press(host, 1)
    assert changed and selected is FILES[1]
    assert press(host, 1) == (False, FILES[1])
    assert press(host, 0) == (True, FILES[0])


def test_display_names_and_mixed_types(show):
    host = show(input_value=None, options={'One': 1, 'Text': '1'})
    assert press(host, 0) == (True, 1)
    assert press(host, 1) == (True, '1')
    mixed = show(input_value=1, options=(1, '1'))
    assert press(mixed, 1) == (True, '1')


def test_rebuilt_options_keep_the_pressed_tab(show):
    def points():
        return [(i, i + 1) for i in range(3)]

    host = show(input_value=None, options=points())
    x, y, width, height = boxes(host)[1]
    point = (10.0 + x + width / 2, 10.0 + y + height / 2)
    executor = host.cache.executor
    executor.end_frame()
    result = host.frame(point, True, options=points())
    assert result == (True, (1, 2))
    assert not executor.end_frame()
    assert host.frame(point, False, options=points()) == (False, (1, 2))
    assert not executor.end_frame()


def test_list_edits_and_release_are_delivered_once(show):
    selected = []
    host = show(input_value=selected, options=FILES)
    for index, shift, expected, changed in [
        (1, False, [FILES[1]], True),
        (1, False, [FILES[1]], False),
        (0, True, [FILES[1], FILES[0]], True),
        (0, False, [FILES[0]], True),
        (0, True, [], True)
    ]:
        edited, result = press(host, index, shift)
        assert result is selected and selected == expected and edited is changed
        assert host.result == (False, expected)


def test_empty_and_filtered_choices_keep_the_selection(show):
    assert show().result == (False, None)
    assert show(input_value=FILES[0], options={}).result == (False, FILES[0])
    host = show(input_value=FILES[0], options=FILES[1:])
    assert host.result == (False, FILES[0])
    assert press(host, 0) == (True, FILES[1])


def test_wrap_and_narrow_row(show):
    host = show(input_value=None, options=FILES, width=None)
    (strip,) = boxes(host, draw_tabs)
    x, y, w, h = boxes(host)[-1]
    assert strip[2:] == pytest.approx((x + w, h), abs=1)
    host.frame(width=100)
    assert boxes(host)[-1][1] > y
    assert press(host, 2) == (True, FILES[2])
    host.frame(width=100, height=32)
    assert all(y == 0 and x + w <= 101 and h == 32 for x, y, w, h in boxes(host))
    assert press(host, 0) == (True, FILES[0])


@pytest.mark.parametrize('height', [None, 32])
def test_caption_stays_put_when_a_tab_is_clipped(show, monkeypatch, height):
    from test_relative_style import raster

    from meltygui.core.runtime.toggles import Toggles

    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    host = show(options=('a-long-filename.png',), width=240, height=height)
    root, = host.cache.root_ids

    def prefix():
        return raster(host.cache, root)[:, :48]

    initial = prefix()
    for width in (100, 64, 240):
        host.frame(width=width, resizing=True)
        assert (prefix() == initial).all()


@pytest.mark.parametrize("cached", [False, True])
def test_margin_outside_columns_moves_the_tab_strip_once(cached, monkeypatch):
    import numpy as np
    from test_relative_style import raster
    from meltygui import columns, gui, style
    from meltygui.core.runtime.toggles import Toggles
    from meltygui.effects import shadow

    monkeypatch.setattr(Toggles.Rust, 'auto_cache', cached)
    choices = ('Code', 'GUI')

    @gui
    def page(input_value: int):
        with style(margin=(input_value, 1, 0, 0), effect=shadow(strength=.26)):
            with columns(4) as panes:
                with panes[2]:
                    return draw_tabs(options=choices)

    host = Host(lambda gap: page(gap, left=0, top=0, width=800, height=240), gap=2)
    try:
        cache = host.cache
        root, = cache.root_ids
        strip, = [n for n, record in cache.records.items() if record[2] is draw_tabs.__gui_definition__[0]]
        original = None
        for gap in (2, 14, 30, 5, 2):
            host.frame(gap=gap)
            host.frame()
            x, y, w, h = map(int, cache.graph.rect(strip))
            first, second = boxes(host)
            width = int(first[2])
            assert (x, y, w) == (404 + gap, 5, 192)
            assert first[:2] == (0, 0)
            assert second[0] == first[2] + 2 + gap
            image = raster(cache, root)[y:y+h, x:x+width]
            if original is None:
                original = image.copy()
            np.testing.assert_allclose(image, original, atol=.004)
            assert image[h // 2, -2, 3] > .5
        host.frame(position=(x + width - 3, y + h // 2), down=True)
        assert host.result == (True, 'Code')
    finally:
        host.close()


def test_pages_keep_their_own_controls():
    """A hidden page may lose its drawing, but switching back must recover its edit."""
    from meltygui import gui, tabs
    from meltygui.rust import draw_bool

    @gui
    def panel():
        with tabs('Light', 'Dark') as (light, dark):
            if light:
                return False, ('light', draw_bool()[1])
            if dark:
                return False, ('dark', draw_bool()[1])

    host = Host(panel, left=10, top=10, width=280, height=160)
    try:
        assert host.result == (False, ('light', False))
        x, y, _, height = boxes(host, draw_bool)[0]
        host.click(20 + x, 10 + y + height / 2)
        assert host.result == (False, ('light', True))
        press(host, 1)
        assert host.result == (False, ('dark', False))
        press(host, 0)
        assert host.result == (False, ('light', True))
        host.frame()  # Let the strip confirm the last press.
        before = host.cache.executor.runs
        host.frame()
        assert host.cache.executor.runs == before
    finally:
        host.close()


def test_shift_click_opens_pages_in_resizable_columns():
    """Any initial widths work if both controls fit and the divider moves between them."""
    from meltygui import gui, tabs
    from meltygui.rust import draw_bool

    @gui
    def panel():
        shown = {}
        with tabs('Light', 'Dark') as (light, dark):
            if light:
                _, shown['light'] = draw_bool()
            if dark:
                _, shown['dark'] = draw_bool()
        return False, shown

    host = Host(panel, left=10, top=10, width=500, height=200)
    try:
        def buttons():
            cache = host.cache
            return sorted(cache.position(n) for n, r in cache.records.items()
                          if r[2] is draw_bool.__gui_definition__[0])

        def click(point):
            host.click(point[0] + 12, point[1] + 10)
            return host.result[1]

        press(host, 1)
        solo, = buttons()
        assert click(solo) == {'dark': True}
        press(host, 0, shift=True)
        assert host.result[1] == {'light': False, 'dark': True}
        left, right = buttons()
        assert left[0] < right[0] and left[1] == right[1]
        assert click(solo) == {'light': True, 'dark': True}
        assert click(right) == {'light': True, 'dark': False}

        layout, = host.cache.geometry.layouts.values()
        x = 10 + layout.sizes()[0]
        host.frame((x, 120), True)
        host.frame((x + 80, 120), True)
        host.frame((x + 80, 120), False)
        _, moved = buttons()
        assert moved[0] > right[0]
        assert click(right) == {'light': True, 'dark': False}
        assert click(moved) == {'light': True, 'dark': True}

        press(host, 0, shift=True)
        assert host.result[1] == {'dark': True}
        assert click(moved) == {'dark': True}
        assert click(solo) == {'dark': False}
        press(host, 1, shift=True)
        assert host.result[1] == {'dark': False}
        press(host, 0, shift=True)
        assert buttons()[1] == pytest.approx(moved)
        press(host, 0)
        assert host.result[1] == {'light': True}
        host.frame()
        before = host.cache.executor.runs
        host.frame()
        assert host.cache.executor.runs == before
    finally:
        host.close()


@pytest.mark.parametrize('nested', [False, True])
def test_wrapped_comparison_fits_controls_and_divider(nested):
    """Any padding works if the divider reaches the last full-height control."""
    from meltygui import gui, tabs
    from meltygui.rust import draw_bool

    @gui(height=None)
    def panel():
        with tabs('One', 'Two') as (one, two):
            if one:
                draw_bool()
            if two:
                draw_bool()
                draw_bool()

    @gui
    def window():
        panel()

    host = Host(window if nested else panel, left=10, top=10, width=400)
    try:
        natural = boxes(host, draw_bool)[0][3]
        press(host, 1, shift=True)
        layout, = host.cache.geometry.layouts.values()
        height = host.cache.graph.rect(layout.owner)[3]
        buttons = boxes(host, draw_bool)
        assert len(buttons) == 3
        for _, y, _, h in buttons:
            assert h == pytest.approx(natural)
            assert y + h <= height

        x = 10 + layout.sizes()[0]
        y = 10 + max(y + h / 2 for _, y, _, h in buttons)
        host.frame((x, y), True)
        host.frame((x + 40, y), True)
        host.frame((x + 40, y), False)
        assert 10 + layout.sizes()[0] > x
    finally:
        host.close()


def test_compared_pages_follow_the_available_captions():
    """Selection follows labels through filtering, regardless of the order of clicks."""
    from meltygui import gui, tabs

    @gui
    def panel(input_value: tuple):
        with tabs(*input_value) as active:
            return False, tuple(name for name, show in zip(input_value, active) if show)

    host = Host(panel, input_value=FILES, left=10, top=10, width=500, height=200)
    try:
        press(host, 2, shift=True)
        assert host.result[1] == (FILES[0], FILES[2])
        press(host, 1, shift=True)
        assert host.result[1] == FILES
        assert host.frame(input_value=FILES[::-1])[1] == FILES[::-1]
        assert host.frame(input_value=FILES[1:])[1] == FILES[1:]
        assert host.frame(input_value=FILES[:1])[1] == FILES[:1]
    finally:
        host.close()


def test_page_content_can_change_without_redrawing_the_strip():
    """The page may redraw inline or reuse a child. Leave its unchanged tabs alone."""
    from meltygui import gui, imgui, tabs

    @gui
    def panel(input_value: int):
        with tabs('Score', 'Time') as (score, _):
            if score:
                imgui.text(str(input_value))

    host = Host(panel, input_value=0, width=280, height=160)
    try:
        host.frame()
        before = host.cache.executor.runs
        host.frame(input_value=1)
        assert host.cache.executor.runs - before == 1
    finally:
        host.close()


def test_page_selection_follows_the_caption():
    """Any tab spacing or row breaks work. Pick the same page after reordering."""
    from meltygui import gui, tabs

    @gui
    def panel(input_value: tuple):
        with tabs(*input_value) as active:
            return False, tuple(name for name, show in zip(input_value, active) if show)

    host = Host(panel, input_value=(), left=10, top=10, width=280, height=160)
    try:
        assert host.result == (False, ())
        assert host.frame(input_value=FILES) == (False, FILES[:1])
        press(host, 1)
        assert host.result == (False, FILES[1:2])
        assert host.frame(input_value=FILES[1:]) == (False, FILES[1:2])
        host.cache.executor.end_frame()
        assert host.frame(input_value=FILES[2:]) == (False, FILES[2:])
        assert not host.cache.executor.end_frame()
    finally:
        host.close()


def test_page_press_follows_wrapping_in_both_directions():
    """The second tab may wrap alone or share a row with other tabs."""
    from meltygui import gui, tabs

    @gui
    def panel():
        with tabs('Original', 'Revision') as (original, revision):
            return False, (original, revision)

    host = Host(panel, left=10, top=10, width=300, height=200)
    try:
        def target():
            cache = host.cache
            tab, = (n for n, record in cache.records.items() if record[2] is draw_tab.__gui_definition__[0]
                    and cache.graph.state(n).input_value == 'Revision')
            x, y = cache.position(tab)
            _, _, w, h = cache.graph.rect(tab)
            return x + w / 2, y + h / 2

        old = target()
        for width in (90, 300):
            host.frame(width=width, resizing=True)
            here = target()
            assert old[1] != here[1]
            host.click(*old)
            assert host.result == (False, (True, False))
            host.click(*here)
            assert host.result == (False, (False, True))
            press(host, 0)
            assert host.result == (False, (True, False))
            old = here
    finally:
        host.close()


@pytest.mark.parametrize('axis', ['columns', 'rows'])
def test_page_splits_remember_independent_dividers(axis):
    """Either page can reuse the layout or recreate it at its own saved size."""
    from meltygui import columns, gui, rows, tabs

    split = columns if axis == 'columns' else rows
    layouts = []

    @gui
    def panel():
        with tabs('Edit', 'Preview'):
            layouts.append(split(2))

    host = Host(panel, left=10, top=10, width=400, height=320)
    try:
        layout = layouts[-1]
        start = layout.sizes()
        x, y, w, h = host.cache.geometry.layout_rect(layout)
        center = (x + w / 2, y + h / 2)
        target = (center[0] + 44, center[1]) if split is columns else (center[0], center[1] + 44)
        host.frame(center, True)
        host.frame(target, True)
        host.frame(target, False)
        moved = layouts[-1].sizes()
        assert moved[0] > start[0]
        press(host, 1)
        assert layouts[-1].sizes() == pytest.approx(start)
        press(host, 0)
        assert layouts[-1].sizes() == pytest.approx(moved)
    finally:
        host.close()


def test_no_idle_runs(show):
    host = show(input_value='A', options=('A', 'B'))
    press(host, 1)
    host.frame()
    executor = host.cache.executor
    before = executor.runs
    host.frame()
    assert executor.runs == before
