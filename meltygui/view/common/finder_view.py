"""Find one record and select it: a search, the count of matches, and the list, in one pane.

    _, Pick.id = draw_finder(Pick.id, options=IDS, label=title)

The caller owns the selected ID and the IDs to choose from. `label` names an ID and is a module
constant, as `options` is. Typing narrows the list to the records whose title or ID holds the text,
ignoring case; the count beside the search says how many are left. Records that share a title show
their IDs, so the right one can be picked. The search is the pane's own and survives a restart;
each pane passes its own `key=`. Levers: GAP, and the views it is made of (search_box_view.py,
list_view.py).
"""
import meltygui_imgui as imgui

from meltygui.core.conversion.dict_conversion import DictConversion
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.list_view import Matches, draw_list
from meltygui.view.common.search_box_view import draw_search_box
from meltygui.view.common.value_view import PAD, SLATE, box_row, look

GAP = 6.0                       # between the search and its count, and above the list


class Search(DictConversion):
    """The text typed in the search, kept with the pane's session."""
    def __init__(self):
        super().__init__()
        self.query = ''


@gui(listen=())
def tally(input_value: str, width=0.0, height=0.0):
    """The count, dim and right aligned in its room."""
    imgui.dummy(width, height)
    size = imgui.core._box_text(input_value)
    ink = imgui.get_window_draw_list()
    ink.add_text(width - size.x, (height - size.y) * 0.5, look(SLATE).dim, input_value)


@gui(no_save=('matches',))
def draw_finder(input_value: object = None, options=(), label=str, search: Search = None, matches: Matches = None,
                width=0.0):
    """Search the records `options` by title (`label`) or ID and pick one. Returns (changed, ID).
    A selected ID the search hides stays selected."""
    total = len(options)
    room = imgui.core._box_text(f'{total} of {total}').x + PAD
    _, search.query = draw_search_box(search.query, name='search', width=max(0.0, width - room - GAP))
    found = len(matches.of(options, label, search.query))
    imgui.same_line(spacing=GAP)
    tally(f'{found} of {total}', name='count', width=room, height=box_row())
    imgui.dummy(0.0, GAP)
    return draw_list(input_value, name='list', options=options, label=label, search_text=search.query)
