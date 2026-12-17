"""Native background resize must run even with OS-supplied decorations."""
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from meltygui.core.windowing import surface_frame


@pytest.mark.parametrize('chrome', [False, True])
def test_surface_polls_resize_before_solving_with_either_decoration(monkeypatch, chrome):
    calls = []
    fake_imgui = MagicMock()
    fake_imgui.get_io.return_value.display_size = (800, 600)
    monkeypatch.setattr(surface_frame, 'imgui', fake_imgui)
    monkeypatch.setattr(surface_frame, 'views', MagicMock())
    monkeypatch.setattr(surface_frame.Melty, 'begin_frame', lambda: None)
    monkeypatch.setattr(surface_frame.titlebar, 'titlebar_enabled', lambda: chrome)
    monkeypatch.setattr(surface_frame.os_frame, 'begin_frame', lambda: calls.append('begin'))
    monkeypatch.setattr(surface_frame.titlebar, 'poll_os_window_drag', lambda: calls.append('drag'))

    class Solved(Exception):
        pass

    def solve():
        calls.append('solve')
        raise Solved

    monkeypatch.setattr(surface_frame.os_frame, 'solve', solve)
    with pytest.raises(Solved):
        surface_frame.draw_surface_frame(SimpleNamespace(), transparent=chrome)
    assert calls == ['begin', 'drag', 'solve']


def test_surface_background_keeps_the_root_colour(monkeypatch):
    from meltygui.core.styling.style_core import ImGuiStyleManager
    canvas = MagicMock()
    monkeypatch.setattr(surface_frame, 'imgui', canvas)
    monkeypatch.setattr(surface_frame.Melty, 'style_manager', ImGuiStyleManager())
    surface = SimpleNamespace(tint=(0.11, 0.12, 0.14))
    _, ground = surface_frame.root_background(surface, 800, 600, 4)
    assert ground == pytest.approx((0.069441, 0.078700, 0.097217), abs=1e-6)
    canvas.get_window_draw_list().add_rect_filled.assert_called_once_with(
        0, 0, 800, 600, col=(*ground, 1.0), rounding=4)
