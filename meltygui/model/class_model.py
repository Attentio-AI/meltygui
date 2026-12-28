"""Class assignments share Source's rows. Only edits to an expression evaluate it."""
from weakref import WeakKeyDictionary, ref

from meltygui.core.runtime import app_save
from meltygui.model.source_file_model import framing
from meltygui.model.source_model import Source
from meltygui.model.tree_model import Code

_EDITED = WeakKeyDictionary()


def _definitions(base):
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
    fields = {}
    for key in keys:
        name = key.partition('#')[0]
        if name.startswith('_') or name not in vars(base):
            continue
        text = body._expression(key)
        if text is None:
            fields.pop(name, None)
        else:
            fields[name] = text
    return fields, keys


def expressions(cls, members):
    """Bind the winning definitions to the class being drawn, including inherited fields."""
    found, sources = {}, []
    for base in cls.__mro__[:-1]:
        written, keys = _definitions(base)
        if keys is not None:
            sources.append(keys)
        for name, text in written.items():
            owner, visible = members[name]
            if owner() is not base:
                continue
            value = vars(base)[name]
            if isinstance(value, (staticmethod, classmethod, property)) or not visible and not callable(value):
                continue
            inherited = _EDITED.get(base, {}).get(name)
            if base is not cls and inherited is not None and inherited.current():
                text = inherited.applied
            found[name] = _Field(cls, base, name, text)
    for name, field in _EDITED.get(cls, {}).items():
        if field.current():
            found[name] = field
    return found, sources


class _Field:
    """One editable right-hand side. A private Source keeps edits off disk until a checkpoint."""

    def __init__(self, cls, base, name, text):
        self.owner, self.base, self.name = ref(cls), ref(base), name
        self.original = self.applied = text
        self.result = id(getattr(cls, name))
        self.source = None
        self.typed = text if isinstance(text, Code) else None

    def current(self):
        owner = self.owner()
        return owner is not None and id(getattr(owner, self.name, None)) == self.result

    def get(self):
        if self.typed is not None:
            return self.typed
        if self.source is None:
            self.source = Source('value = ' + self.applied, app_save.module_file(self.base()))
            self.source._tree_edit = self.edit
        return self.source.get('value')

    def put(self, value):
        if isinstance(value, Code):
            self.typed = value
            self.apply(value)
        else:
            self.source['value'] = value

    def edit(self, branch, key, value):
        self.apply(self.source.text.removeprefix('value = '))

    def apply(self, text):
        if not self.current():
            return False
        try:
            value = app_save.given(text, self.base(), self.name)
            setattr(self.owner(), self.name, value)
        except Exception:
            return False  # Keep the last working value while typing.
        self.result, self.applied = id(value), text
        _EDITED.setdefault(self.owner(), {})[self.name] = self
        app_save._call_edit(self.owner(), self.name, self)
        return True


def restore(owner, name, original, text):
    """Restore a saved expression only while its definition still matches."""
    base = next((base for base in owner.__mro__ if name in vars(base)), None)
    if base is None or _definitions(base)[0].get(name) != original:
        return None
    field = _Field(owner, base, name, original)
    if field.apply(text):
        field.typed = text if isinstance(original, Code) else None
        return field
