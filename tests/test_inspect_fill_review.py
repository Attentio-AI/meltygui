"""Compare a live Inspect drag with its saved Python and the pixels after reopening."""
from runpy import run_path

import pytest
from editor_host import Host
from test_derivatives_plan import scene
from test_gui_melty_colors import linear_pixels
from test_inspect_fill import open_color
from test_origin_paths import inspect, nodes

from meltygui import Source, hdr_color
from meltygui.core.runtime.toggles import Toggles
from meltygui.model.source_file_model import flush
from meltygui.view.common import color_picker_view as picker


def _drawn(host):
    root, = nodes(host.cache, 'app')
    texture, width, height = host.cache.gpu.image(root)
    return tuple(float(c) for c in linear_pixels(texture, width, height)[45, 45, :3])


def _launch(path, rule):
    scope = scene(path, f"""
        from meltygui import gui, imgui, style

        def adjust(parent, delta):
            return parent + delta * .5

        def scale(parent, delta, amount):
            return parent + delta * amount

        @gui(width=790, height=640, tint=(0., 0., 0., 1.))
        def app():
            draw = imgui.get_window_draw_list()
            with style(background={rule}):
                draw.add_rect_filled(0, 0, 160, 100, (.4, .4, .4))
    """)
    _ = Source(path).tree
    return Host(scope['app'])


def _reopen(tmp_path, label, text):
    path = tmp_path / (label + '.py')
    path.write_text(text)
    host = Host(run_path(str(path))['app'])
    try:
        host.frame()
        host.frame()
        return _drawn(host)
    finally:
        host.close()


@pytest.mark.parametrize('rule', [
    pytest.param('lambda parent, delta: adjust(parent, delta)', id='gain-in-helper'),
    pytest.param('lambda parent, delta: scale(parent, delta, .5)', id='gain-at-call'),
    pytest.param('.1', id='gray-offset'),
])
def test_real_drag_returns_to_start_after_reload(tmp_path, monkeypatch, rule):
    """Any reachable color change is fine, regardless of literal formatting or sensitivity."""
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    path = tmp_path / 'app.py'
    host = _launch(path, rule)
    snapshots = {}
    pixels = {}
    try:
        inspect(host, 'app', 33, 50)
        cache = host.cache
        popup = open_color(host, 'background')
        red = min((n for n in nodes(cache, 'draw_float') if cache.graph.parent(n) == popup),
                  key=lambda n: cache.position(n)[1])
        key = cache.uniques[red]
        start = _drawn(host)
        lost = []
        x, y = cache.position(red)
        for label, dx, down in [('press', 0, True), ('move', 36, True),
                                ('back', 0, True), ('release', 0, False)]:
            if not any(cache.uniques[n] == key for n in nodes(cache, 'draw_float')):
                lost.append(label)
            host.frame((x + 19 + dx, y + 8), down)
            host.frame()
            host.frame()
            flush()
            snapshots[label] = path.read_text()
            pixels[label] = _drawn(host)
    finally:
        host.close()
    reloaded = {k: _reopen(tmp_path, k, snapshots[k]) for k in ('move', 'release')}
    assert pixels['move'] == pytest.approx(reloaded['move'], abs=.006)
    assert pixels['move'][0] > start[0] + .002
    for color in [pixels['back'], pixels['release'], reloaded['release']]:
        assert color == pytest.approx(start, abs=.006)
    assert not lost, lost


def _signed(rgb):
    linear = tuple(hdr_color.srgb_to_linear(c) for c in rgb[:3])
    return tuple(hdr_color.linear_to_srgb(c) for c in hdr_color.linear_srgb_to_bt2020(linear))


@pytest.mark.parametrize('signed', [(-.4555468, -1.2918455, .1951091), (-.27, .13, .45)])
def test_press_within_marker_preserves_negative_channels(tmp_path, signed):
    """Allow small pixel displacements. Returning across the gamut edge must recover the hue."""
    path = tmp_path / 'ink.py'
    host = _launch(path, f'lambda: {signed}')
    try:
        fields = inspect(host, 'app', 33, 50)
        before = _signed(fields.background)
        cache = host.cache
        popup = cache.focus.stack[-1].node
        open_color(host, 'background')
        area, = nodes(cache, 'field')
        x, y = cache.position(area)
        width, height = cache.graph.rect(area)[2:]
        room = picker.scale(picker.PEAK)
        hue, spot = picker.hdr_locate(fields.background, 0.)
        bar, = nodes(cache, 'bar')
        mx, my = picker.hdr_mark(spot, room)
        aim = (x + min(width - .5, width * mx / picker.ACROSS),
               y + height * my / (room.band + room.square))
        # Finish the return in the same frame as the button release.
        for dx, dy, down in [(0, 0, True), (-67, -27, True), (-135, -59, True), (-67, -27, True), (0, 0, False)]:
            host.frame((aim[0] + dx, aim[1] + dy), down)
            host.frame()
            host.frame()
            flush()
            assert cache.invocations[bar][0] == pytest.approx(hue, abs=.002)
            after = _signed(cache.invocations[popup][0].background)
            if dx:
                assert after != pytest.approx(before, abs=.02)
            else:
                assert after == pytest.approx(before, abs=.02)
    finally:
        host.close()
