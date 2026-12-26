"""Readers: the `@gui` views that read a model's values, so the model can run them again.

    class Model:
        def __init__(self):
            self.readers = Readers()

        @property
        def value(self):
            self.readers.note()         # the view whose body reads this
            return self._value

        def work(self):                 # any thread
            self._value = fresh
            self.readers.wake()

A retained view runs again only when it is asked to, so a model that swaps in
a result on a worker thread has to say who read the old one: without this a
cached root keeps passing the value it read on its last run. `note` costs a
context lookup. Workers queue a wake. A view can invalidate a reader on
its own surface directly. An immediate root (`use_cache=False`) has no
reading view, so `wake` then only asks for a frame.
"""
from threading import get_ident
import weakref

from meltygui.core.rendering.gui_prototype import _window


class Readers:
    __slots__ = ('found',)

    def __init__(self):
        self.found = {}            # (id of the cache, node) -> weak reference to the cache

    def note(self):
        """Called where a view's body reads the model: that view is woken by `wake`."""
        window = _window.get()
        if window is not None and window.cache.stack:
            cache = window.cache
            key = (id(cache), cache.stack[-1])
            if key not in self.found:
                self.found[key] = weakref.ref(cache)

    def wake(self):
        """Thread safe: the model has new values. Every reading view runs again; views that are gone are forgotten.
        Called by a view's body (a source landed in the run tells its models), a reader that runs or ran in
        this frame runs in the next (`wake_next`), as for a source edit: no body runs twice in a frame."""
        from meltygui.core.windowing.glfw_utils import _render_thread_id, request_render
        # A worker can inherit the window through a copied context.
        window = _window.get() if get_ident() == _render_thread_id else None
        running = window.cache if window is not None and window.cache.stack else None
        for key, held in list(self.found.items()):
            cache, node = held(), key[1]
            if cache is None or node not in cache.records:
                self.found.pop(key, None)
            elif cache is running:
                cache.invalidate_node(node)
            else:
                cache.wake(node)
        request_render()
