"""Scene storage follows the window without reallocating on every pixel."""
from types import SimpleNamespace

import numpy as np
import pytest

from meltygui.core.graphics import scene_target as scene
from meltygui.core.graphics import wayland_color
from meltygui.core.windowing.backends.native_wayland import Backend, NativeWindow


@pytest.fixture
def surface(monkeypatch):
    from conftest import _ensure_gl_context
    from OpenGL import GL

    _ensure_gl_context()
    viewport = GL.glGetIntegerv(GL.GL_VIEWPORT)
    backend = Backend()
    window = NativeWindow(backend, 800, 600, 'resize', {})
    window.surface, window.viewport, window.float = 1, 2, True
    window.requests = []
    backend.native = SimpleNamespace(request=lambda obj, op, *args, **kw:
                                     window.requests.append((obj, op, *(v.value for v in args))))
    backend.current.window = window
    backend.float_buffer = lambda w, tex, width, height: SimpleNamespace(busy=False, size=(width, height))
    backend.float_free = lambda record: None
    monkeypatch.setattr(scene, '_float_backend', lambda: backend)
    monkeypatch.setattr(wayland_color, 'applied', lambda: 'linear')
    monkeypatch.setattr(scene, '_STATE', {'fbo': 0, 'tex': None, 'rbo': None, 'size': (0, 0), 'active': False, 'gl': None})
    try:
        yield window
    finally:
        scene.shutdown()
        if scene._STATE['gl']:
            scene._STATE['gl'].release()
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, 0)
        GL.glViewport(*viewport)
        backend.terminate()


def test_reuse_colour_depth_and_released_buffers(surface):
    def draw(width, height):
        surface.width, surface.height = width, height
        scene.begin(width, height)
        scene.present(width, height)
        return scene.texture(), scene._STATE['rbo'], scene._STATE['fbo'], surface.float_pending

    first = draw(800, 600)
    first[-1].busy = True
    second = draw(801, 601)
    assert first[:3] == second[:3]
    assert first[-1] is not second[-1]
    first[-1].busy = False
    second[-1].busy = True
    assert draw(950, 720)[-1] is first[-1]
    assert draw(800, 600)[:3] == first[:3]

    # Grow past the allocation, reverse across that boundary, then shrink substantially.
    wide = first[-1].size[0]
    larger = draw(wide + 1, 600)
    assert larger[0] is not first[0] and larger[-1].size[0] > wide
    assert draw(wide - 1, 600)[0] is larger[0]
    smaller = draw(125, 90)
    assert all(a < b for a, b in zip(smaller[-1].size, larger[-1].size))


def test_visible_rectangle_preserves_hdr_pixels_and_flip(surface):
    from OpenGL import GL

    width, height = 194, 118
    surface.width, surface.height, surface.scale = width // 2, height // 2, 2
    scene.begin(width, height)
    # Asymmetric values catch stretching, clipping and reading from the padded end.
    pixels = np.zeros((height, width, 4), np.float32)
    pixels[:, :, 0] = np.arange(width) / 32. - 1.
    pixels[:, :, 1] = np.arange(height)[:, None] / 32.
    pixels[:, :, 3] = 1.
    GL.glBindTexture(GL.GL_TEXTURE_2D, scene.texture().texture_id)
    GL.glTexSubImage2D(GL.GL_TEXTURE_2D, 0, 0, 0, width, height, GL.GL_RGBA, GL.GL_FLOAT, pixels)
    scene.present(width, height)
    assert surface.requests == [(2, 1, 0, 0, width * 256, height * 256), (2, 2, width // 2, height // 2)]
    link, = scene._STATE['chain']
    GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, link['fbo'])
    got = GL.glReadPixels(0, 0, width, height, GL.GL_RGBA, GL.GL_FLOAT)
    np.testing.assert_array_equal(np.frombuffer(got, np.float32).reshape(pixels.shape), pixels[::-1])


def test_without_viewporter_only_the_scene_uses_padding(surface):
    surface.viewport = None
    for width in (800, 801):
        surface.width = width
        scene.begin(width, 600)
        scene.present(width, 600)
        assert surface.float_pending.size == (width, 600)
    assert not surface.requests


@pytest.mark.parametrize('mode', ['srgb', 'pq'])
def test_encoded_output_uses_exact_pixels_after_shrinking(surface, monkeypatch, mode):
    from OpenGL import GL

    surface.float = False
    monkeypatch.setattr(wayland_color, 'applied', lambda: mode)
    monkeypatch.setattr(wayland_color, 'resolved_output', lambda: mode)
    monkeypatch.setattr(wayland_color, 'reference_nits', lambda: 250.)
    scene.begin(201, 167)
    width, height = 179, 121
    scene.begin(width, height)
    checker = (np.indices((height, width)).sum(axis=0) % 2).astype(np.float32)
    checker[0, :] = 1
    checker[-1, :] = 0
    pixels = np.ones((height, width, 4), np.float32)
    pixels[:, :, :3] = checker[:, :, None]
    GL.glBindTexture(GL.GL_TEXTURE_2D, scene.texture().texture_id)
    GL.glTexSubImage2D(GL.GL_TEXTURE_2D, 0, 0, 0, width, height, GL.GL_RGBA, GL.GL_FLOAT, pixels)
    scene.present(width, height)
    got = GL.glReadPixels(0, 0, width, height, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE)
    rgb = np.frombuffer(got, np.uint8).reshape(height, width, 4)[:, :, :3]
    # ST 2084 encodes 250 nits at about 0.603.
    np.testing.assert_allclose(rgb, pixels[:, :, :3] * (154 if mode == 'pq' else 255), atol=1)


def test_abandoning_float_resets_crop_and_scale(surface):
    backend = surface.backend
    backend.current.window = None
    backend.egl_window_for = lambda w: setattr(w, 'egl_surface', 11)
    backend.egl = SimpleNamespace(eglDestroySurface=lambda *_: None)
    surface.scale = 2
    backend.float_abandon(surface)
    assert surface.viewport is None
    assert surface.requests == [(2, 0), (1, 8, 2)]
