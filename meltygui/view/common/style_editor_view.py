"""Edit a live style class with the ordinary value views."""
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.class_view import draw_class


@gui(width=None, height=None)
def style_editor(style_type: type | None = None):
    """Edit the class passed to style(style_type) in place."""
    if style_type is not None:
        return draw_class(style_type, width=None, height=None)
