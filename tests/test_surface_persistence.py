"""Native roots restore their saved size before their first frame."""
from types import SimpleNamespace

import pytest

from meltygui.core.conversion.load_save_v2 import dumps, loads
from meltygui.core.runtime.app_session import AppSession
from meltygui.core.windowing import surface as S


def native_creation_size(monkeypatch, state, name='Editor'):
    """Stop at the backend boundary, before allocating an OS window or GL context."""
    class Created(Exception):
        pass

    sizes = []

    def create(width, height, *args):
        sizes.append((width, height))
        raise Created

    monkeypatch.setattr(S, '_capture_defaults', lambda: None)
    monkeypatch.setattr(S, '_unique_title', lambda name: name)
    monkeypatch.setattr(S.titlebar, 'wants_os_decoration', lambda: True)
    monkeypatch.setattr(S.titlebar, 'wants_transparent_framebuffer', lambda: False)
    monkeypatch.setattr(S.glfw_utils, 'apply_opengl_context_hints', lambda: None)
    for name in ('default_window_hints', 'window_hint', 'window_hint_string'):
        monkeypatch.setattr(S.glfw, name, lambda *args: None)
    monkeypatch.setattr(S.glfw, 'create_window', create)
    with pytest.raises(Created):
        S.Surface(name, lambda surface: None, width=1280, height=800, state=state)
    return sizes[0]


def test_restart_restores_the_saved_size():
    session = AppSession()
    S.root_surface_state(session, 'app.editor').size = (1410, 1207)
    restored = loads(dumps(session), run_on_load=False)
    state = S.root_surface_state(restored, 'app.editor')
    assert state.size == (1410, 1207)
    # The root function is the geometry owner: asking again is the same state.
    assert S.root_surface_state(restored, 'app.editor') is state


def test_restored_size_creates_the_native_window(monkeypatch):
    session = AppSession()
    S.root_surface_state(session, 'app.editor').size = (1410, 1207)
    restored = loads(dumps(session), run_on_load=False)
    state = S.root_surface_state(restored, 'app.editor')
    assert native_creation_size(monkeypatch, state) == (1410, 1207)


def test_title_change_keeps_the_native_geometry_owner(monkeypatch):
    # The OS title is the decorator's name; the saved geometry is keyed by the root function.
    session = AppSession()
    state = S.root_surface_state(session, 'app.editor')
    state.size = (1410, 1207)
    assert native_creation_size(monkeypatch, state) == (1410, 1207)
    renamed = S.root_surface_state(session, 'app.editor')
    assert renamed is state
    assert native_creation_size(monkeypatch, renamed, name='file.py') == (1410, 1207)


def test_new_window_uses_decorator_size(monkeypatch):
    state = S.root_surface_state(AppSession(), 'app.editor')
    assert native_creation_size(monkeypatch, state) == (1280, 800)


@pytest.mark.parametrize('inset', [0, 24])
def test_observed_size_persists_without_retina_pixels_or_shadow_growth(monkeypatch, inset):
    state = S.SurfaceState()
    surface = object.__new__(S.Surface)
    surface.state, surface.window, surface.chrome = state, object(), bool(inset)
    size = (1410 + 2 * inset, 1207 + 2 * inset)
    monkeypatch.setattr(S.glfw, 'get_window_size', lambda window: size)
    monkeypatch.setattr(S.glfw, 'get_framebuffer_size', lambda window: (size[0] * 2, size[1] * 2))
    monkeypatch.setattr(S.titlebar, 'window_inset', lambda: inset)
    surface.remember_size()
    restored = loads(dumps(state), run_on_load=False)
    assert native_creation_size(monkeypatch, restored) == (1410, 1207)
    size = (0, 0)  # minimized/unmapped windows cannot erase the saved size
    surface.remember_size()
    assert state.size == (1410, 1207)


def test_surface_without_saved_state_remembers_nothing():
    # A surface opened before this code was hotswapped may have no SurfaceState.
    S.Surface.remember_size(SimpleNamespace(state=None))
