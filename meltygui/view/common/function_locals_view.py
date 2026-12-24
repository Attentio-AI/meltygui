"""Edit a live function's parameters, locals or lambda expression in memory."""
from types import FunctionType

from meltygui.core.rendering.gui_any import is_default_for
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.keyed import Keyed
from meltygui.core.runtime.paths import module_file
from meltygui.view.common.value_view import draw_value


def rows(function):
    """The live parameters and either the locals or the lambda's expression."""
    from meltygui.model.function_model import live

    return live(function) or {}


def _put(function, key, value):
    rows(function)[key] = value


# A closed row asks only for the count. Only a lambda has an editable top-level value.
CODE = Keyed(lambda function: list(rows(function)), lambda function, key: rows(function)[key], count=lambda function: 2)
_LAMBDA = Keyed(CODE.keys, CODE.get, _put, CODE.count)


def coded(function):
    """Read a function written in a Python file by keys."""
    if isinstance(function, FunctionType) and (module_file(function) or '').endswith(('.py', '.pyw')):
        return _LAMBDA if function.__name__ == '<lambda>' else CODE
    return None


@is_default_for(FunctionType)
@gui(height=None)
def draw_function_locals(input_value: FunctionType | None = None, expand=1, editable=True):
    """Edit a function's parameters and locals or expression. Return (changed, original function)."""
    from meltygui.view.common.dict_view import draw_collection

    if coded(input_value) is None:
        return draw_value(input_value)
    return draw_collection(input_value, expand=expand, editable=editable)
