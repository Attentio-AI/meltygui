"""The `@gui` views: the defaults `draw_any` draws a value with (`@is_default_for` above `@gui`) and
the common widgets (button, dropdown, context menu, editor, tiles).

Add views here as <thing>_view.py and run stubs.py to publish their names.
Modules load on first use.
"""
import importlib


def __getattr__(name):
    path = f'{__name__}.{name}'
    try:
        return importlib.import_module(path)
    except ModuleNotFoundError as error:
        if error.name != path:
            raise
        raise AttributeError(f'{__name__} has no {name!r}') from None
