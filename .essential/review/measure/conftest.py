"""
Shared pytest fixtures for imgui/GLFW context management.

Ensures a single imgui context exists across all test files,
and provides frame begin/end helpers that recover from PushID
mismatches by creating fresh contexts.
"""

import os
import sys

_root = os.path.join(os.path.dirname(__file__), '..')

import pytest
import meltygui_imgui as imgui

# Track whether we have a GL context (GLFW window) or just a headless context
_has_gl = False
_window = None
_impl = None

# Create a headless context at import time so all test modules can import
# imgui-dependent code without errors
imgui.create_context()
io = imgui.get_io()
io.display_size = (800, 600)
io.delta_time = 1.0 / 60.0
io.fonts.get_tex_data_as_rgba32()


def _ensure_gl_context():
    """Create a GLFW window + imgui context. For integration tests."""
    global _has_gl, _window, _impl
    if _has_gl:
        return _window, _impl

    import glfw
    from meltygui_imgui.integrations.glfw import GlfwRenderer
    from meltygui.core.windowing.glfw_utils import apply_opengl_context_hints

    # End any existing headless frame
    try:
        imgui.end_frame()
    except Exception:
        pass

    if not glfw.init():
        raise RuntimeError("Failed to init GLFW")

    glfw.window_hint(glfw.VISIBLE, False)
    apply_opengl_context_hints()
    _window = glfw.create_window(800, 600, "test", None, None)
    glfw.make_context_current(_window)

    # Create a fresh context for the GL window
    ctx = imgui.create_context()
    imgui.set_current_context(ctx)
    _impl = GlfwRenderer(_window)
    _has_gl = True

    return _window, _impl


def begin_frame():
    """Start an imgui frame, recovering from prior corruption."""
    global _impl
    if _has_gl:
        import glfw
        glfw.poll_events()
        _impl.process_inputs()
    try:
        imgui.new_frame()
    except Exception:
        # Previous frame not ended, create a fresh context
        ctx = imgui.create_context()
        imgui.set_current_context(ctx)
        if _has_gl:
            from meltygui_imgui.integrations.glfw import GlfwRenderer
            _impl = GlfwRenderer(_window)
            _impl.process_inputs()
        else:
            io = imgui.get_io()
            io.display_size = (800, 600)
            io.fonts.get_tex_data_as_rgba32()
        imgui.new_frame()


def end_frame():
    """End frame, recovering from PushID/PopID mismatches."""
    try:
        imgui.end_frame()
    except Exception:
        # Corrupted frame - create fresh context for next frame
        ctx = imgui.create_context()
        imgui.set_current_context(ctx)
        if _has_gl:
            global _impl
            from meltygui_imgui.integrations.glfw import GlfwRenderer
            _impl = GlfwRenderer(_window)
        else:
            io = imgui.get_io()
            io.display_size = (800, 600)
            io.fonts.get_tex_data_as_rgba32()


@pytest.fixture(autouse=True)
def _bake_at_once(monkeypatch):
    """A font bake starts when the frame that asked for it ends: tests are about what bakes. The
    pause before it (FontManager.BAKE_AFTER) has its own test in test_font_loading.py, which sets it."""
    from meltygui.core.styling import fonts
    monkeypatch.setattr(fonts.FontManager, 'BAKE_AFTER', 0.0)


@pytest.fixture(autouse=True)
def _imgui_cleanup():
    """Clean up imgui state after each test."""
    yield
    # End any open frames after each test
    try:
        imgui.end_frame()
    except Exception:
        pass


@pytest.fixture
def style_rules():
    """Isolate decorators in the active style engine, including views with reused names."""
    from unittest.mock import patch
    from meltygui import gui, style

    # Only engines with a shared decorator registry need it cleared between cases.
    registry = vars(sys.modules[style.__module__]).get("STYLES")
    if registry is None:
        yield {}
        return

    with patch.dict(registry, clear=True):
        @style()
        @gui
        def unrelated():
            pass

        yield registry


@pytest.fixture
def gl_context():
    """Fixture for tests that need a real GL context (integration tests)."""
    window, impl = _ensure_gl_context()
    yield window, impl


@pytest.fixture(autouse=True)
def _melty_global(tmp_path_factory, monkeypatch):
    """No test writes the real global tint store (a folder that cannot hold a `.melty`)."""
    monkeypatch.setenv('MELTY_GLOBAL', str(tmp_path_factory.getbasetemp() / 'melty-global.json'))


@pytest.fixture
def tints(monkeypatch):
    """tint_model with fresh state: no watcher thread, render-thread posts run at once.
    `tints._check()` is one watcher pass; `tints.flush()` saves pending writes now."""
    from meltygui.model import tint_model
    for name, value in {'_tints': {}, '_files': {}, '_loaded': {}, '_shared': [False], '_pending': {},
                        '_state': {'watch': None, 'timer': None, 'queued': False, 'refresh': False}}.items():
        monkeypatch.setattr(tint_model, name, value)
    monkeypatch.setattr(tint_model, '_watch', lambda: None)
    monkeypatch.setattr(tint_model, '_post', lambda task: task())
    yield tint_model
    tint_model.flush()
