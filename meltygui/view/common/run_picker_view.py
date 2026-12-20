"""Find runs among many, shortlist several, and keep the shortlist while searching.

    _, State.chosen = draw_run_picker(State.chosen, options=runs)

`options` is any iterable of names (a {name: values} dict gives its keys). Typing filters the list;
every word must appear in a name, in any case. The shortlist stays above the list whatever the
search hides, and a run's colour is the one the curves draw it in.
Levers: `GAP`, and `matches` for what a search finds.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.checklist_view import draw_checklist
from meltygui.view.common.chips_view import draw_chips, layout
from meltygui.view.common.series_view import ink
from meltygui.view.common.value_view import SLATE, look, row
from meltygui.rust import draw_str

GAP = 6.
SEARCH = ''               # Font Awesome's magnifier, left of the field


def matches(query, names):
    words = query.lower().split()
    return tuple(name for name in names if all(word in str(name).lower() for word in words))


class Finder:
    """The names a query finds, the same tuple while the options and the query are unchanged."""

    def __init__(self):
        self.key = None
        self.found = ()

    def find(self, options, query):
        if self.key != (options, query):
            self.key = options, query
            self.found = matches(query, tuple(options or ()))
        return self.found


@gui(no_save=('finder', 'room'))
def draw_run_picker(input_value: list, finder: Finder, options=None, query='', room=None, width=0., height=0.,
                    draw_state=None, cache=None):
    """Returns (changed, selection): the list of chosen names, edited in place. The shortlist sits
    under the list, so a press never moves the rows: it only grows the shelf. The chips go where
    their layout says at once; the list takes the new room in the next run (`room`), so the press
    that changed it is not followed by a second run of the list in the same frame."""
    found = finder.find(options, query)
    line = row(1)
    dim = look(SLATE).dim
    draw = imgui.get_window_draw_list()
    icon = imgui.core._box_text(SEARCH).x + GAP
    draw.add_text(0., (line - imgui.core._box_text(SEARCH).y) * .5, dim, SEARCH)
    _, draw_state.query = draw_str(query, name='search', left=icon, top=0., width=width - icon, height=line)
    top = line + GAP
    draw.add_text(0., top, dim, f'{len(found)} of {len(options or ())} runs, {len(input_value or ())} chosen')
    top += line
    _, shelf = layout(input_value, width, color=ink)
    fits = max(height - top - (shelf + GAP if shelf else 0.), line)
    if room is None:
        room = draw_state.room = fits           # the first run
    picked, _ = draw_checklist(input_value, name='list', options=found, color=ink, left=0., top=top,
                               width=width, height=room)
    removed, _ = draw_chips(input_value, name='chips', color=ink, left=0., top=height - shelf, width=width, height=None)
    if fits != room:
        draw_state.room = fits
        cache.wake_next(cache.current)          # the list takes its new room next frame
    return removed or picked, input_value
