"""Drive the note switcher through the native input and cache paths."""
import pytest
from editor_host import Host
from test_tabs_view import boxes

from meltygui.rust import draw_switcher
from meltygui.view.common.tabs_view import draw_tab

TITLES = {'a': 'Groceries', 'b': 'Ideas', 'c': 'Groceries'}


def title(note):
    return TITLES[note]


@pytest.fixture
def show():
    hosts = []

    def open_strip(**arguments):
        host = Host(draw_switcher, left=10.0, top=10.0, label=title, **arguments)
        hosts.append(host)
        host.frame()
        return host

    yield open_strip
    for host in hosts:
        host.close()


def press(host, index):
    x, y, width, height = sorted(boxes(host, draw_tab), key=lambda box: (box[1], box[0]))[index]
    point = (10.0 + x + width / 2, 10.0 + y + height / 2)
    host.frame(point, True)
    result = host.result
    host.frame(point, False)
    host.frame()
    return result


def test_same_titles_switch_by_id(show):
    host = show(input_value='a', options=['a', 'b', 'c'])
    assert len(boxes(host, draw_tab)) == 4          # three tabs and the cross after 'a'
    assert press(host, 3) == (True, 'c')            # the second 'Groceries'
    assert press(host, 0) == (True, 'a')


def test_close_picks_a_neighbour_in_place(show):
    notes = ['a', 'b', 'c']
    host = show(input_value='b', options=notes)
    assert press(host, 2) == (True, 'c') and notes == ['a', 'c']
    assert press(host, 2) == (True, 'a') and notes == ['a']
    assert press(host, 1) == (True, None) and notes == []
    assert host.result == (False, None) and boxes(host, draw_tab) == []


def test_missing_current_and_empty(show):
    assert show().result == (False, None)
    host = show(input_value='gone', options=['a', 'b'])
    assert len(boxes(host, draw_tab)) == 2 and host.result == (False, 'gone')
    assert press(host, 1) == (True, 'b')


def test_narrow_strip_wraps(show):
    host = show(input_value='a', options=['a', 'b', 'c'], width=None)
    top = boxes(host, draw_tab)[-1][1]
    host.frame(width=120)
    assert boxes(host, draw_tab)[-1][1] > top
    assert all(x + w <= 121 for x, y, w, h in boxes(host, draw_tab))


def test_no_idle_runs(show):
    host = show(input_value='a', options=['a', 'b'])
    press(host, 1)
    executor = host.cache.executor
    before = executor.runs
    host.frame()
    assert executor.runs == before
