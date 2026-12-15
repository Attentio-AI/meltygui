"""Live class inputs. A pushed row always owns an immutable, normalized style.
Only the sites that used an old projection need another draw after assignment.
"""
import sys
import weakref

from meltygui.core.styling.span import LIVE, SPANS

MISSING = object()
WATCHES = weakref.WeakValueDictionary()
SURFACES = weakref.WeakSet()


class Watch:
    """One watch per class namespace, shared by derived classes and surfaces."""

    def __init__(self, cls):
        from meltygui.core.windowing import glfw_utils
        self.cls = cls
        _, token = glfw_utils.waker(CHANGES, 0)
        watch = glfw_utils._wakes._watch_class
        watch(cls, token)
        weakref.finalize(self, watch, cls, 0).atexit = False


def watch(cls):
    held = WATCHES.get(id(cls))
    if held is None:
        held = WATCHES[id(cls)] = Watch(cls)
    return held


class Changes:
    """The native callback only queues a wake. Compare values after the write."""

    def wake(self, token):
        for surface in tuple(SURFACES):
            if surface.owner is not None and changed(surface) and surface.owner.request_frame:
                surface.owner.request_frame()


CHANGES = Changes()


def attribute(cls, name):
    """A class's style attribute. A size that is not there is missing, not None: None wraps (span.py)."""
    return getattr(cls, name, MISSING if name in SPANS else None)


def same(before, after):
    if before is after:
        return True
    if type(before) is not type(after):
        return False
    if type(after) in (tuple, list):
        return len(before) == len(after) and all(same(a, b) for a, b in zip(before, after))
    return type(after) in (int, float, str) and before == after


class Source:
    """A class and its explicit overrides, or a table with class-based rows."""

    def __init__(self, cls, overrides, names, style):
        if cls is not MISSING and not isinstance(cls, type):
            raise TypeError('style() takes a class as its positional argument')
        self.cls, self.overrides, self.style = cls, overrides, style
        self.names = () if cls is MISSING else tuple(name for name in names if name not in overrides)
        self.watches = None
        self.current = None
        self.resolve()

    def read(self):
        values = {name: attribute(self.cls, name) for name in self.names}
        values.update(self.overrides)
        return values

    def changed(self):
        for name in self.names:
            before = self.values[name]
            after = attribute(self.cls, name)
            if not same(before, after):
                return True
        return any(source.current is not used or source.changed() for source, used in self.children)

    def resolve(self):
        if self.current is not None and not self.changed():
            return self.current
        values = self.read()
        inside = values.get('inside')
        children = []
        if isinstance(inside, dict):
            table = {}
            for key, item in inside.items():
                if type(item) is self.style and item._source is not None:
                    source = item._source
                    item = source.resolve()
                    children.append((source, item))
                table[key] = item
            current = self.style(**{**values, 'inside': table})
        else:
            current = self.style(**values)
        self.values, self.children, self.current = values, children, current
        return current

    def listen(self):
        if self.watches is None and self.cls is not MISSING and sys.version_info >= (3, 12):
            self.watches = tuple(watch(base) for base in self.cls.__mro__ if base is not object)
        for source, _ in self.children:
            source.listen()


class Decoration(dict):
    def __init__(self, source):
        self.source = source
        self.last = source.resolve()
        self.update(self.last._row())

    def read(self, levels, node):
        current = self.source.resolve()
        if current is not self.last:
            self.clear()
            self.update(current._row())
            self.last = current
        use(levels, node, self.source, self)

    def now(self):
        """The row as the class stands, for the size of a view that is being declared (`Levels.sized`)."""
        current = self.source.resolve()
        if current is not self.last:
            self.clear()
            self.update(current._row())
            self.last = current


def use(levels, node, source, decoration=None):
    source.listen()
    if not levels.classes:
        SURFACES.add(levels)
    levels.classes.setdefault(node, []).append((source, source.current, decoration))


def applied(source, cache):
    """Resolve at a use site, including an immediate host with no current view."""
    current = source.resolve()
    if cache is not None:
        if cache.stack:
            use(cache.levels, cache.stack[-1], source)
        elif cache.frame_roots is not None:
            use(cache.levels, 0, source)
    return current


def changed(levels):
    for node, uses in levels.classes.items():
        if any(source.current is not used or source.changed() for source, used, _ in uses):
            levels.changed.add(node)
    return bool(levels.changed)


def refresh(levels):
    if sys.version_info < (3, 12):
        # Older CPython has no dictionary watches. Check only on an existing frame.
        changed(levels)
    else:
        from meltygui.core.windowing import glfw_utils
        glfw_utils.drain_wakes()
    if not levels.changed:
        return
    pending = levels.changed
    levels.changed = set()
    for node in pending:
        if node and node not in levels.owner.records:
            continue
        for source, used, decoration in levels.classes.get(node, ()):
            if source.current is used and not source.changed():
                continue
            if decoration is not None:
                if node:
                    levels.again(node)
                    if LIVE[0]:
                        # A size is decided where the view is declared: its caller runs again too.
                        caller = levels.owner.graph.parent(node)
                        if caller:
                            levels.owner.graph.invalidate_node(caller)
                else:
                    for root in levels.owner.root_ids:
                        levels.again(root)
            elif node:
                levels.owner.graph.invalidate_node(node)
