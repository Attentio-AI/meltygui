"""Drive the example note switcher: pick, close the current note, equal titles, empty list."""
import runpy
from pathlib import Path

import pytest
from editor_host import Host

from meltygui.rust import draw_button, draw_tab

view = runpy.run_path(str(Path(__file__).parents[1] / 'examples/switcher_view.py'))['draw_switcher']
TITLES = {1: 'Groceries', 2: 'Groceries', 3: 'Ideas'}


@pytest.fixture
def show():
    hosts = []

    def open_switcher(**arguments):
        host = Host(view, left=10.0, top=10.0, label=TITLES.get, **arguments)
        hosts.append(host)
        host.frame()
        return host

    yield open_switcher
    for host in hosts:
        host.close()


def boxes(host, kind):
    body = kind.__gui_definition__[0]
    graph = host.cache.graph
    return [graph.rect(node) for node, record in host.cache.records.items() if record[2] is body]


def press(host, kind, index=0):
    x, y, width, height = boxes(host, kind)[index]
    point = (10.0 + x + width / 2, 10.0 + y + height / 2)
    result = host.frame(point, True)
    host.frame(point, False)
    host.arguments['input_value'] = result[1]
    host.frame()
    return result


def test_equal_titles_are_separate_tabs(show):
    host = show(input_value=1, options=[1, 2, 3])
    assert press(host, draw_tab, 1) == (True, 2)


def test_close_selects_the_neighbour_in_place(show):
    notes = [1, 2, 3]
    host = show(input_value=2, options=notes)
    assert press(host, draw_button) == (True, 3) and notes == [1, 3]
    assert press(host, draw_button) == (True, 1) and notes == [1]
    assert press(host, draw_button) == (True, None) and notes == []
    assert not boxes(host, draw_button) and not boxes(host, draw_tab)


def test_missing_selection_has_no_close(show):
    host = show(input_value=None, options=[1, 2])
    assert host.result == (False, None) and not boxes(host, draw_button)
    assert press(host, draw_tab, 0) == (True, 1)
    assert boxes(host, draw_button)


def test_no_idle_runs(show):
    host = show(input_value=1, options=[1, 2, 3])
    press(host, draw_button)
    executor = host.cache.executor
    before = executor.runs
    host.frame()
    assert executor.runs == before
