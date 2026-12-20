"""Idea on top of search_box.py: the search box says how many matched, so an empty list reads as
"0" rather than as nothing loaded.

    .venv/bin/python examples/search_box_count.py

    changed, query = draw_search_box(query, found=len(matches), key='left')

Type in either pane: the list below filters on every keystroke. Clear empties the search, also
while you are typing. A saved search under the field loads into its pane, even mid-edit. Each pane
keeps its own query in `CountedSearches` (CountedSearches.pkl beside this file).
"""
import builtins
import keyword

from meltygui import columns, gui, imgui, os_window, save
from meltygui.rust import draw_button, draw_str

NAMES = sorted(set(dir(builtins)) | set(keyword.kwlist))   # what the panes filter
SAVED = ('Error', 'is', 'str')                              # saved searches each pane can load
ROW = 22.0                                                  # one result line
DIM = (.6, .66, .72, 1.)                                    # the count
NONE = (1., .45, .3, 1.)                                    # the count when nothing matched


@gui(height=None)
def draw_search_box(input_value: str, found=None):
    """One line of search text with a Clear button and, when `found` is given, the match count."""
    clear, _ = draw_button('Clear', width=None, name='clear')
    imgui.same_line()
    if found is not None:
        imgui.align_text_to_frame_padding()
        imgui.text_colored(f'{found:>4}', *(DIM if found else NONE))
        imgui.same_line()
    _, query = draw_str(input_value, name='query')
    if clear:
        query = ''
    return query != input_value, query


@gui(listen=(), height=ROW)
def hit(input_value: str):
    imgui.text(input_value)


def matching(query):
    needle = query.casefold()
    return tuple(n for n in NAMES if needle in n.casefold())


@gui(scroll=True)
def hits(input_value: str, width=0.0):
    for index, name in enumerate(matching(input_value)):
        hit(name, key=name, left=0, top=index * ROW, width=width)


@gui
def pane(input_value: str):
    changed, query = draw_search_box(input_value, found=len(matching(input_value)))
    for saved in SAVED:
        load, _ = draw_button(saved, width=None, key=saved)
        imgui.same_line()
        if load:
            query = saved
    imgui.new_line()
    hits(query)
    return query != input_value, query


@save
class CountedSearches:
    left = ''
    right = 'Error'


@os_window(name='Search box with count', app_id='meltygui-search-box-count', width=720, height=520)
def app():
    with columns(('left', 'right'), padding=8) as panes:
        with panes.cell('left'):
            _, CountedSearches.left = pane(CountedSearches.left, key='left')
        with panes.cell('right'):
            _, CountedSearches.right = pane(CountedSearches.right, key='right')
