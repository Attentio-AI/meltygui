"""Observe a retained app from a view that draws it, in the same coordinate space."""
from meltygui import FILL
from meltygui.core.rendering.gui_prototype import ABSENT, _window


class Rendered:
    """One live call. Read during drawing, like the state from return_extras."""
    __slots__ = ('_cache', '_node')

    def __init__(self, cache, node):
        self._cache, self._node = cache, node

    @property
    def value(self):
        value = self._cache.invocations[self._node][0]
        return self.result if value is ABSENT else value

    @property
    def result(self):
        """Current value, including an edit the caller has not passed back yet."""
        return self._cache.graph.result(self._node, False)[1]

    @property
    def name(self):
        return self._cache.invocations[self._node][1].get('name')

    @property
    def state(self):
        return self._cache.states[self._node]

    @property
    def size(self):
        return self._cache.graph.rect(self._node)[2:]

    @property
    def origin(self):
        return self._cache.position(self._node)

    @property
    def clip(self):
        return self._cache.graph.clip_rect(self._node)

    def child(self, view):
        """Include declarations outside the clip, e.g. the last item of a viewport."""
        cache = self._cache
        target = view.__gui_definition__[0]
        for node in cache.graph.info(self._node)['children']:
            if cache.records[node][2] is target:
                return Rendered(cache, node)


class Scene:
    """An observation of the current surface. It borrows the existing input and retained graph."""
    def __init__(self, cache, app):
        self._cache, self.app = cache, app
        self.owner = self.last = None

    def stamp(self):
        cache = self._cache
        return cache.executor.runs, cache.graph.visibility_revision(), cache.imgui_input.sample[0]

    @property
    def mouse(self):
        x, y = self._cache.imgui_input.sample[0]
        dx, dy = self._cache.origin
        return x - dx, y - dy

    @property
    def scroll_y(self):
        """Consumed vertical wheel motion in pixels, before clipping to a viewport."""
        return self._cache.imgui_input.scroll_y

    @property
    def covered(self):
        return self._cache.graph.hits(*self.mouse)[0] is not None

    def views(self, view):
        cache = self._cache
        target = view.__gui_definition__[0]
        for node in cache.graph.visible_nodes():
            if cache.records[node][2] is target:
                yield Rendered(cache, node)


def observe(app, view, width=FILL, height=FILL):
    """The sole root in an immediate host. The observer draws scene.app() before its annotations."""
    window = _window.get()
    cache = window.cache
    scene = getattr(window, 'scene', None)
    if scene is None or scene.app is not app:
        scene = window.scene = Scene(cache, app)
    # The host normally defers confirmation to the root declaration. Here the observed
    # app is nested, so its pending edits must settle before the observer reads its children.
    if cache.confirming:
        cache.flush()
    # Child edits and subscribed input can already have run the parent in the input pass.
    if scene.owner and scene.last != scene.stamp() and not cache.executor.ran_since(scene.owner, cache.since):
        cache.graph.invalidate_node(scene.owner)
    result = view(scene, width=width, height=height, left=0., top=0.)
    scene.owner, = cache.frame_roots
    scene.last = scene.stamp()
    return result
