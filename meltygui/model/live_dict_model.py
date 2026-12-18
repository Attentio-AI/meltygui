"""Owned application data for retained views, on the render thread.

    jobs = LiveDict({0: (31, "Alpha"), 1: (49, "Beta")})
    matches = jobs.computed(find)        # find(jobs, query) returns ordinary data
    rows = matches[query]                # a snapshot, read in the view
    jobs[0] = (72, "Alpha")              # wakes readers, including readers of hits

Use plain dicts for editable branches. Lists become tuples. Dicts inside sequences
and computed answers are read-only snapshots. Replace these through the owning
key. Keys are strings, bytes, integers, None or tuples of these. Leaves may
also be floats and bools. Supply acyclic data and pure synchronous computations
whose changing inputs are LiveDict reads and their key.
"""
from collections import OrderedDict
from collections.abc import ItemsView, MutableMapping, ValuesView
from contextvars import ContextVar
from operator import setitem
from types import MappingProxyType
from weakref import WeakKeyDictionary, WeakValueDictionary

from meltygui.core.rendering.gui_prototype import _window
from meltygui.core.rendering.gui_readers import Readers
from meltygui.core.rendering.keyed import LiveKeys, keyed_as

# Key order, scans, membership and the inspector's nested row order change independently.
_KEYS, _VALUES, _HAS, _SHAPE = object(), object(), object(), object()
_reading = ContextVar("live_dict_reads", default=None)
_views = WeakKeyDictionary()
_LIMIT = 8
_ATOMS = (str, int, float, bytes, bool, type(None))


def _key(key):
    if type(key) is tuple:
        for part in key:
            _key(part)
    elif type(key) not in (str, int, bytes, type(None)):
        raise TypeError(f"Unsupported LiveDict key {type(key).__name__}")
    return key


def _copy(value, editable=False):
    kind = type(value)
    if kind in _ATOMS:
        return value
    if kind is tuple:
        # Common record shape. A query may return thousands of these unchanged.
        for item in value:
            if type(item) not in _ATOMS:
                break
        else:
            return value
    if kind in (list, tuple):
        return tuple(map(_copy, value))
    if kind in (dict, MappingProxyType, LiveDict):
        data = {_key(k): _copy(v, editable) for k, v in value.items()}
        return data if editable else MappingProxyType(data)
    raise TypeError(f"Unsupported LiveDict value {kind.__name__}")


def _plain(value):
    if type(value) in (LiveDict, MappingProxyType):
        return {k: _plain(v) for k, v in value.items()}
    if type(value) is tuple:
        return tuple(map(_plain, value))
    return value


def _same(old, new):
    if old is new:
        return True
    if isinstance(old, LiveDict):
        old = old._data
    if type(old) is not type(new):
        return False
    if type(old) is tuple:
        return len(old) == len(new) and all(_same(x, y) for x, y in zip(old, new))
    if type(old) in (dict, MappingProxyType):
        return tuple(old) == tuple(new) and all(_same(old[k], new[k]) for k in old)
    if type(old) is float:
        return old.hex() == new.hex()
    return old == new


class _Read(Readers):
    """One observed key, key order or set of values, until its next change."""
    stale = False


def _subscribe(reads):
    outer = _reading.get()
    if outer is not None:
        outer.update(reads)
        return
    window = _window.get()
    if window is None or not window.cache.stack:
        return
    cache = window.cache
    node = cache.stack[-1]
    views = _views.setdefault(cache, {})
    # Drop the previous dependencies when a view changes what it reads.
    # Executor advances this node's run counter after its body, including children.
    previous, active = views.get(node, (0, None))
    if active is None or cache.executor.ran_since(node, previous):
        if active:
            for read in active:
                read.found.pop((id(cache), node), None)
        if len(views) > len(cache.records) + 64:
            for retired in views.keys() - cache.records.keys():
                for read in views.pop(retired)[1]:
                    read.found.pop((id(cache), retired), None)
        active = set()
        views[node] = cache.executor.runs, active
    for read in reads:
        if read not in active:
            read.note()
            active.add(read)


class _Computed:
    def __init__(self, data, compute):
        self.data, self.compute = data, compute

    def __getitem__(self, key):
        cache = self.data._answers
        name = self, _key(key)
        cached = cache.get(name)
        if cached is not None:
            answer, reads = cached
            if not any(read.stale for read in reads):
                cache.move_to_end(name)
                _subscribe(reads)
                return answer
        reads = set()
        token = _reading.set(reads)
        try:
            answer = _copy(self.compute(self.data, key))
        finally:
            _reading.reset(token)
            # Also pass failed lookups to an outer computation handling KeyError.
            _subscribe(reads)
        cache[name] = answer, reads
        cache.move_to_end(name)
        if len(cache) > _LIMIT:
            cache.popitem(last=False)
        return answer


class _Values(ValuesView):
    def __iter__(self):
        self._mapping._note(_VALUES)
        return iter(self._mapping._data.values())


class _Items(ItemsView):
    def __iter__(self):
        self._mapping._note(_VALUES)
        return iter(self._mapping._data.items())


class LiveDict(MutableMapping):
    """Owned dict-like data. Reads in @gui and computed() track their dependencies.

    Assign through the mapping on the render thread. A nested dict becomes a
    LiveDict. A held branch follows its path across replacements and stays
    empty and read-only while absent. Lists become tuples. Mappings inside
    sequences and computed results are immutable snapshots. See this module
    for supported keys and leaves.
    """

    def __init__(self, data=None):
        self._data = {}
        self._answers = self._computations = None
        self._reads = self._children = None
        self._parent = None
        self._present = True
        if data is not None:
            if type(data) not in (dict, LiveDict, MappingProxyType):
                raise TypeError("LiveDict expects a mapping")
            self._replace(_copy(data, True), Readers())

    def __reduce__(self):
        # @save keeps just the data. Rebuild the reader graph as the views run.
        return LiveDict, (_plain(self),)

    def computed(self, compute):
        """Index pure compute(data, key) by key. The last eight answers across
        computations on this mapping are shared. Use a stable function.
        """
        if self._computations is None:
            self._computations = WeakValueDictionary()
            self._answers = OrderedDict()
        result = self._computations.get(id(compute))
        if result is None:
            self._computations[id(compute)] = result = _Computed(self, compute)
        return result

    def _note(self, key):
        if key is not _SHAPE and _reading.get() is None and _window.get() is None:
            return
        if self._reads is None:
            self._reads = WeakValueDictionary()
        read = self._reads.get(key)
        if read is None:
            self._reads[key] = read = _Read()
        _subscribe((read,))
        return read

    def __getitem__(self, key):
        self._note(_key(key))
        return self._data[key]

    def __contains__(self, key):
        self._note((_HAS, _key(key)))
        return key in self._data

    def __iter__(self):
        self._note(_KEYS)
        return iter(self._data)

    def __len__(self):
        self._note(_KEYS)
        return len(self._data)

    def values(self):
        return _Values(self)

    def items(self):
        return _Items(self)

    def _invalidate(self, key, wake):
        read = self._reads.pop(key, None) if self._reads else None
        if read is not None:
            read.stale = True
            wake.found.update(read.found)

    def _replace(self, data, wake):
        if self._answers:
            self._answers.clear()
        for key in list(self._reads or ()):
            self._invalidate(key, wake)
        self._present = data is not None
        data = data or {}
        if self._children:
            for key, child in list(self._children.items()):
                if key not in data:
                    child._replace(None, wake)
        self._data.clear()
        for key, value in data.items():
            self._data[key] = self._put(key, value, wake)

    def _put(self, key, value, wake):
        child = self._children.get(key) if self._children else None
        if type(value) is dict:
            if self._children is None:
                self._children = WeakValueDictionary()
            if child is None:
                child = self._children[key] = LiveDict()
                child._parent = self  # A held grandchild keeps its path through deletion.
            child._replace(value, wake)
            return child
        if child is not None:
            child._replace(None, wake)
        return value

    def _writing(self, key):
        if _reading.get() is not None:
            raise RuntimeError("Cannot edit a LiveDict during a computation")
        if not self._present:
            raise KeyError(key)
        return Readers()

    def _reshape(self, wake):
        branch = self
        while branch is not None:
            branch._invalidate(_SHAPE, wake)
            branch = branch._parent

    def clear(self):
        if self._data:
            wake = self._writing(None)
            self._replace({}, wake)
            self._reshape(wake)
            if wake.found:
                wake.wake()

    def _change(self, key, value, delete):
        wake = self._writing(key)
        new = _key(key) not in self._data
        was_branch = type(self._data.get(key)) is LiveDict
        if delete:
            del self._data[key]
            self._put(key, None, wake)
        else:
            value = _copy(value, True)
            if not new and _same(self._data[key], value):
                return
            self._data[key] = self._put(key, value, wake)
        self._invalidate(key, wake)
        self._invalidate(_VALUES, wake)
        if new or delete:
            self._invalidate(_KEYS, wake)
            self._invalidate((_HAS, key), wake)
        if new or delete or was_branch or type(value) is dict:
            self._reshape(wake)
        if wake.found:
            wake.wake()

    def __setitem__(self, key, value):
        self._change(key, value, False)

    def __delitem__(self, key):
        self._change(key, None, True)

    def setdefault(self, key, default=None):
        if key not in self:
            self[key] = default
        return self[key]

    def pop(self, key, *default):
        if len(default) > 1:
            raise TypeError("pop accepts at most one default")
        try:
            value = self[key]
        except KeyError:
            if default:
                return default[0]
            raise
        result = _copy(value, True) if isinstance(value, LiveDict) else value
        del self[key]
        return result

    def popitem(self):
        if not self:
            raise KeyError("empty LiveDict")
        key = next(reversed(self._data))
        return key, self.pop(key)


class _Keys(list, LiveKeys):
    """The collection inspector keeps a row index until the subtree changes shape."""
    def __init__(self, data):
        super().__init__(data._data)
        self.shape = data._note(_SHAPE)

    def changed(self):
        if self.shape.stale:
            return True
        _subscribe((self.shape,))
        return False

    updated = changed


keyed_as(LiveDict, keys=_Keys, put=setitem, count=len)
