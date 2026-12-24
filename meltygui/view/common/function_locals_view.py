"""Edit the parameters and locals of a live function in memory."""
from types import FunctionType

from meltygui.core.rendering.gui_any import is_default_for
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.keyed import Keyed
from meltygui.core.runtime.paths import module_file
from meltygui.view.common.value_view import draw_value


def rows(function):
    """Its 'parameters' and 'locals' as Source reads them, written to the function alone."""
    from meltygui.model.function_model import live

    return live(function) or {}


# (A closed row asks only `count`: the file is read when the rows are.)
CODE = Keyed(lambda function: list(rows(function)), lambda function, key: rows(function)[key], count=lambda function: 2)


def coded(function):
    """Read a function written in a Python file by keys. A lambda has no rows."""
    if (isinstance(function, FunctionType) and function.__name__ != '<lambda>'
            and (module_file(function) or '').endswith(('.py', '.pyw'))):
        return CODE
    return None


@is_default_for(FunctionType)
@gui(height=None)
def draw_function_locals(input_value: FunctionType | None = None, expand=1, editable=True):
    """Edit the parameters and locals of a live function. Return (changed, original function)."""
    from meltygui.view.common.dict_view import draw_collection

    if coded(input_value) is None:
        return draw_value(input_value)
    return draw_collection(input_value, expand=expand, editable=editable)
