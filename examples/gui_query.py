"""Panes of a file browser, each filtered by a query of its own: the example of `draw_query`.

    .venv/bin/python examples/gui_query.py

Each pane lists the files of the meltygui checkout (`FOLDER`) that hold every word of its query.
Type in a pane's field and its list follows each keystroke; Clear empties it. The dropdown before the
field holds the saved searches (`Browser.saved`): picking one replaces that pane's query.
The queries and the saved searches are the app's (`Browser`, kept in Browser.pkl beside this file),
the split between the panes is the window's session.

- `Files`: the listing, walked once on a thread; every pane that read it is woken when it lands.
- `matches`: what a query lets through. Change it for globs or fuzzy matching.
- `pane`: the saved searches, `draw_query` and the results of one pane.
- `results`, `entry`: a scroll list that declares only the rows in view.
"""
import os
import threading
from pathlib import Path

import meltygui
from meltygui import columns, gui, imgui, os_window, save
from meltygui.core.rendering.gui_readers import Readers
from meltygui.rust import draw_dropdown, draw_query
from meltygui.view.common.value_view import look, row, PAD, SLATE

# Levers
FOLDER = Path(meltygui.__file__).resolve().parent.parent     # what every pane lists
SKIP = {'.git', '.venv', '__pycache__', 'node_modules', 'target'}   # folders left out of the listing
PANES = ('left', 'middle', 'right')                             # one pane per key, side by side
SAVED_WIDTH = 120.0             # the saved searches' dropdown
NARROWEST = 260.0               # a pane's least width: the dropdown, Clear and room to type
GAP = 4.0                       # between the row of controls and the results


@save
class Browser:
    """The app's model: each pane's query, and the saved searches as {name: query}."""
    queries = {'left': '', 'middle': '.md', 'right': 'view .py'}
    saved = {'Python': '.py', 'Docs': '.md', 'Views': 'view .py', 'Tests': 'tests/ test_'}


class Files:
    """The paths under `folder`, relative, sorted: walked once on a thread. A view that reads
    them (`read`) runs again when they land."""

    def __init__(self, folder):
        self.folder = folder
        self.paths = ()
        self.lowered = ()               # `paths` in lower case, for `matches`
        self.readers = Readers()
        self.started = False

    def read(self):
        self.readers.note()
        if not self.started:
            self.started = True
            threading.Thread(target=self.walk, name='files', daemon=True).start()
        return self

    def walk(self):
        found = []
        for at, folders, names in os.walk(self.folder):
            folders[:] = sorted(name for name in folders if name not in SKIP and not name.startswith('.'))
            base = os.path.relpath(at, self.folder)
            for name in sorted(names):
                found.append(name if base == '.' else f'{base}/{name}')
        self.paths = tuple(found)
        self.lowered = tuple(path.lower() for path in found)
        self.readers.wake()


FILES = Files(FOLDER)


def matches(query, lowered):
    """Whether every word of `query` is in the path `lowered`, in any case."""
    return all(word in lowered for word in query.lower().split())


def saved_title(query):
    """What the dropdown shows for a query that is no saved search."""
    return 'Saved'


@gui(listen=())
def entry(input_value: str, width=0.0, height=0.0):
    """One path: its folder dim, its name bright."""
    table = look(SLATE)
    folder, _, name = input_value.rpartition('/')
    draw_list = imgui.get_window_draw_list()
    y = (height - imgui.get_text_line_height()) * 0.5
    draw_list.push_clip_rect(0.0, 0.0, width, height, True)
    x = PAD
    if folder:
        folder += '/'
        draw_list.add_text(x, y, table.dim, folder)
        x += imgui.calc_text_size(folder).x
    draw_list.add_text(x, y, table.text, name)
    draw_list.pop_clip_rect()


@gui(listen=())
def end(input_value):
    """Nothing: its place under the last row gives the list its scroll range."""


@gui(scroll=True)
def results(input_value: tuple, width=0.0, height=0.0, scroll_offset=(0.0, 0.0), event=None):
    """The paths, one `entry` each; only the rows in view are declared."""
    event.scrolled()                    # asked on every run: a scroll runs this view
    step = row()
    first = int(scroll_offset[1] // step)
    last = min(len(input_value), first + int(height // step) + 2)
    for at in range(first, last):
        entry(input_value[at], key=input_value[at], left=0.0, top=at * step, width=width, height=step)
    end(None, name='end', left=0.0, top=max(len(input_value) - 1, 0) * step, width=1.0, height=step)


@gui(listen=())
def pane(input_value: str, saved: dict = None, files: Files = None, width=0.0, height=0.0):
    """One pane's query: the saved searches, the field, and the paths it lets through."""
    picked, choice = draw_dropdown(input_value, name='saved', choices=saved, label=saved_title, width=SAVED_WIDTH)
    query = input_value
    if picked:
        query = choice
    imgui.same_line()
    _, query = draw_query(query, name='query')
    listing = files.read()
    shown = tuple(path for path, lowered in zip(listing.paths, listing.lowered) if matches(query, lowered))
    imgui.dummy(0.0, GAP)
    results(shown, name='results', width=1e8, height=1e8)
    return query != input_value, query


@os_window(min_width=len(PANES) * NARROWEST, min_height=240)
def file_browser(split: list):
    with columns(PANES, sizes=split or None, mins=NARROWEST) as layout:
        for key in PANES:
            with layout.cell(key):
                _, Browser.queries[key] = pane(Browser.queries[key], key=key, saved=Browser.saved, files=FILES)
        split[:] = layout.sizes()
