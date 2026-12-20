"""Drive draw_list through the native input and cache paths: 10,000 records whose titles repeat."""
from collections import namedtuple

import pytest
from editor_host import Host

import meltygui.core.windowing.window_constants as glfw
from meltygui.rust import draw_list
from meltygui.view.common.value_view import box_row

Record = namedtuple('Record', 'title owner')
RECORDS = {n: Record(('Amber', 'Basil', 'Cedar')[n % 3], f'owner {n}') for n in range(10_000)}
LEFT = TOP = 10.0


def title(record):
    return record.title


@pytest.fixture
def show():
    hosts = []

    def open_list(**arguments):
        host = Host(draw_list, left=LEFT, top=TOP, width=300.0, height=200.0, **arguments)
        hosts.append(host)
        host.frame()
        return host

    yield open_list
    for host in hosts:
        host.close()


def press(host, row, **arguments):
    """A press on `row`, after a frame that passes `arguments`: input runs with the last ones."""
    host.frame(**arguments)
    return press_at(host, TOP + (row + 0.5) * box_row(), **arguments)


def press_at(host, y, **arguments):
    point = (LEFT + 50.0, y)
    host.frame(point, True, **arguments)
    result = host.result
    host.frame(point, False, **arguments)
    return result


def test_equal_titles_pick_by_id(show):
    host = show(input_value=None, options=RECORDS, label=title)
    assert press(host, 3) == (True, 3)
    assert press(host, 0) == (True, 0)
    assert press(host, 0) == (False, 0)


def test_search_keeps_matching_rows_and_ids(show):
    host = show(input_value=None, options=RECORDS, label=title, search_text='cedar')
    assert press(host, 1, search_text='cedar') == (True, 5)
    assert press(host, 0, search_text='basil 9997') == (True, 9997)
    assert press(host, 0, search_text='nothing') == (False, 9997)


def test_wheel_and_keys_scroll_and_move_the_pick(show):
    host = show(input_value=0, options=RECORDS, label=title)
    point = (LEFT + 50.0, TOP + 0.5 * box_row())
    host.frame(point, wheel=-10.0)
    assert press(host, 0) == (True, 30)
    host.frame(keys=[(glfw.KEY_DOWN, 0)])
    assert host.result == (True, 31)
    host.frame(keys=[(glfw.KEY_END, 0)])
    assert host.result == (True, 9999)


def test_search_scrolls_to_the_pick(show):
    host = show(input_value=9000, options=RECORDS, label=title, search_text='x')
    host.frame(search_text='')
    assert press_at(host, TOP + 100.0) == (False, 9000)


def test_empty_options_and_sequences(show):
    assert show().result == (False, None)
    assert show(input_value=7, options={}).result == (False, 7)
    host = show(input_value='b', options=('a', 'b', 'b'))
    assert press(host, 0) == (True, 'a')


def test_no_idle_runs(show):
    host = show(input_value=0, options=RECORDS, label=title)
    press(host, 2)
    host.frame()
    executor = host.cache.executor
    before = executor.runs
    for _ in range(3):
        host.frame()
    assert executor.runs == before
