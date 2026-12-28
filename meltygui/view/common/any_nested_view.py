"""Keep the saved identity of collections opened with draw_any_nested."""
from meltygui import gui
from meltygui.core.rendering.gui_any import default_for
from meltygui.view.common.dict_view import Tree, _collection, draw_collection


def draw_any_nested(input_value=None, **arguments):
    """Draw the same nested layout as draw_any, preserving earlier collection state."""
    view = default_for(input_value, arguments.get('name'))
    if view is draw_collection:
        view = _nested
    return view(input_value, **arguments)


@gui(scroll=True)
def _nested(input_value: object, tree: Tree = None, expand=1, editable=True, width=0., height=0.,
            scroll_offset=(0., 0.), event=None, cache=None, max_width=None, max_height=None):
    return _collection(input_value, tree, expand, editable, width, height, scroll_offset, event, cache,
                       max_width, max_height)
