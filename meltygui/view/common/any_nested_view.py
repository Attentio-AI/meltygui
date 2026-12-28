"""An alternative to draw_any with an ImGui layout scope per open collection."""
from meltygui import gui, imgui
from meltygui.core.rendering.gui_any import default_for
from meltygui.core.styling.relative_style import perimeter
from meltygui.view.common.dict_view import Tree, _collection, branch_keys


def draw_any_nested(input_value=None, **arguments):
    """Like draw_any, with a layout scope for each collection's children.
    For example, margin=[5, (6, 0, 0, 0)] adds six pixels on the left at each level."""
    view = default_for(input_value, arguments.get('name'))
    if branch_keys(input_value, view) is not None:
        view = _nested
    return view(input_value, **arguments)


@gui(scroll=True)
def _nested(input_value: object, tree: Tree = None, expand=1, editable=True, width=0., height=0.,
            scroll_offset=(0., 0.), event=None, cache=None, max_width=None, max_height=None):
    # Wrapped axes receive the available space before the panel's limits.
    if max_width is not None:
        width = min(width, max_width)
    if max_height is not None:
        height = min(height, max_height)
    scopes = _Scopes(width)
    try:
        return _collection(input_value, tree, expand, editable, width, height, scroll_offset, event, cache, scopes)
    finally:
        scopes.leave_to(0)


class _Scopes:
    """Keep the open path to the visible row, including ancestors above the viewport."""

    def __init__(self, width):
        self.parents = []
        self.start, self.end, self.sides = 0., width, perimeter()

    def enter(self, node):
        imgui.push_id(node.name)
        self.parents.append((self.start, self.end, self.sides))
        left, _, right, _ = self.sides
        self.start += left
        self.end -= right
        self.sides = perimeter()

    def leave_to(self, depth):
        while len(self.parents) > depth:
            imgui.pop_id()
            self.start, self.end, self.sides = self.parents.pop()
