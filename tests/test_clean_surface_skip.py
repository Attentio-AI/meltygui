"""An OS window nothing asked to redraw skips its frame (Surface.wants_frame):
render requests belong to the window whose frame or GLFW callback made them,
unattributable ones and reported edits to every window, and a full
invalidation wakes every other window."""
import threading

import pytest

import meltygui.core.windowing.glfw_utils as glfw_utils
from meltygui.core.cache.tile_cache import TileCacheMasked
from meltygui.core.melty import Melty


class Window:
    """Stands in for a Surface: the request bookkeeping only needs identity."""


@pytest.fixture
def windows(monkeypatch):
    first, second = Window(), Window()
    monkeypatch.setattr(Melty, 'glfw_window', object())
    monkeypatch.setattr(glfw_utils, 'render_scope', None)
    monkeypatch.setattr(glfw_utils, '_render_thread_id', threading.get_ident())
    monkeypatch.setattr(glfw_utils, '_open_surfaces', {first, second})
    monkeypatch.setattr(glfw_utils, '_requested_surfaces', set())
    monkeypatch.setattr(glfw_utils, '_all_surfaces_generation', 0)
    monkeypatch.setattr(glfw_utils.glfw, 'post_empty_event', lambda: None, raising=False)
    glfw_utils._needs_render.clear()
    return first, second


def _requested(surface, generation=0):
    return glfw_utils.take_surface_request(surface, generation)[0]


def test_request_inside_a_window_scope_is_that_windows(windows, monkeypatch):
    first, second = windows
    monkeypatch.setattr(glfw_utils, 'render_scope', first)
    glfw_utils.request_render()
    assert glfw_utils._needs_render.is_set()
    assert _requested(first) and not _requested(second)
    assert not _requested(first)                       # consumed


def test_unattributed_request_is_every_windows(windows):
    first, second = windows
    glfw_utils.request_render()
    assert _requested(first) and _requested(second)


def test_worker_thread_request_ignores_the_render_threads_scope(windows, monkeypatch):
    first, second = windows
    monkeypatch.setattr(glfw_utils, 'render_scope', first)
    worker = threading.Thread(target=glfw_utils.request_render)
    worker.start()
    worker.join()
    assert _requested(second)


def test_reported_change_draws_and_wakes_every_window(windows, monkeypatch):
    first, second = windows
    monkeypatch.setattr(glfw_utils, 'render_scope', first)
    glfw_utils.note_shared_change()
    assert glfw_utils._needs_render.is_set()
    requested, generation = glfw_utils.take_surface_request(second, 0)
    assert requested
    assert not glfw_utils.take_surface_request(second, generation)[0]


def test_request_for_another_window_restores_the_scope(windows, monkeypatch):
    first, second = windows
    monkeypatch.setattr(glfw_utils, 'render_scope', first)
    glfw_utils.request_surface_render(second)
    assert glfw_utils.render_scope is first
    assert _requested(second) and not _requested(first)




def test_invalidate_all_wakes_every_other_window(monkeypatch):
    import meltygui.core.cache.tile_cache as tile_cache
    drawing, other, unrelated = (TileCacheMasked() for _ in range(3))
    asked, rendered = [], []
    monkeypatch.setattr(tile_cache, 'request_render', lambda: rendered.append(True))
    monkeypatch.setattr(TileCacheMasked, 'window_caches', {
        drawing: lambda: asked.append('drawing'), other: lambda: asked.append('other'),
        unrelated: lambda: asked.append('unrelated')})
    drawing.invalidate_all()
    assert asked == ['other', 'unrelated']
    assert len(rendered) == 3                            # this window, and each other one once
    drawing.invalidate_all(other_windows=False)
    assert asked == ['other', 'unrelated'] and len(rendered) == 4
