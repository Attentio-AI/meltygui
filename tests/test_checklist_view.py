"""Drive the public checklist through the native input and cache paths."""
import time

import pytest
from editor_host import Host

from meltygui.view.common.checklist_view import draw_check, draw_checklist
from meltygui.view.common.series_view import ink

NAMES = tuple(f'run{i}' for i in range(8))


@pytest.fixture
def show():
    hosts = []

    def open_list(**arguments):
        arguments.setdefault('width', 240.0)
        arguments.setdefault('height', 400.0)
        host = Host(draw_checklist, left=10.0, top=10.0, **arguments)
        hosts.append(host)
        host.frame()
        return host

    yield open_list
    for host in hosts:
        host.close()


def boxes(host, view=draw_check):
    body = view.__gui_definition__[0]
    graph = host.cache.graph
    return [graph.rect(node) for node, record in host.cache.records.items() if record[2] is body]


def press(host, index, shift=False):
    x, y, width, height = sorted(boxes(host), key=lambda b: b[1])[index]
    point = (10.0 + x + width / 2, 10.0 + y + height / 2)
    executor = host.cache.executor
    executor.end_frame()
    host.io.key_shift = shift
    result = host.frame(point, True)
    assert not executor.end_frame()
    host.io.key_shift = False
    host.frame(point, False)
    assert not executor.end_frame()
    return result


def test_toggle_keeps_the_list(show):
    picked = []
    host = show(input_value=picked, options=NAMES, color=ink)
    changed, result = press(host, 2)
    assert changed and result is picked and picked == ['run2']
    changed, result = press(host, 2)
    assert changed and result is picked and picked == []
    assert host.result == (False, [])


def test_shift_selects_the_range(show):
    picked = []
    host = show(input_value=picked, options=NAMES)
    press(host, 5)
    press(host, 2, shift=True)
    assert sorted(picked) == ['run2', 'run3', 'run4', 'run5']
    press(host, 7, shift=True)
    assert set(picked) >= {'run2', 'run7'} and len(picked) == 6


def test_hidden_values_survive(show):
    picked = ['gone', 'run1']
    host = show(input_value=picked, options=NAMES[:4])
    press(host, 0)
    press(host, 1)
    assert picked == ['gone', 'run0']


def test_dict_options(show):
    picked = []
    host = show(input_value=picked, options={'One': 1, 'Two': 2})
    press(host, 1)
    assert picked == [2]


def test_empty_options(show):
    picked = ['x']
    host = show(input_value=picked, options=())
    assert host.result == (False, picked) and not boxes(host) and picked == ['x']


def test_none_selection_is_read_only(show):
    host = show(input_value=None, options=NAMES)
    assert press(host, 1) == (False, None)


def test_rebuilt_options_keep_the_pressed_row(show):
    def points():
        return [(i, i + 1) for i in range(3)]

    picked = []
    host = show(input_value=picked, options=points())
    x, y, width, height = sorted(boxes(host), key=lambda b: b[1])[1]
    point = (10.0 + x + width / 2, 10.0 + y + height / 2)
    executor = host.cache.executor
    executor.end_frame()
    assert host.frame(point, True, options=points()) == (True, picked)
    assert not executor.end_frame()
    host.frame(point, False, options=points())
    assert picked == [(1, 2)]


def test_only_rows_in_view_are_called(show):
    start = time.perf_counter()
    host = show(input_value=[], options=[f'r{i}' for i in range(10000)])
    assert len(boxes(host)) < 40
    print(f'10000 options, first frame {time.perf_counter() - start:.3f}s')
    start = time.perf_counter()
    host.frame()
    print(f'10000 options, next frame {time.perf_counter() - start:.3f}s')


def test_no_idle_runs(show):
    host = show(input_value=[], options=('A', 'B'))
    press(host, 1)
    host.frame()
    executor = host.cache.executor
    before = executor.runs
    host.frame()
    assert executor.runs == before
