"""Retina font atlases keep native pixels and stable point-sized layout."""
import ctypes
import struct

import pytest

from meltygui import imgui
from meltygui.core.styling import fonts


@pytest.fixture
def font_context():
    previous = imgui.get_current_context()
    context = imgui.create_context()
    imgui.set_current_context(context)
    io = imgui.get_io()
    io.display_size, io.delta_time = (300, 200), 1 / 60
    try:
        yield io
    finally:
        imgui.destroy_context(context)
        imgui.set_current_context(previous)


def glyph_metrics(manager):
    io = imgui.get_io()
    width, height, _ = io.fonts.get_tex_data_as_rgba32()
    imgui.new_frame()
    imgui.push_font(manager.get(fonts.Font.DEJAVU_SANS_18))
    point_size = imgui.get_font_size()
    draw_list = imgui.get_background_draw_list()
    draw_list.add_text(20, 20, 0xffffffff, 'H')
    imgui.pop_font()
    imgui.render()
    data = ctypes.string_at(draw_list.vtx_buffer_data, 4 * imgui.VERTEX_SIZE)
    left, top, u0, v0 = struct.unpack_from('ffff', data)
    right, bottom, u1, v1 = struct.unpack_from('ffff', data, 2 * imgui.VERTEX_SIZE)
    return point_size, (right - left, bottom - top), ((u1 - u0) * width, (v1 - v0) * height)


@pytest.mark.parametrize('density', [1., 1.5, 2.])
def test_font_texels_follow_backing_density_without_enlarging_layout(font_context, density):
    manager = fonts.FontManager(font_context, pixel_scale=density)
    manager.prewarm()
    point_size, quad, texels = glyph_metrics(manager)
    assert point_size == pytest.approx(18)
    assert texels[1] / quad[1] == pytest.approx(density, abs=.001)
    assert texels[0] / quad[0] == pytest.approx(3 * density, abs=.001)


@pytest.mark.parametrize('density', [1., 1.5, 2.])
def test_fractional_text_stays_on_the_lcd_grid_before_and_after_baking(font_context, density):
    """Ink can change on settlement. Origins stay on stripes and rows without rounding each advance."""
    io = font_context
    io.display_fb_scale = (density, density)
    manager = fonts.FontManager(io, pixel_scale=density)
    manager.expect(['JETBRAINS_MONO_14'])
    manager.prewarm()
    family = fonts._FAMILY_OF[fonts.Font.JETBRAINS_MONO_14]

    def line():
        font = manager.sized(family, 14.375, 400.)
        imgui.new_frame()
        imgui.push_font(font)
        width = imgui.calc_text_size('H' * 16).x
        draw = imgui.get_background_draw_list()
        draw.add_text(3.2, 4.7, 0xffffffff, 'H' * 17 + '\nH')
        imgui.pop_font()
        imgui.render()
        assert draw.vtx_buffer_size == 4 * 18
        data = ctypes.string_at(draw.vtx_buffer_data, draw.vtx_buffer_size * imgui.VERTEX_SIZE)
        left = [struct.unpack_from('ff', data, i * 4 * imgui.VERTEX_SIZE) for i in range(18)]
        for x, y in left:
            assert x * density * 3 == pytest.approx(round(x * density * 3), abs=.001)
            assert y * density == pytest.approx(round(y * density), abs=.001)
        assert abs(left[16][0] - left[0][0] - width) * density <= .334
        return width

    preview = line()
    manager.dispatch()
    assert manager._baking.done.wait(3) and manager.flush_pending()
    assert line() == pytest.approx(preview)


def test_backing_density_rebuilds_only_when_it_changes(font_context):
    manager = fonts.FontManager(font_context)
    manager.prewarm()
    original_size, _, original_texels = glyph_metrics(manager)
    assert manager.rebuild(1, pixel_scale=2)
    size, _, texels = glyph_metrics(manager)
    assert size == original_size
    assert texels[1] > original_texels[1] * 1.5
    assert not manager.rebuild(1, pixel_scale=2)
    assert font_context.font_global_scale == .5        # point layout over the physical atlas


def test_macos_uses_cocoa_points_for_automatic_ui_size(monkeypatch):
    monkeypatch.setattr(fonts.sys, 'platform', 'darwin')
    assert fonts.detect_auto_scale() == 1


def test_atlas_stays_within_the_texture_limit(font_context):
    # Every font at a 2x display and 1.5 UI scale overflowed imgui's 4096 wide atlas.
    manager = fonts.FontManager(font_context, 1.5, 2.)
    manager._loaded |= set(fonts.Font)
    manager.prewarm()
    width, height, _ = font_context.fonts.get_tex_data_as_alpha8()
    assert max(width, height) <= manager.max_texture
    assert manager.get(fonts.Font.JETBRAINS_MONO_50) is not None
