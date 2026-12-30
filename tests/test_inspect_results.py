"""Inspect the selected use, including inputs and calls outside the live frame."""
import gc
import weakref

import pytest
from editor_host import Host
from test_derivatives_plan import scene
from test_origin_paths import inspect, nodes, popup_fields
from test_relative_style import typeface  # noqa: F401

from meltygui import Source
from meltygui.core.windowing import window_constants as glfw
from meltygui.model.source_file_model import flush


@pytest.mark.parametrize('floating', [False, True])
def test_undeclared_tint_keeps_the_winning_owner(tmp_path, floating):
    """Any numeric spelling works. Two equal tints can have different owners."""
    path = tmp_path / 'notes.py'
    module = scene(path, """
        from meltygui import gui

        @gui(tint=(.24, 0, .28, 1.))
        def note(tile: dict):
            pass

        @gui(width=700, height=470)
        def app():
            note({'id': 71}, key=71, melty_window=floating, initial=dict(left=0, top=0, width=180, height=120))
            note({'id': 72}, key=72, left=215, top=0, width=180, height=120, tint=(.24, 0, .28, 1.))
    """, floating=floating)
    _ = Source(path).tree
    host = Host(module['app'])
    try:
        cache = host.cache
        first, second = nodes(cache, 'note')
        original = (.24, 0, .28, 1.)
        target = (1.3, -.1, .4, 1.)
        for i, selected in enumerate((first, second)):
            fields = inspect(host, 'note', 40, 50, i)
            assert fields.tint == original
            assert host.field('draw_color', 'note', 'tint')
            fields.stack['note']['tint'] = target
            host.frame()
            host.frame()
            assert cache.backgrounds[selected] == pytest.approx(target)
            assert cache.backgrounds[(second, first)[i]] == original
            flush()
            written = next(line for line in path.read_text().splitlines() if '1.3' in line)
            assert ('@gui' if not i else 'key=72') in written
            popup_fields(host).tint = original
            host.frame()
            assert cache.backgrounds[selected] == original
            host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
            host.frame()
    finally:
        host.close()


def test_reordered_and_removed_drawing(tmp_path):
    """The item can disappear or leave a disabled popup. Its neighbor cannot inherit a drag."""
    path = tmp_path / 'bars.py'
    order = ['A', 'B']
    gains = {'A': .5, 'B': .5}
    app = scene(path, """
        from meltygui import gui, imgui

        @gui(width=710, height=480)
        def app(gains):
            draw = imgui.get_window_draw_list()
            for name in order:
                gain = gains[name]
                top = 20 if name == 'A' else 80
                draw.add_rect_filled(10., top, 400. * gain, top + 40, (.2, .5, .8))
    """, order=order)['app']
    _ = Source(path).tree
    host = Host(app, gains=gains)
    try:
        fields = inspect(host, 'app', 120, 35)
        assert fields.name == 'A'
        order.reverse()
        host.cache.invalidate_node(nodes(host.cache, 'app')[0])
        host.frame()
        popup_fields(host).gain = .6
        host.frame()
        assert gains == {'A': .6, 'B': .5}
        order.remove('A')
        host.cache.invalidate_node(nodes(host.cache, 'app')[0])
        host.frame()
        assert not host.cache.focus.stack or not popup_fields(host)._editable('gain')
    finally:
        host.close()


def test_result_uses_the_picked_layer_and_helper(tmp_path):
    """Allow any rule argument names and source spelling. Each edit has one destination."""
    path = tmp_path / 'results.py'
    app = scene(path, """
        from meltygui import gui, imgui, style

        def mix(base, offset, gain):
            return base + offset * gain

        class Look:
            background = lambda parent, delta: mix(parent, delta, .5)
            radius = lambda parent, delta: mix(parent, delta, .5)
            outline = lambda parent, delta: mix(parent, delta, .5)

        @gui(width=700, height=560, tint=(0., 0., 0., 1.))
        def app():
            draw = imgui.get_window_draw_list()
            with style(Look):
                draw.add_rect_filled(20., 20., 220., 180., (.4, .4, .4), 16.)
                draw.add_rect(20., 20., 220., 180., (.8, .8, .8), 16., 0, 6.)
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'app', 60, 70)
        assert fields.background == pytest.approx((.2,) * 3, abs=.002)
        assert fields.radius == 8.
        calls = fields.stack['add_rect_filled'].detail('radius')
        assert calls['mix']['gain'] == .5
        fields.radius = 12.
        host.frame()
        assert popup_fields(host).radius == 12.
        assert popup_fields(host).background == pytest.approx((.2,) * 3, abs=.002)
        host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
        host.frame()
        fields = inspect(host, 'app', 20, 70)
        assert fields.outline == 3.
        assert fields.stack['behind']['add_rect_filled']['radius'] == 12.
        fields.outline = 4.5
        host.frame()
        assert popup_fields(host).outline == 4.5
        popup_fields(host).stack['behind']['add_rect_filled']['radius'] = 8.
        host.frame()
        host.frame()
        assert popup_fields(host).stack['behind']['add_rect_filled']['radius'] == 8.
        flush()
        changed, = [line for line in path.read_text().splitlines() if '.75' in line]
        assert 'outline' in changed
    finally:
        host.close()


@pytest.mark.parametrize('selector', [False, True])
def test_equal_style_offsets_keep_their_declarations(tmp_path, selector, style_rules):
    """Any expansion of the style parameters works, provided the selected definition changes."""
    path = tmp_path / 'layers.py'
    app = scene(path, f"""
        from meltygui import gui, imgui, style

        {'' if selector else '@style(radius=2.5)'}
        @gui(width=300, height=180)
        def panel():
            imgui.get_window_draw_list().add_rect_filled(20, 20, 200, 120, (.4, .4, .4), 10.)

        @gui(width=700, height=520)
        def app():
            with style(radius=2.5):
                with style(inside={{panel: style(radius=2.5)}} if selector else {{}}):
                    panel()
    """, selector=selector)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'panel', 80, 60)
        assert fields.radius == 15.
        fields.radius = 16.
        host.frame()
        host.frame()
        assert popup_fields(host).radius == pytest.approx(16.)
        flush()
        assert 'with style(radius=2.5)' in path.read_text()
    finally:
        host.close()


def test_fractional_font_result_survives_the_bake(tmp_path, typeface):  # noqa: F811
    """The preview may use another atlas handle. The logical size must follow the edit."""
    path = tmp_path / 'size.py'
    app = scene(path, """
        from meltygui import gui, imgui, style

        @gui(width=720, height=540)
        def app():
            with style(font_size=lambda: 18.375):
                imgui.text("Hello")
    """)['app']
    _ = Source(path).tree
    host = typeface(app)
    host.settle()
    fields = inspect(host, 'app', 16, 10)
    for size in (20.625, 18.375):
        fields.font_size = size
        host.step()
        host.settle()
        fields = popup_fields(host)
        assert fields.font_size == pytest.approx(size)
    assert host.step() == []


def test_completed_call_releases_worker_locals():
    """A recording can keep the coefficient or its verified source. Scratch data must be collectible."""
    from meltygui.model.origin_model import Live, Recording

    class Scratch:
        pass

    refs = []

    def compute(x):
        scratch = Scratch()
        refs.append(weakref.ref(scratch))
        return x * 7.

    answer, segment = Recording().capture(compute, (3.,), (Live(3.),))
    gc.collect()
    assert answer == 21. and segment and refs[0]() is None
