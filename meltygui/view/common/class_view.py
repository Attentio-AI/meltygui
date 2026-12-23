"""Edit the fields of a class on the class itself."""
from enum import EnumMeta
from weakref import WeakKeyDictionary

from meltygui.core.rendering.gui_any import is_default_for
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.keyed import Keyed
from meltygui.view.common.value_view import draw_value

IMMUTABLE = 1 << 8  # Py_TPFLAGS_IMMUTABLETYPE
SIZES = WeakKeyDictionary()


def names(cls):
    """List public data and nested definitions, skipping descriptors and class aliases."""
    namespace = vars(cls)
    keys = [name for name, value in namespace.items() if not name.startswith('_') and (
        value.__qualname__ == f'{cls.__qualname__}.{name}' if isinstance(value, type)
        else not callable(value) and not hasattr(value, '__get__'))]
    SIZES[cls] = len(namespace), len(keys)
    return keys


def count(cls):
    # Replacing a field leaves the namespace size alone, including during a drag.
    size, visible = SIZES.get(cls, (-1, 0))
    return visible if len(vars(cls)) == size else len(names(cls))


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
