from types import SimpleNamespace

import pytest

from meltygui.core.melty import Melty
from meltygui.core.windowing import glfw_utils
from meltygui.core.windowing.surface import Surface


@pytest.mark.parametrize('fails', [False, True])
def test_surface_announces_entire_frame_and_clears_after_error(monkeypatch, fails):
    old_scope = object()
    monkeypatch.setattr(Melty, '_frame_draw_start', 0.0)
    monkeypatch.setattr(glfw_utils, 'render_scope', old_scope)
    seen = []
    def draw():
        seen.append(Melty._frame_draw_start)
        assert glfw_utils.render_scope is surface
        if fails:
            raise RuntimeError('frame failed')
    surface = SimpleNamespace(_frame=draw, window=None)
    if fails:
        with pytest.raises(RuntimeError, match='frame failed'):
            Surface.frame(surface)
    else:
        Surface.frame(surface)
    assert seen[0] > 0
    assert Melty._frame_draw_start == 0.0
    assert glfw_utils.render_scope is old_scope
