"""Edit a live style class with the ordinary value views."""
from meltygui.core.rendering.gui_any import draw_any
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.keyed import attributes, keyed_as


class _Fields:
    def __init__(self, cls):
        self.cls = cls


# Keep class editing local to this view. Other class objects remain leaves.
keyed_as(_Fields, keys=lambda fields: attributes(fields.cls),
         get=lambda fields, key: getattr(fields.cls, key),
         put=lambda fields, key, value: setattr(fields.cls, key, value))


@gui(width=None, height=None)
def style_editor(style_type: type | None = None):
    """Edit the class passed to style(style_type) in place."""
    if style_type is not None:
        changed, _ = draw_any(_Fields(style_type), width=None, height=None)
        return changed, style_type
