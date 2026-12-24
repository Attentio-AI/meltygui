"""Edit the fields of a class on the class itself."""
from enum import EnumMeta
from types import FunctionType
from weakref import WeakKeyDictionary, ref

from meltygui.core.rendering.gui_any import is_default_for
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.keyed import Keyed, LiveKeys
from meltygui.view.common.value_view import draw_value

IMMUTABLE = 1 << 8  # Py_TPFLAGS_IMMUTABLETYPE
_FIELDS = WeakKeyDictionary()


def written(cls, name, value):
    """Whether `value` is a class or function written in the body of `cls` under `name`."""
    value = value.__func__ if isinstance(value, staticmethod) else value
    return isinstance(value, (type, FunctionType)) and value.__qualname__ in (
        f'{cls.__qualname__}.{name}', f'{cls.__qualname__}.<lambda>')


def _sizes(cls):
    if cls.__base__ is object:
        return len(vars(cls))
    return tuple(len(vars(base)) for base in cls.__mro__[:-1])


class _Names(list, LiveKeys):
    """Follow both Python lookup order and Source's asynchronous first reading."""
    def __init__(self, cls, previous):
        from meltygui.model.class_model import expressions

        self.owner, self.sizes = ref(cls), _sizes(cls)
        if previous is not None and previous.sizes == self.sizes:
            self.members = previous.members
        else:
            # Source can arrive later. Only a change to the namespace needs another scan.
            self.members = {}
            for base in reversed(cls.__mro__[:-1]):
                for name, value in vars(base).items():
                    if not name.startswith('_'):
                        plain = not callable(value) and not hasattr(value, '__get__')
                        self.members[name] = ref(base), plain or written(base, name, value)
        self.expressions, self.sources = expressions(cls, self.members)
        self.extend(name for name, (_, visible) in self.members.items() if visible or name in self.expressions)

    def changed(self):
        return self.sizes != _sizes(self.owner()) or any(keys.updated() for keys in self.sources)

    updated = changed


def names(cls):
    found = _FIELDS.get(cls)
    if found is None or found.changed():
        found = _FIELDS[cls] = _Names(cls, found)
    return found


def count(cls):
    return len(names(cls))


def _get(cls, name):
    field = _FIELDS[cls].expressions.get(name)
    return getattr(cls, name) if field is None else field.get()


def _put(cls, name, value):
    field = _FIELDS[cls].expressions.get(name)
    if field is None:
        setattr(cls, name, value)
    else:
        field.put(value)


FIELDS = Keyed(names, _get, _put, count)


def fields(cls):
    if isinstance(cls, type) and not (cls.__flags__ & IMMUTABLE or isinstance(cls, EnumMeta)):
        return FIELDS
    return None


@is_default_for(type)
@gui(height=None)
def draw_class(input_value: type | None = None, expand=1, editable=True):
    """Edit live class fields with the same expression rows as Source. Return (changed, original class)."""
    from meltygui.view.common.dict_view import draw_collection

    if fields(input_value) is None:
        return draw_value(input_value)
    return draw_collection(input_value, expand=expand, editable=editable)
