"""A one line search with a Clear button, filtering two panes as you type.

    .venv/bin/python examples/search_box.py

    changed, query = draw_search_box(query, key='left')

Type in either pane: the list below filters on every keystroke. Clear empties the search, also
while you are typing. A saved search under the field loads into its pane, even mid-edit. Each pane
keeps its own query in `Searches` (Searches.pkl beside this file).
"""
import builtins
import keyword

from meltygui import columns, gui, imgui, os_window, save
from meltygui.rust import draw_button, draw_str

NAMES = sorted(set(dir(builtins)) | set(keyword.kwlist))   # what the panes filter
SAVED = ('Error', 'is', 'str')                              # saved searches each pane can load
ROW = 22.0                                                  # one result line


@gui(height=None)
def draw_search_box(input_value: str):
    """One line of search text with a Clear button. Returns (changed, query) on every keystroke."""
    clear, _ = draw_button('Clear', width=None, name='clear')
    imgui.same_line()
    _, query = draw_str(input_value, name='query')
    if clear:
        query = ''
    return query != input_value, query


@gui(listen=(), height=ROW)
def hit(input_value: str):
    imgui.text(input_value)


@gui(scroll=True)
def hits(input_value: str, width=0.0):
    needle = input_value.casefold()
    for index, name in enumerate(n for n in NAMES if needle in n.casefold()):
        hit(name, key=name, left=0, top=index * ROW, width=width)


@gui
def pane(input_value: str):
    changed, query = draw_search_box(input_value)
    for saved in SAVED:
        load, _ = draw_button(saved, width=None, key=saved)
        imgui.same_line()
        if load:
            query = saved
    imgui.new_line()
    hits(query)
    return query != input_value, query


@save
class Searches:
    left = ''
    right = 'Error'


@os_window(name='Search box', app_id='meltygui-search-box', width=720, height=520)
def app():
    with columns(('left', 'right'), padding=8) as panes:
        with panes.cell('left'):
            _, Searches.left = pane(Searches.left, key='left')
        with panes.cell('right'):
            _, Searches.right = pane(Searches.right, key='right')
