"""Native settings keep their controls without querying unrelated OS chrome."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from meltygui import imgui
from meltygui.core.melty import Melty
from meltygui.core.runtime.toggles import Toggles
from meltygui.core.windowing import glfw_utils, gui_titlebar, titlebar




@pytest.mark.parametrize('platform', ['darwin', 'win32'])
def test_native_decoration_policy_needs_no_per_frame_platform_or_attribute_queries(monkeypatch, platform):
    monkeypatch.setattr(titlebar, 'sys', SimpleNamespace(platform=platform))
    monkeypatch.setattr(Toggles.Melty, 'enhanced_titlebar', True)
    wayland, get_attribute, set_attribute = Mock(), Mock(), Mock()
    monkeypatch.setattr(titlebar, '_on_wayland', wayland)
    monkeypatch.setattr(titlebar.glfw, 'get_window_attrib', get_attribute)
    monkeypatch.setattr(titlebar.glfw, 'set_window_attrib', set_attribute)

    assert not titlebar.backend_supported()
    assert not titlebar.titlebar_enabled()
    assert titlebar.wants_os_decoration()
    assert not titlebar.sync_decoration(object())
    wayland.assert_not_called()
    get_attribute.assert_not_called()
    set_attribute.assert_not_called()


@pytest.mark.parametrize('wayland,native_frame', [(False, False), (True, False), (True, True)])
@pytest.mark.parametrize('enhanced', [False, True])
@pytest.mark.parametrize('show_frame', [False, True])
def test_linux_decoration_still_tracks_live_settings(monkeypatch, wayland, native_frame, enhanced, show_frame):
    monkeypatch.setattr(titlebar, 'sys', SimpleNamespace(platform='linux'))
    monkeypatch.setattr(titlebar, '_on_wayland', lambda: wayland)
    monkeypatch.setattr(glfw_utils, 'wayland_native_frame_active', lambda: native_frame)
    monkeypatch.setattr(Toggles.Melty, 'enhanced_titlebar', enhanced)
    monkeypatch.setattr(Toggles.Melty, 'wayland_show_frame', show_frame)
    custom = native_frame if wayland else enhanced
    decorated = (show_frame if native_frame else True) if wayland else not enhanced
    get_attribute = Mock(side_effect=[not decorated, decorated])
    set_attribute = Mock()
    monkeypatch.setattr(titlebar.glfw, 'get_window_attrib', get_attribute)
    monkeypatch.setattr(titlebar.glfw, 'set_window_attrib', set_attribute)
    window = object()

    assert titlebar.backend_supported() == (not wayland or native_frame)
    assert titlebar.wants_os_decoration() == decorated
    assert titlebar.sync_decoration(window) == custom
    assert titlebar.sync_decoration(window) == custom
    assert get_attribute.call_count == 2
    set_attribute.assert_called_once_with(window, titlebar.glfw.DECORATED,
                                          titlebar.glfw.TRUE if decorated else titlebar.glfw.FALSE)


@pytest.mark.parametrize('kinds', [((), ('settings',)), (('close',), ()), ((), ('minimize',))])
def test_layout_without_maximize_does_not_read_native_maximized_state(monkeypatch, kinds):
    monkeypatch.setattr(titlebar, 'controls_enabled', lambda: True)
    monkeypatch.setattr(titlebar, 'control_kinds', lambda: kinds)
    maximized = Mock()
    monkeypatch.setattr(titlebar, '_maximized', maximized)
    imgui.new_frame()

    buttons = titlebar._button_layout(800)
    assert [button[0] for button in buttons] == list(kinds[0] + kinds[1])
    maximized.assert_not_called()


def test_maximize_control_uses_live_restore_glyph(monkeypatch):
    monkeypatch.setattr(titlebar, 'controls_enabled', lambda: True)
    monkeypatch.setattr(titlebar, 'control_kinds', lambda: ((), ('maximize',)))
    maximized = Mock(side_effect=[False, True])
    monkeypatch.setattr(titlebar, '_maximized', maximized)
    imgui.new_frame()

    assert titlebar._button_layout(800)[0][1] == titlebar._ICON_MAXIMIZE
    assert titlebar._button_layout(800)[0][1] == titlebar._ICON_RESTORE
    assert maximized.call_count == 2




@pytest.mark.parametrize('width', [320, 390, 867])
def test_presentation_latency_stays_inside_fps_pill_with_stable_fields(monkeypatch, width):
    monkeypatch.setattr(titlebar, 'settings_available', lambda: False)
    monkeypatch.setattr(Melty, 'font_mgr', None)
    imgui.get_io().display_size = (width, 600)
    imgui.new_frame()
    bar, counter = gui_titlebar.Bar(), SimpleNamespace(fps=118.0, frame_ms=12.0)
    geometry = []
    fps_positions = []
    window = SimpleNamespace()
    monkeypatch.setattr(Melty, 'glfw_window', window)
    for latency, missed in ((-1, False), (8.1, True), (8.1, False), (999.9, False)):
        window.presentation_missed = missed
        overlay = Mock()
        monkeypatch.setattr(gui_titlebar.window_api, 'presentation_latency_ms', lambda: latency)
        gui_titlebar.paint_fps(bar, overlay, width, counter)
        left, top, right, bottom, *_ = overlay.add_rect_filled.call_args.args
        assert 0 <= left < right <= width
        geometry.append((left, top, right, bottom))
        fps_positions.append(overlay.add_text.call_args_list[0].args[:2])
        *fields, present = overlay.add_text.call_args_list
        assert present.args[-1].startswith('Present ')
        normal = (*titlebar.FPS_TEXT_COLOR, 1.)
        assert all(field.args[2] == normal for field in fields)
        ink = present.args[2]
        if missed:
            assert ink[0] > 3 * max(ink[1:3])
        else:
            assert ink == normal
    assert len(set(geometry)) == 1
    assert len(set(fps_positions)) == 1
