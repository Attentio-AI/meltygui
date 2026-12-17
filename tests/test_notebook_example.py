"""examples/notebook.py: open notes from the finder, search again, and close one while the others stay."""
import importlib.util
import sys
from pathlib import Path

import pytest

from editor_host import Host

spec = importlib.util.spec_from_file_location('notebook', Path(__file__).parents[1] / 'examples/notebook.py')
notebook = sys.modules['notebook'] = importlib.util.module_from_spec(spec)
spec.loader.exec_module(notebook)
Notebook = notebook.Notebook


@pytest.fixture
def host():
    Notebook.open, Notebook.shown, Notebook.split = (), None, []
    made = Host(notebook.notebook)
    made.frame()
    yield made
    made.close()


def placed(host, node):
    """(left, top, width, height) of `node` in the window: rects are relative to the parent's."""
    left, top, width, height = host.cache.graph.rect(node)
    parent = host.cache.graph.parent(node)
    while parent:
        x, y, _, _ = host.cache.graph.rect(parent)
        left, top, parent = left + x, top + y, host.cache.graph.parent(parent)
    return left, top, width, height


def views(host, name):
    """Where each view drawn by the function called `name` is, left to right, top to bottom."""
    nodes = [node for node, record in host.cache.records.items() if record[2].__name__ == name]
    return sorted((placed(host, node) for node in nodes), key=lambda found: (found[1], found[0]))


def press(host, found, x=10.0):
    left, top, _, height = found
    host.click(left + x, top + height * 0.5)


def row(host, at):
    """The finder's row `at`, counted from the top of what it shows."""
    return views(host, 'entry')[at]


def test_notes_stay_open_through_a_search_and_close_one_at_a_time(host):
    press(host, row(host, 0))
    press(host, row(host, 2))
    assert Notebook.open == (1000, 1002) and Notebook.shown == 1002
    press(host, views(host, 'draw_search_box')[0], x=80.0)     # into the field, right of Clear
    host.frame(text='1005')
    host.frame()
    assert Notebook.open == (1000, 1002)            # a search closes nothing
    press(host, row(host, 0))
    assert Notebook.open == (1000, 1002, 1005) and Notebook.shown == 1005
    press(host, row(host, 0))                       # the note shown again: no second tab
    assert Notebook.open == (1000, 1002, 1005)
    press(host, views(host, 'draw_tabs')[0])                  # the first tab
    assert Notebook.shown == 1000
    press(host, max(views(host, 'draw_button')))             # Close, right of the finder's Clear
    host.frame()
    assert Notebook.open == (1002, 1005) and Notebook.shown == 1002


def test_closing_the_last_note_leaves_none_shown():
    assert notebook.closed(((7,), 7)) == ((), None)
    assert notebook.closed(((1, 2, 3), 3)) == ((1, 2), 2)
    assert notebook.opened(((1, 2), 1), 2) == ((1, 2), 2)
