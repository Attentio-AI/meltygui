"""Trial beside examples/finder.py: the same records, searched without a field. The pane takes the
keyboard: type anywhere to search, Backspace and Escape to edit it, Up and Down to choose among the
matches, with no press to move from the search to the list.

    .venv/bin/python examples/finder_typeahead.py

Run examples/finder.py for the comparison. It keeps its choice in Chosen.pkl, apart from Pick.pkl.
"""
import meltygui.core.windowing.window_constants as glfw
from meltygui import gui, os_window, save
from meltygui.rust import draw_list, draw_text
from meltygui.view.common.finder_view import count
from meltygui.view.common.list_view import Matches

from finder import PEOPLE, name


@save
class Chosen:
    id = None


@gui(no_save=('matches', 'taken'))
def typeahead(input_value, options=(), label=str, query='', matches=None, taken=False,
              width=0.0, height=0.0, draw_state=None, cache=None, event=None):
    """A finder whose search is typed into the pane itself. Returns (True, id) on a new choice."""
    keys, typed = event.keys(), event.text()
    if not taken:                                       # the keyboard, once, so typing works at once
        cache.focus.take(cache.current)
        draw_state.taken = True
    searched = query + typed
    if matches is None or not matches.fits(options, label, searched):
        matches = Matches(options, label, searched)
    value = input_value
    for key, mods in keys:
        if key == glfw.KEY_BACKSPACE:
            searched = searched[:-1]
        elif key == glfw.KEY_ESCAPE:
            searched = ''
        elif key in (glfw.KEY_DOWN, glfw.KEY_UP) and matches.rows:
            at = matches.where.get(value, -1) + (1 if key == glfw.KEY_DOWN else -1)
            value = matches.rows[min(max(at, 0), len(matches.rows) - 1)][0]
    if not matches.fits(options, label, searched):
        matches = Matches(options, label, searched)
    draw_state.query, draw_state.matches = searched, matches
    draw_text(f'{searched or "Type to search"}    {count(len(matches.rows), len(options))}', name='search',
              height=None)
    _, value = draw_list(value, name='list', options=options, label=label, search_text=searched, matches=matches)
    return value != input_value, value


def finder_typeahead():
    person = PEOPLE.get(Chosen.id)
    draw_text(f"{person['name']}, team {person['team']} (ID {Chosen.id})" if person else 'Nothing chosen',
              name='chosen')
    _, Chosen.id = typeahead(Chosen.id, options=PEOPLE, label=name)


if __name__ == '__main__':
    os_window(min_width=280, min_height=200)(finder_typeahead)
