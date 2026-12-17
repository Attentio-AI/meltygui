"""Unsupported native adjustment leaves real window bounds as fixed walls (the divider side:
test_native_collision_surface.py)."""
import pytest

from meltygui.core.windowing import geometry_feed, os_frame, titlebar as tb, wayland_move
from test_os_frame import hand, studio  # noqa: F401 (fixtures)


@pytest.mark.parametrize('platform,wayland,feed,offset,floating,expected', [
    ('darwin', False, None, False, True, False),
    ('linux', False, None, False, True, True),
    ('linux', True, None, True, True, False),
    ('linux', True, 'gnome', False, True, False),
    ('linux', True, 'gnome', True, True, True),
    ('linux', True, 'hyprland', False, True, True),
    ('linux', True, 'hyprland', True, False, False),
])
def test_native_adjustment_requires_a_supported_control_path(
        monkeypatch, platform, wayland, feed, offset, floating, expected):
    monkeypatch.setattr(tb.sys, 'platform', platform)
    monkeypatch.setattr(tb, '_on_wayland', lambda: wayland)
    monkeypatch.setitem(tb.glfw.__dict__, 'get_platform',
                        lambda: tb.glfw.PLATFORM_WAYLAND if wayland else tb.glfw.PLATFORM_X11)
    monkeypatch.setitem(tb.glfw.__dict__, 'get_window_attrib', lambda w, attr: attr == tb.glfw.RESIZABLE)
    monkeypatch.setattr(tb, '_fullscreen', lambda w: False)
    monkeypatch.setattr(geometry_feed, 'backend', lambda: feed)
    monkeypatch.setattr(geometry_feed, 'ensure_started', lambda: None)
    monkeypatch.setitem(geometry_feed._STATE, 'available', True)
    monkeypatch.setattr(geometry_feed, '_current_frame', lambda: {
        'address': '0x123', 'floating': floating, 'fullscreen': False, 'maximized': False})
    monkeypatch.setattr(wayland_move, 'offset_available', lambda: offset)
    assert tb.can_adjust_window_edges(object()) is expected


def test_a_readable_position_is_not_permission_to_adjust_the_frame(monkeypatch):
    monkeypatch.setattr(tb, '_studio_window', lambda: object())
    monkeypatch.setattr(tb, 'can_adjust_window_edges', lambda w: False)
    monkeypatch.setattr(tb, '_on_wayland', lambda: False)
    monkeypatch.setitem(tb.glfw.__dict__, 'get_window_pos', lambda w: (200, 100))
    monkeypatch.setitem(tb.glfw.__dict__, 'get_window_size', lambda w: (800, 600))
    monkeypatch.setattr(tb, '_workarea_for', lambda w: (0, 0, 1920, 1080))
    assert os_frame._observe() is None


@pytest.mark.parametrize('axis', ['x', 'y'])
@pytest.mark.parametrize('index', [0, 1])
def test_native_background_drag_cannot_move_fixed_walls(studio, hand, axis, index):
    studio.mode = None
    studio.frame()
    before = tuple(e[axis] for e in os_frame.edges(axis))
    for _ in range(4):
        os_frame.queue_drag(axis, index, -100. if index == 0 else 100.)
        studio.frame()
        assert tuple(e[axis] for e in os_frame.edges(axis)) == before
        assert studio.requests == []
        assert os_frame._STATE['unapplied'] == [0., 0.]


@pytest.mark.parametrize('collision', [True, False])
def test_lost_capability_cancels_collision_requests_but_allows_explicit_sizes(
        studio, monkeypatch, collision):
    native = object()
    monkeypatch.setattr(tb, 'can_adjust_window_edges', lambda w: False)
    monkeypatch.setattr(wayland_move, 'clear_surface_offset', lambda: None)
    monkeypatch.setattr(wayland_move, 'set_surface_offset', lambda *args: pytest.fail('unsupported move'))
    monkeypatch.setattr(geometry_feed, 'backend', lambda: None)
    monkeypatch.setattr(tb, '_on_hyprland', lambda: False)
    monkeypatch.setattr(tb, '_pending_surface_size', (900, 700))
    monkeypatch.setattr(tb, '_pending_surface_offset', (-80, -40) if collision else None)
    monkeypatch.setitem(os_frame._STATE, 'pending_surface_collision', collision)
    monkeypatch.setattr(tb, '_pending_surface_fit', False)
    os_frame._STATE['unapplied'] = [-80., -40.]
    sizes = []
    monkeypatch.setattr(tb, 'set_surface_size', lambda w, *args, **kw: sizes.append(args))
    tb.apply_pending_surface_size(native)
    assert sizes == ([] if collision else [(900, 700)])
    assert os_frame.mode() == 'walls'
    assert os_frame._STATE['unapplied'] == [0., 0.]
    assert tb._pending_surface_size is None
