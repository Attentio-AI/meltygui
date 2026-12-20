"""Find runs among many and shortlist several: a search field, the shortlist as chips, and the
matching runs as a checklist.

    changed, selection = draw_run_picker(selection, options=runs)

`options` is any mapping or sequence of names; `selection` is a list of names, edited in place.
The search only narrows what the checklist shows: a chosen run stays in the chips and in the list
while it is filtered out. Every word of the search must appear in a name, case aside.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.checklist_view import draw_checklist
from meltygui.view.common.chips_view import draw_chips
from meltygui.view.common.value_view import draw_str

GAP = 6.                        # between the field, the chips and the list


def matches(names, query):
    """The names that hold every word of `query`, in their order."""
    words = query.lower().split()
    return tuple(name for name in names if all(word in str(name).lower() for word in words))


@gui
def draw_run_picker(input_value: list = None, options=(), query='', width=0., height=0., draw_state=None):
    """Returns (changed, selection)."""
    selection = input_value if input_value is not None else []
    searched, query = draw_str(query, name='search')
    if searched:
        draw_state.query = query
    shown = matches(options, query)
    imgui.dummy(0., GAP)
    removed = False
    if selection:
        removed, _ = draw_chips(selection, name='chips')
        imgui.dummy(0., GAP)
    toggled, _ = draw_checklist(selection, name='list', options=shown, height=1e8)
    return (removed or toggled) and input_value is not None, selection
