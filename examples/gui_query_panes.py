"""Find files in three panes: each pane's query strip filters its list as you type.

    .venv/bin/python examples/gui_query_panes.py

Each pane is a saved search dropdown, `draw_query` (view/common/query_view.py) and the files of
this checkout whose path holds the query. Pick a saved search to replace a pane's query, type to
refine it, Clear to see every file again. The queries and the split are `Browser`, kept in
Browser.pkl beside this file.
- `pane`: the strip and the list, one per column, keyed by the column.
- `files`: a scroll view that paints only the rows in sight, the match lit in each.
- `Found`: the matches of the last query, found again only when the query changes.
"""
import os

from meltygui import columns, gui, imgui, os_window, save
from meltygui.rust import draw_dropdown, draw_query
from meltygui.view.common.value_view import SLATE, look

# Levers: what is searched, the saved searches, sizes in logical pixels.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # this checkout
SKIP = {'.git', '.venv', '__pycache__', 'node_modules', 'target', 'build'}
PANES = ('one', 'two', 'three')
SAVED = {'Views': '_view.py', 'Tests': 'tests/test_', 'Docs': '.md', 'Examples': 'examples/'}
PICKER = 110.0                  # the saved search dropdown's width
SPACE = 6.0                     # room above and below the text of a row
PAD = 8.0                       # left of a row's text


def walk(root):
    """The paths under `root`, relative to it: a few milliseconds for this checkout."""
    found = []
    for folder, inner, names in os.walk(root):
        inner[:] = sorted(name for name in inner if name not in SKIP and not name.startswith('.'))
        found += [os.path.relpath(os.path.join(folder, name), root) for name in sorted(names)]
    return tuple(found)


FILES = walk(ROOT)


@save
class Browser:
    queries = {'one': '_view.py', 'two': 'tests/test_', 'three': ''}
    split = []


def unsaved(query):
    """What the dropdown says while the query is none of the saved ones."""
    return 'Saved'


class Found:
    """The paths that hold a query, ignoring case: found again only when the query changes."""

    def __init__(self):
        self.query = None
        self.paths = ()

    def match(self, paths, query):
        if query != self.query:
            needle = query.lower()
            self.paths = [path for path in paths if needle in path.lower()]
            self.query = query
        return self.paths


@gui(listen=())
def end(input_value):
    """Nothing: placed at the last row, it gives the list its scroll range."""


@gui(scroll=True, no_save=('found',))
def files(input_value: tuple, found: Found, search_text='', width=0.0, height=0.0, scroll_offset=(0.0, 0.0),
          event=None):
    """The paths of `input_value` that hold `search_text`. Only the rows in sight are painted, so a
    scroll runs this body and nothing else."""
    event.scrolled()                # asked on every run: a scroll runs this view
    shown = found.match(input_value, search_text)
    table = look(SLATE)
    draw_list = imgui.get_window_draw_list()
    line = imgui.get_text_line_height() + 2.0 * SPACE
    top = scroll_offset[1]
    first = int(top // line)
    needle = len(search_text)
    for at in range(first, min(first + int(height // line) + 2, len(shown))):
        path = shown[at]
        y = at * line - top
        start = path.lower().find(search_text.lower())
        if needle:
            left = PAD + imgui.calc_text_size(path[:start]).x
            right = PAD + imgui.calc_text_size(path[:start + needle]).x
            draw_list.add_rect_filled(left, y + 2.0, right, y + line - 2.0, table.select, 3.0)
        draw_list.add_text(PAD, y + SPACE, table.text, path)
    count = f'{len(shown)} of {len(input_value)}'
    wide = imgui.calc_text_size(count).x
    draw_list.add_rect_filled(width - wide - 2.0 * PAD, height - line, width, height, table.field, 3.0)
    draw_list.add_text(width - PAD - wide, height - line + SPACE, table.dim, count)
    end(None, name='end', left=0.0, top=max(len(shown) - 1, 0) * line, width=1.0, height=line)


@gui(listen=())
def pane(input_value: str):
    """A saved search, the query strip and the files it finds. Returns the pane's query."""
    picked, query = draw_dropdown(input_value, choices=SAVED, label=unsaved, width=PICKER)
    imgui.same_line()
    _, query = draw_query(query)
    files(FILES, name='files', search_text=query)
    return query != input_value, query


@os_window(min_width=480, min_height=240)
def gui_query_panes():
    with columns(PANES, sizes=Browser.split or None, mins=200) as layout:
        for key in PANES:
            with layout.cell(key):
                _, Browser.queries[key] = pane(Browser.queries[key], key=key)
        Browser.split[:] = layout.sizes()
