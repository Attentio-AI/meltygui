"""Drive draw_finder through the native input and cache paths: search, count, pick by ID."""
import pytest
from editor_host import Host

import meltygui.core.windowing.window_constants as glfw
from meltygui.rust import draw_finder
from meltygui.view.common import finder_view
from meltygui.view.common.finder_view import matches

PEOPLE = {'a1': 'Ana Silva', 'a2': 'Ana Silva', 'b1': 'Ben Okafor', 'c1': 'Chloe Novak'}


@pytest.fixture
def show():
    hosts = []

    def open_finder(**arguments):
        host = Host(draw_finder, left=10.0, top=10.0, width=300.0, height=200.0, **arguments)
        hosts.append(host)
        host.frame()
        return host

    yield open_finder
    for host in hosts:
        host.close()


def rect(host, view):
    body = view.__gui_definition__[0]
    graph = host.cache.graph
    return next(graph.rect(node) for node, record in host.cache.records.items() if record[2] is body)


def press_row(host, row):
    x, y, width, height = rect(host, matches)
    from meltygui.view.common.value_view import box_row
    point = (10.0 + x + 20.0, 10.0 + y + (row + 0.5) * box_row())
    result = host.frame(point, True)
    host.frame(point, False)
    return result


def type_query(host, text):
    host.click(10.0 + 20.0, 10.0 + 8.0)
    host.frame(text=text)
    host.frame()
    host.frame()


def test_equal_names_pick_their_own_ids(show):
    host = show(input_value=None, options=PEOPLE, label=str)
    assert press_row(host, 1) == (True, 'a2')
    assert press_row(host, 0) == (True, 'a1')
    assert press_row(host, 0) == (False, 'a1')


def test_typing_narrows_rows_and_count(show):
    host = show(input_value=None, options=PEOPLE, label=str)
    type_query(host, 'ana')
    assert press_row(host, 1) == (True, 'a2')
    assert press_row(host, 2) == (False, 'a2')      # below the two matches: nothing to pick
    type_query(host, ' b1')                          # no row holds both words
    assert press_row(host, 0) == (False, 'a2')


def test_arrows_move_the_pick_after_a_press(show):
    host = show(input_value=None, options=('x', 'y', 'z'))
    press_row(host, 0)
    host.frame(keys=[(glfw.KEY_DOWN, 0)])
    assert host.result == (True, 'y')
    host.frame(keys=[(glfw.KEY_END, 0)])
    assert host.result == (True, 'z')


def test_empty_options_and_missing_pick(show):
    host = show(input_value='gone', options={})
    assert host.result == (False, 'gone')
    assert press_row(host, 0) == (False, 'gone')


def test_idle_frames_run_no_body(show, monkeypatch):
    host = show(input_value='a2', options=PEOPLE, label=str)
    runs = []
    for name in ('stale', 'where'):
        method = getattr(finder_view.Index, name)
        monkeypatch.setattr(finder_view.Index, name, lambda self, *a, m=method, n=name: runs.append(n) or m(self, *a))
    for _ in range(5):
        host.frame()
    assert runs == []
    press_row(host, 0)
    assert 0 < runs.count('where') <= 2 and 0 < runs.count('stale') <= 2
