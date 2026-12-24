"""The arguments of calls written in a class, edited on the live class."""
from weakref import WeakKeyDictionary, ref

from meltygui.core.runtime import app_save
from meltygui.model.source_file_model import framing
from meltygui.model.source_model import Source
from meltygui.model.tree_model import Branch

_CALLS = WeakKeyDictionary()


def definitions(base):
    """The last definition of each call, and the reading to follow while the file loads."""
    try:
        scope = Source(base)
    except TypeError:
        return {}, None
    body = scope.tree
    if body.tree.version != scope.file.head and not framing():
        # A checkpoint can have reached the shared text just before a reload.
        body.tree.read()
        body = scope.tree
    keys = body.keys()
    calls = {}
    for key in keys:
        name = key.partition('#')[0]
        if name.startswith('_') or name not in vars(base):
            continue
        item = body[key]
        if isinstance(item, Branch) and item.kind == 'call':
            calls[name] = item
        else:
            calls.pop(name, None)
    return calls, keys


def calls(cls, members):
    """Match calls to the nearest definition and preserve edits made on a subclass."""
    found, sources = {}, []
    for base in cls.__mro__[:-1]:
        written, keys = definitions(base)
        if keys is not None:
            sources.append(keys)
        for name, branch in written.items():
            owner, _ = members[name]
            if owner() is base and not isinstance(vars(base)[name], (staticmethod, classmethod, property)):
                found[name] = owner, branch
    live = _CALLS.get(cls, {})
    for name, call in list(live.items()):
        if not call.current() or name not in members:
            del live[name]
        elif call.base() is not cls and name in vars(cls):
            found[name] = call.base, call.branch
        elif name not in found or call.applied == call.original and found[name][1].text != call.original:
            del live[name]
    return found, sources


def arguments(cls, base, name, branch):
    """A subclass shares the starting expression, never a writable branch."""
    calls = _CALLS.setdefault(cls, {})
    call = calls.get(name)
    if call is None or not call.current():
        text = branch.text
        inherited = _CALLS.get(base, {}).get(name)
        if inherited is not None and inherited.current():
            text = inherited.applied
        call = calls[name] = _Call(cls, base, name, text)
    if call.branch is None:
        call.branch = next(call.source.tree.values(), None)
    return call.branch


class _Call:
    """Use Source's call statement as the editable mapping. Only an edit invokes the call."""

    def __init__(self, cls, base, name, text):
        self.owner, self.base, self.name = ref(cls), ref(base), name
        self.original = self.applied = text
        self.result = id(getattr(cls, name))
        self.source = Source(text, app_save.module_file(base))
        self.source._tree_edit = self.edit
        self.branch = next(self.source.tree.values(), None)

    def current(self):
        owner = self.owner()
        return owner is not None and id(getattr(owner, self.name, None)) == self.result

    def edit(self, branch, key, value):
        if self.current() and self.apply(self.source.text):
            app_save._call_edit(self.owner(), self.name, self)

    def apply(self, text):
        try:
            value = app_save.given(text, self.base(), self.name)
            setattr(self.owner(), self.name, value)
        except Exception:
            return False  # Keep the last working result during an incomplete edit.
        self.result, self.applied = id(value), text
        return True


def restore(owner, name, original, text):
    """Only restore an edit while the class still defines the same call."""
    base = next((base for base in owner.__mro__ if name in vars(base)), None)
    if base is None:
        return None
    branch = definitions(base)[0].get(name)
    if branch is None or branch.text != original:
        return None
    call = _Call(owner, base, name, text)
    call.original = original
    if call.apply(text):
        _CALLS.setdefault(owner, {})[name] = call
        return call
