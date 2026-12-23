"""Inspect a class through the Source owned by its @save(to_code=True) record."""
from meltygui.core.rendering.gui_any import draw_any, is_default_for
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.runtime import app_save
from meltygui.view.common.value_view import draw_value


@is_default_for(type)
@gui(height=None)
def draw_class(input_value: type | None = None, expand=1, editable=True):
    """Edit a @save(to_code=True) class in its Python file. Other classes display read-only.
    Return (changed, original class)."""
    source = app_save.source_for(input_value)
    if source is None:
        return draw_value(input_value)
    changed, _ = draw_any(source, expand=expand, editable=editable)
    return changed, input_value
