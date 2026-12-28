"""Fractional positions survive ImGui text and item layout."""
import ctypes

import meltygui_imgui as imgui
import numpy as np
import pytest


def test_layout_keeps_fractional_origins_while_text_snaps_to_pixels():
    previous = imgui.get_current_context()
    context = imgui.create_context()
    imgui.set_current_context(context)
    io = imgui.get_io()
    io.ini_file_name = None
    io.display_size = (300, 200)
    io.display_fb_scale = (1, 1)
    io.fonts.get_tex_data_as_rgba32()
    def frame(offset):
        imgui.new_frame()
        imgui.set_next_window_position(0, 0)
        imgui.set_next_window_size(300, 200)
        imgui.begin('fractional', flags=imgui.WINDOW_NO_TITLE_BAR | imgui.WINDOW_NO_SAVED_SETTINGS)
        imgui.set_cursor_screen_pos((40.125 + offset, 50.25 + offset))
        dl = imgui.get_window_draw_list()
        start = dl.vtx_buffer_size
        imgui.text('retina text')
        cursor = tuple(imgui.get_cursor_screen_pos())
        vertices = np.frombuffer(ctypes.string_at(dl.vtx_buffer_data, dl.vtx_buffer_size * imgui.VERTEX_SIZE),
                                dtype=np.dtype([('pos', '2f4'), ('uv', '2f4'), ('color', 'u4')]))['pos'][start:].copy()
        imgui.end()
        imgui.render()
        return vertices, cursor
    try:
        frame(0)  # initialize the window
        a, ca = frame(0)
        b, cb = frame(.125)
        assert len(a) > 0
        # Desktop aligns glyphs to framebuffer pixels without rounding layout.
        np.testing.assert_allclose(b - a, 0, atol=1e-5)
        assert cb[1] - ca[1] == pytest.approx(.125)
    finally:
        imgui.destroy_context(context)
        imgui.set_current_context(previous)
