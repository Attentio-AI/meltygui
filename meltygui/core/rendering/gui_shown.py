"""Experiment: a view about other views. `shown(view)` is another view as it is on screen now.

    from meltygui import gui, shown

    @gui
    def gap(a, b, width=0.0):
        a, b = shown(a), shown(b)
        for key, left in a.parts.items():
            right = b.parts.get(key)
            if right:
                left.value, right.value         # what each was given
                left.rect, right.rect           # where each drew it, in this view's own coordinates

    gap(knobs, bars)                            # the app passes the two views, as they are named

What is read:

- `value`: what the view shows, its first parameter. `state`: its parameters by name, as
  attributes (`shown(view).state.selected`), the same object the view's `draw_state` is.
- `rect`: its box (`left`, `top`, `width`, `height`, and `right`, `bottom`, `center`) in the
  reader's coordinates, the ones the reader's draw list takes. A view beside the reader has a
  negative `left`; the reader's own drawing is still clipped to its own box.
- `parts`: {key: Shown} in the order they were drawn. The views it called inline, by `key=`,
  else `name=`, else the function's name (`'draw_float'`, then `('draw_float', 1)` ...); two
  under one key are told apart as `(function name, key)`. And the parts it named itself: a view
  that draws its own rows calls `part(key, left, top, width, height)` for each, in its own
  coordinates; such a part's value is the item of the view's value under `key`, or the sixth
  argument. Floating windows and popups a view opens are not its parts.
- `shown(view, key)` picks one of several by the `key=` or `name=` it was called with. Of
  several that match, the nearest to the reader: one under its own parent before one under its
  parent's parent, and so on out to the window; among equals the first in the tree. So a label
  in a panel that is drawn twice reads the thermometer of its own panel.
- A view declared `@gui(listen=(), through=True)` paints over the others and the pointer is
  theirs: how a reader draws on top of the views it reads, in a box that covers them.
- A view that is not on screen in this window is falsy, with no value and no parts: before it
  first ran, after it was removed, or shown in another desktop window (`os_window=True`).

Reading is subscribing: the reader runs again when a view it read ran, moved, was resized or
gained or lost a part, in the same frame where it has not run yet, else in the next. A reader
is a view like any other, so a third view reads it the same way: its value is its own first
parameter, and what it learned is in its `state` or in the keyed views it called.

A reader sees the others as they are in the frame it runs in. A root that declares what edits
the data above what shows it, as immediate mode asks, has no frame with one view's new value
beside another's old one.

Levers: `stale` decides who runs again and when (`RetainedGui.flush` calls it once the frame's
tree has run); `_stamp` is what counts as a change; `Shown.parts` names the parts.
"""
from collections.abc import Mapping, Sequence
from typing import NamedTuple

from meltygui.core.rendering.gui_prototype import _window, ABSENT

ANY = object()      # `shown(view)` with no key: the first view of that function


class Box(NamedTuple):
    left: float = 0.0
    top: float = 0.0
    width: float = 0.0
    height: float = 0.0

    @property
    def right(self):
        return self.left + self.width

    @property
    def bottom(self):
        return self.top + self.height

    @property
    def center(self):
        return self.left + self.width * 0.5, self.top + self.height * 0.5


class Shown:
    __slots__ = ('view', 'key', '_cache', '_reader', '_node', '_part')

    def __init__(self, cache, reader, node, view, key, part=None):
        self.view, self.key = view, key
        self._cache, self._reader, self._node, self._part = cache, reader, node, part

    def __bool__(self):
        return self._node is not None

    def __repr__(self):
        name = getattr(self.view, '__name__', self.view)
        return f'<shown {name}{"" if self.key is None else f" {self.key!r}"}{"" if self else " (not on screen)"}>'

    @property
    def value(self):
        node, cache = self._node, self._cache
        if node is None:
            return None
        value = cache.graph.result(node, False)[1]
        if value is ABSENT:
            value = cache.invocations[node][0]
        if value is ABSENT:
            return None
        if self._part is None:
            return value
        # A part the view named: the value it gave, else the item of the view's value under that key.
        given, key = self._part[1], self.key
        if given is not ABSENT:
            return given
        try:
            if isinstance(value, (Mapping, Sequence)) and not isinstance(value, str):
                return value[key]
        except (KeyError, IndexError, TypeError):
            pass
        return None

    @property
    def state(self):
        return None if self._node is None else self._cache.states[self._node]

    @property
    def rect(self):
        node, cache = self._node, self._cache
        if node is None:
            return Box()
        x, y = cache.graph.origin(node, self._reader)
        if self._part is not None:
            left, top, width, height = self._part[0]
            return Box(x + left, y + top, width, height)
        _, _, width, height = cache.graph.rect(node)
        return Box(x, y, width, height)

    @property
    def parts(self):
        node, cache, reader = self._node, self._cache, self._reader
        if node is None or self._part is not None:
            return {}
        parts, repeats, info = {}, {}, cache.graph.info(node)
        for child in info['children']:
            record = cache.records.get(child)
            # A floating window or popup (an error panel, a dropdown's list) is no part of the view.
            if record is None or cache.graph.is_portal(child):
                continue
            key = cache.keys.get(child)
            if key is None:
                # Neither keyed nor named: the function's name, then (name, 1), (name, 2) for its repeats.
                key = record[2].__name__
                count = repeats[key] = repeats.get(key, -1) + 1
                if count:
                    key = (key, count)
            elif key in parts:
                key = (record[2].__name__, key)     # the same key under two functions
            parts[key] = _see(cache, reader, child, record[2], key)
        named = cache.parts.get(node)
        if named is not None and named[1] >= info['executions'] - 1:
            for key, rect, value in named[2]:
                parts[key] = Shown(cache, reader, node, self.view, key, (rect, value))
        return parts


def _cache():
    window = _window.get()
    return None if window is None else window.cache


def _function(view):
    definition = getattr(view, '__gui_definition__', None)
    if definition is not None:
        return definition[0]
    return getattr(view, '__wrapped__', view)


def _find(cache, func, key, reader=0):
    """The view `func` draws that is nearest to `reader`: its own child, else one under its parent,
    then under its parent's parent and so on out to the window. Among equals the first in the tree
    (the order of the calls, not of when each was made). `key`: the `key=` or `name=` it was called with."""
    records, keys, graph = cache.records, cache.keys, cache.graph
    found = [node for node in graph.peers(f'object:{id(func)}')
             if node in records and records[node][2] is func and (key is ANY or keys.get(node) == key)]
    if len(found) < 2:
        return found[0] if found else None
    # How far out each of the reader's ancestors is: itself 0, its parent 1 ... the window last.
    out, up = {}, reader
    while up:
        out[up] = len(out)
        up = graph.parent(up)
    out[0] = len(out)

    def rank(node):
        where, up = [], node
        while up not in out:
            parent = graph.parent(up)
            # (A parent that is running has not got its new children yet: those follow, in the order they were made.)
            children = graph.info(parent)['children'] if parent else ()
            where.append(children.index(up) if up in children else len(children) + up)
            up = parent
        return out[up], where[::-1]
    return min(found, key=rank)


def _reads(cache, reader):
    """Every view `reader` reads, itself or through the views it reads."""
    seen, todo = set(), list(cache.watch[reader][1]) if reader in cache.watch else []
    while todo:
        node = todo.pop()
        if node not in seen:
            seen.add(node)
            entry = cache.watch.get(node)
            if entry is not None:
                todo.extend(entry[1])
    return seen


def _stamp(cache, node, reader, loop):
    """What a reader saw of a view: a different one runs the reader again. Its run count, where it
    is from the reader, its size and its children. A view that reads its own reader (`loop`) is
    not followed by its runs: each would run the other for ever."""
    graph = cache.graph
    if not graph.contains(node) or (reader and not graph.contains(reader)):
        return None
    info = graph.info(node)
    return (None if loop else info['executions'], graph.origin(node, reader), info['rect'][2:], tuple(info['children']))


def _entry(cache, reader):
    """What `reader` read in its current run: [Executor.runs when the run first asked, {node: stamp}, {(func, key): node}]."""
    entry = cache.watch.get(reader)
    if entry is None or cache.executor.ran_since(reader, entry[0]):
        entry = cache.watch[reader] = [cache.executor.runs, {}, {}]
    return entry


def _see(cache, reader, node, view, key):
    if reader:
        nodes = _entry(cache, reader)[1]
        if node not in nodes:
            nodes[node] = _stamp(cache, node, reader, node == reader or reader in _reads(cache, node))
    return Shown(cache, reader, node, view, key)


def look(cache, view, key=ANY):
    """`shown(view)` on a given cache (a headless one, in a test)."""
    func = _function(view)
    reader = cache.stack[-1] if cache.stack else 0
    node = _find(cache, func, key, reader)
    if reader:
        _entry(cache, reader)[2][func, key] = node
    if node is None:
        return Shown(cache, reader, None, func, None if key is ANY else key)
    return _see(cache, reader, node, func, cache.keys.get(node))


def shown(view, key=ANY):
    """The view `view` draws under this window, as it is on screen now (module docstring). `key`
    picks one of several by the `key=` or `name=` it is called with."""
    cache = _cache()
    if cache is None:
        raise RuntimeError('shown() is asked inside a view, under @os_window')
    return look(cache, view, key)


def part(key, left, top, width, height, value=ABSENT):
    """Called by a view that draws its own parts: `key` is drawn in this box, in the view's own
    coordinates. Its `value` is the item of the view's value under `key` unless given."""
    cache = _cache()
    if cache is None or not cache.stack:
        return
    node = cache.stack[-1]
    named = cache.parts.get(node)
    if named is None or cache.executor.ran_since(node, named[0]):
        # The view's first part of this run: the ones of its last run are forgotten.
        named = cache.parts[node] = (cache.executor.runs, cache.graph.info(node)['executions'], [])
    named[2].append((key, (float(left), float(top), float(width), float(height)), value))


def stale(cache):
    """The readers whose picture changed run again: now, where they have not run in this frame
    (True: `flush` has more to run), else in the next. Nothing ran and nothing moved: nothing to ask."""
    gate = cache.executor.runs, cache.graph.visibility_revision()
    if gate == cache.watched:
        return False
    cache.watched = gate
    changed = [reader for reader, (_, nodes, lookups) in cache.watch.items()
               if not (all(stamp == _stamp(cache, node, reader, stamp is not None and stamp[0] is None)
                           for node, stamp in nodes.items())
                       and all(_find(cache, *lookup, reader) == node for lookup, node in lookups.items()))]
    if not changed:
        return False
    # A reader waits for the changed readers it reads: each then runs once, after what it is about.
    # (Readers of each other all wait: then none does.)
    waiting = set(changed)
    ready = [reader for reader in changed if not (_reads(cache, reader) & waiting) - {reader}] or changed
    again = False
    ran = cache.executor.ran_since if cache.hosted and cache.paced else None
    for reader in ready:
        if reader not in cache.records:
            del cache.watch[reader]
        elif ran is not None and ran(reader, cache.since):
            # No body runs twice in a frame: the next frame finds the same difference.
            if cache.request_frame:
                cache.request_frame()
        else:
            del cache.watch[reader]
            cache.graph.invalidate_node(reader)
            again = True
    if not again:
        cache.watched = None        # what is left is asked again at the next flush
    return again
