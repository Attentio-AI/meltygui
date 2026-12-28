"""Mask passes run only when their geometry changed."""
from unittest.mock import Mock
import pytest
from meltygui.core.cache import tile_cache
from meltygui.core.melty import Melty
from meltygui.core.runtime.toggles import Toggles


@pytest.mark.parametrize('change', [None, 'shadow', 'window'])
def test_mask_passes_only_run_when_geometry_changes(monkeypatch, change):
    from types import SimpleNamespace
    cache = tile_cache.TileCacheMasked()
    cache._ensure_glow_state()
    cache._full_mask_fbo = 7
    cache._full_mask_tex = 8
    cache._fb_size = (100, 100)
    cache._get_draw_xform = lambda: (0, 0, 1, 1, 100, 100)
    cache._ensure_programs = Mock()
    cache._build_window_mask = Mock()
    cache._shadow_rects.append((0, 0, 20, 20, 1, (2, 2, 2, 2), 5.0, 0.0, None, None, 0.0))
    fake_gl = Mock()
    for name in dir(tile_cache.gl):
        if name.startswith('GL_'):
            setattr(fake_gl, name, getattr(tile_cache.gl, name))
    monkeypatch.setattr(tile_cache, 'gl', fake_gl)
    saved_state = Mock()
    monkeypatch.setattr(tile_cache, '_GLState', lambda: saved_state)
    monkeypatch.setattr(tile_cache.imgui, 'is_mouse_down', lambda _: False)
    window = SimpleNamespace(abs_left=0., abs_top=0., width=50., height=30., closed=False)
    monkeypatch.setattr(Melty, 'paint_ordered_ds', [window], raising=False)
    monkeypatch.setattr(Toggles.Melty, 'mask_rebuild_on_change', True)
    _, cache._mask_sig_prev = cache._mask_rebuild(100, 100, 0, 0, 1, 1)
    if change == 'shadow':
        cache._shadow_rects[0] = (1, *cache._shadow_rects[0][1:])
    elif change == 'window':
        window.abs_left += 1
    if change:
        class DisplayMaskReached(Exception):
            pass
        def stamp(*args, **kwargs):
            raise DisplayMaskReached
        cache._stamp_shadow_marks = stamp
        with pytest.raises(DisplayMaskReached):
            cache.finalize_captures((100, 100))
        cache._build_window_mask.assert_called_once()
    else:
        cache.finalize_captures((100, 100))
        cache._build_window_mask.assert_not_called()
        assert fake_gl.glClear.call_count == 0
    assert fake_gl.glBlitFramebuffer.call_count == 0
    assert fake_gl.glDrawArrays.call_count == 0
    saved_state.restore.assert_called_once()
    assert not cache._shadow_rects
