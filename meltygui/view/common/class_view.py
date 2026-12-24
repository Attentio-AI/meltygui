"""Edit the fields of a class on the class itself."""
from enum import EnumMeta
from types import FunctionType
from weakref import WeakKeyDictionary

from meltygui.core.rendering.gui_any import is_default_for
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.keyed import Keyed
from meltygui.view.common.value_view import draw_value

IMMUTABLE = 1 << 8  # Py_TPFLAGS_IMMUTABLETYPE
SIZES = WeakKeyDictionary()


def written(cls, name, value):
    """Whether `value` is a class or function written in the body of `cls` under `name`."""
    value = value.__func__ if isinstance(value, staticmethod) else value
    if isinstance(value, FunctionType) and value.__name__ == '<lambda>':
        name = '<lambda>'
    return isinstance(value, (type, FunctionType)) and value.__qualname__ == f'{cls.__qualname__}.{name}'


def _sizes(cls):
    if cls.__base__ is object:
        return len(vars(cls))
    return tuple(len(vars(base)) for base in cls.__mro__[:-1])


def names(cls):
    """Keep each field in its original position, with the nearest definition winning."""
    definitions = {name: (base, value) for base in reversed(cls.__mro__[:-1])
                   for name, value in vars(base).items() if not name.startswith('_')}
    keys = [name for name, (base, value) in definitions.items() if
            written(base, name, value) or not callable(value) and not hasattr(value, '__get__')]
    SIZES[cls] = _sizes(cls), len(keys)
    return keys


def count(cls):
    # Replacing a field leaves the namespace sizes alone, including during a drag.
    sizes, visible = SIZES.get(cls, (None, 0))
    return visible if _sizes(cls) == sizes else len(names(cls))


FIELDS = Keyed(names, getattr, setattr, count)


def fields(cls):
    if isinstance(cls, type) and not (cls.__flags__ & IMMUTABLE or isinstance(cls, EnumMeta)):
        return FIELDS
    return None


@is_default_for(type)
@gui(height=None)
def draw_class(input_value: type | None = None, expand=1, editable=True):
    """Edit live class attributes by name. Return (changed, original class)."""
    from meltygui.view.common.dict_view import draw_collection

    if fields(input_value) is None:
        return draw_value(input_value)
    return draw_collection(input_value, expand=expand, editable=editable)
