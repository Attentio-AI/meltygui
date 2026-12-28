"""Run on a reserved desktop: the Rust raster with Melty's colour pipeline.

`TextureCache.melty_colors` makes the replay decode packed vertex colours
(hdr_color.pack_color) into linear light on half-float targets, as the host
draw-list renderer does. Without it the bytes are read as plain RGBA8.
"""
import numpy as np
import pytest
from OpenGL import GL as gl
import meltygui_imgui as imgui
from conftest import _ensure_gl_context
from meltygui import hdr_color
from meltygui.core.rendering.retained_gui_prototype import RetainedGui

# Lever: half-float targets and one 7-bit alpha step bound the comparison.
TOLERANCE = 0.02


@pytest.fixture
def gl_context(monkeypatch):
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()


def linear_pixels(texture, width, height):
    previous = int(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D))
    gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
    try:
        data = gl.glGetTexImage(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA, gl.GL_FLOAT)
        return np.flipud(np.frombuffer(data, dtype=np.float32).reshape(height, width, 4))
    finally:
        gl.glBindTexture(gl.GL_TEXTURE_2D, previous)


def melty_cache():
    cache = RetainedGui(calibration=False)
    cache.melty_colors()
    return cache


def test_hdr_targets_and_replay_use_their_actual_storage(gl_context):
    from meltygui.core.rendering._gui_native import TextureCache

    size = 32
    storage = size * size * 8
    cache = RetainedGui(calibration=False)
    cache.gpu = TextureCache(budget=2 * storage)
    cache.melty_colors()
    try:
        gpu = cache.gpu
        gpu.target(1, size, size)
        gpu.begin_packet(1)
        gpu.render_many([(1, (1., 0., 0., 1.))])
        assert gpu.stats()[2] == storage
        assert gpu.scratch_stats()[1] == storage
        with pytest.raises(RuntimeError, match='budget'):
            gpu.target(2, 1, 1)
        gpu.target(1, size // 2, size)
        assert gpu.stats()[2] == storage // 2
    finally:
        cache.close()


def test_packed_colors_decode_to_linear_light(gl_context):
    cache, ids = melty_cache(), {}
    opaque, translucent, bright = (0.5, 0.25, 1.0), (0.8, 0.4, 0.2), hdr_color.white(2.0)[:3]

    @cache.gui(width=60, height=20)
    def swatches():
        ids['node'] = cache.current
        draw_list = imgui.get_window_draw_list()
        draw_list.add_rect_filled(0, 0, 20, 20, (*opaque, 1.0))
        draw_list.add_rect_filled(20, 0, 40, 20, (*translucent, 0.5))
        draw_list.add_rect_filled(40, 0, 60, 20, (*bright, 1.0))
    try:
        swatches()
        image = linear_pixels(cache.gpu.texture(ids['node']), 60, 20)
        expected = [hdr_color.srgb_to_linear(channel) for channel in opaque]
        np.testing.assert_allclose(image[10, 10], [*expected, 1.0], atol=TOLERANCE)
        # Straight alpha after the resolve: the colour is not darkened by its coverage.
        expected = [hdr_color.srgb_to_linear(channel) for channel in translucent]
        np.testing.assert_allclose(image[10, 30], [*expected, 0.5], atol=TOLERANCE)
        # Above reference white: the half-float target keeps it.
        expected = [hdr_color.srgb_to_linear(channel) for channel in bright]
        assert expected[0] > 1.5
        np.testing.assert_allclose(image[10, 50, :3], expected, rtol=0.05)
    finally:
        cache.close()


def test_rec2020_colors_and_tints_keep_their_gamut(gl_context):
    """A colour at the edge of Rec. 2020, as a vertex colour and as a view's tint, reaches the
    target with the light it stands for: far outside sRGB (negative channels), nothing clipped."""
    cache, ids = melty_cache(), {}
    green = hdr_color.extended_from_wide_hsv(1.0 / 3.0, 1.0, 1.0)          # Rec. 2020 green
    red = hdr_color.extended_from_wide_hsv(0.0, 1.0, 1.0, 2.0)             # Rec. 2020 red, twice white

    @cache.gui(width=40, height=20, tint=red)
    def swatch():
        ids['node'] = cache.current
        imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (*green, 1.0))
    try:
        swatch()
        image = linear_pixels(cache.gpu.texture(ids['node']), 40, 20)
        expected = hdr_color.linear_bt2020_to_srgb((0.0, 1.0, 0.0))
        assert expected[0] < -0.5
        np.testing.assert_allclose(image[10, 10, :3], expected, atol=TOLERANCE)
        expected = hdr_color.linear_bt2020_to_srgb((2.0, 0.0, 0.0))
        assert expected[1] < -0.2
        np.testing.assert_allclose(image[10, 30, :3], expected, rtol=0.02, atol=TOLERANCE)
    finally:
        cache.close()


def test_plain_colors_stay_the_default(gl_context):
    cache, ids = RetainedGui(calibration=False), {}

    @cache.gui(width=20, height=20)
    def swatch():
        ids['node'] = cache.current
        imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, 0xFF4080C0)
    try:
        swatch()
        image = linear_pixels(cache.gpu.texture(ids['node']), 20, 20)
        np.testing.assert_allclose(image[10, 10], [0xC0 / 255, 0x80 / 255, 0x40 / 255, 1.0], atol=0.004)
    finally:
        cache.close()


def test_view_tints_are_srgb_colors_in_the_linear_target(gl_context):
    cache, ids = melty_cache(), {}
    opaque, translucent = (0.10, 0.16, 0.24, 1.0), (0.8, 0.4, 0.2, 0.5)

    @cache.gui(width=20, height=20, tint=opaque)
    def solid():
        ids['solid'] = cache.current

    @cache.gui(width=20, height=20, tint=translucent)
    def veil():
        ids['veil'] = cache.current
    try:
        solid()
        veil()
        image = linear_pixels(cache.gpu.texture(ids['solid']), 20, 20)
        expected = [hdr_color.srgb_to_linear(channel) for channel in opaque[:3]]
        np.testing.assert_allclose(image[10, 10], [*expected, 1.0], atol=TOLERANCE)
        image = linear_pixels(cache.gpu.texture(ids['veil']), 20, 20)
        expected = [hdr_color.srgb_to_linear(channel) for channel in translucent[:3]]
        np.testing.assert_allclose(image[10, 10], [*expected, 0.5], atol=TOLERANCE)
    finally:
        cache.close()


@pytest.fixture
def lcd_atlas(gl_context):
    """The context's atlas holds a font as MeltyGUI bakes one, three texels a pixel across, where
    the LCD shader takes its stripes; ImGui's default font is one texel a pixel, which draws grey.
    The default comes back after."""
    from pathlib import Path
    import meltygui
    window, impl = _ensure_gl_context()
    font = Path(meltygui.__file__).parent / 'resources' / 'dejavu' / 'DejaVuSans.ttf'
    baked = imgui.FontAtlas()
    baked.bake([(font.read_bytes(), 16.0, None, False, 3, True, 0.0, 0.0, False)], ((0, 3),), 16384)
    io = imgui.get_io()
    io.fonts.adopt(baked)
    impl.refresh_font_texture()
    try:
        yield
    finally:
        io.fonts.adopt(baked)
        impl.refresh_font_texture()
        baked.release()


def glyph_pixels(monkeypatch, layout, tint=(0., 0., 0., 1.)):
    """White text in a view, rasterized under Toggles.Fonts.subpixel = layout."""
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Fonts, 'subpixel', layout)
    cache, ids = melty_cache(), {}

    @cache.gui(width=80, height=24, tint=tint)
    def label():
        ids['node'] = cache.current
        imgui.get_window_draw_list().add_text(3, 3, (1., 1., 1., 1.), 'milk WAVE')
    try:
        label()
        return linear_pixels(cache.gpu.texture(ids['node']), 80, 24).copy()
    finally:
        cache.close()


def test_a_font_one_texel_a_pixel_across_draws_grey(gl_context, monkeypatch):
    # Found 12-10: a scrub filled the atlas past its 3x rungs and the bake fell to 1x, where the
    # stripes, a texel either side, took the pixels either side and smeared each stem in colour.
    rgb = glyph_pixels(monkeypatch, 'rgb')
    assert rgb[..., 1].max() > 0.5
    np.testing.assert_allclose(rgb[..., 0], rgb[..., 2], atol=1e-3)


def test_glyphs_take_per_stripe_coverage(gl_context, lcd_atlas, monkeypatch):
    gray, rgb, bgr = (glyph_pixels(monkeypatch, layout) for layout in ('off', 'rgb', 'bgr'))
    # Grayscale: one coverage for all three channels.
    assert gray[..., 0].max() > 0.5
    np.testing.assert_allclose(gray[..., 0], gray[..., 2], atol=1e-3)
    np.testing.assert_allclose(gray[..., 3], 1.0, atol=1e-3)
    # Stripes: red and blue sample the neighbouring atlas texels, green the grayscale one.
    assert np.abs(rgb[..., 0] - rgb[..., 2]).max() > 0.1
    np.testing.assert_allclose(rgb[..., 1], gray[..., 1], atol=1e-3)
    # BGR is the same coverage with the outer stripes swapped.
    np.testing.assert_allclose(bgr[..., 0], rgb[..., 2], atol=1e-3)
    np.testing.assert_allclose(bgr[..., 2], rgb[..., 0], atol=1e-3)


def test_stripes_survive_a_transparent_raster(gl_context, lcd_atlas, monkeypatch):
    image = glyph_pixels(monkeypatch, 'rgb', tint=(0., 0., 0., 0.))
    alpha = image[..., 3:4]
    premultiplied = image[..., :3] * alpha
    # Alpha is the mean stripe coverage, so colour times alpha gives back each stripe's own.
    assert np.abs(premultiplied[..., 0] - premultiplied[..., 2]).max() > 0.1
    np.testing.assert_allclose(premultiplied.mean(axis=2), alpha[..., 0], atol=TOLERANCE)
