"""`draw_list` (view/common/list_view.py): picking one ID among rows whose titles repeat."""
import time

import pytest
from editor_host import Host

from meltygui.rust import draw_list
from meltygui.view.common.list_view import item

RECORDS = {f'R-{n:05d}': ('Invoice', 'Report')[n % 2] for n in range(10_000)}
IDS = tuple(RECORDS)
LEFT, TOP = 10.0, 10.0


def title(id):
    return RECORDS[id]


@pytest.fixture
def show():
    hosts = []

    def open_list(**arguments):
        arguments.setdefault('options', IDS)
        arguments.setdefault('label', title)
        host = Host(draw_list, left=LEFT, top=TOP, width=300.0, height=200.0, **arguments)
        hosts.append(host)
        host.frame()
        return host
    yield open_list
    for host in hosts:
        host.close()


def rows(host):
    """[(tag, (x, y, width, height))] of the rows in view, top first, where they show in the host."""
    body = item.__gui_definition__[0]
    graph, states = host.cache.graph, host.cache.states
    found = [(states[node].tag, (*host.cache.position(node), *graph.rect(node)[2:]))
             for node, record in host.cache.records.items() if record[2] is body and graph.visible(node)]
    return sorted(found, key=lambda found: found[1][1])


def press(host, row):
    x, y, width, height = row[1]
    point = (x + width / 2, y + height / 2)
    result = host.frame(point, True)
    host.frame(point, False)
    return result


def test_equal_titles_pick_their_own_id(show):
    host = show(input_value=None)
    shown = rows(host)
    assert [tag for tag, _ in shown[:3]] == ['R-00000', 'R-00001', 'R-00002']
    assert press(host, shown[2]) == (True, 'R-00002')
    assert press(host, shown[4]) == (True, 'R-00004')       # the same title, the other ID
    assert press(host, shown[4]) == (False, 'R-00004')


def test_search_matches_titles_and_ids(show):
    host = show(input_value='R-00007', search_text='r-0000')
    assert [tag for tag, _ in rows(host)] == [f'R-0000{n}' for n in range(10)]
    host.frame(search_text='REPORT')
    assert all(int(tag[2:]) % 2 for tag, _ in rows(host))
    assert press(host, rows(host)[0]) == (True, 'R-00001')
    host.frame(search_text='R-00002')
    assert [tag for tag, _ in rows(host)] == ['R-00002']
    assert host.result == (False, 'R-00001')                # a value the search hides stays selected
    host.frame(search_text='nothing like it')
    assert rows(host) == [] and host.result == (False, 'R-00001')


def test_empty_and_missing(show):
    assert show(input_value=None, options=()).result == (False, None)
    host = show(input_value='gone', options={'Invoice': 1, 'Report': 2}, label=str)
    assert [tag for tag, _ in rows(host)] == ['1', '2']
    assert press(host, rows(host)[1]) == (True, 2)


def test_ten_thousand_rows_run_only_the_visible_ones(show, monkeypatch):
    from meltygui.view.common import list_view
    runs = []
    real = list_view.look
    monkeypatch.setattr(list_view, 'look', lambda tint: runs.append(1) or real(tint))
    started = time.perf_counter()
    host = show(input_value=None)
    opened = time.perf_counter() - started
    assert 5 < len(runs) < 30, len(runs)
    runs.clear()
    started = time.perf_counter()
    host.frame(search_text='9')
    narrowed = time.perf_counter() - started
    assert len(runs) < 30, len(runs)
    started = time.perf_counter()
    host.frame()
    idle = time.perf_counter() - started
    print(f'\nopen {opened * 1e3:.1f} ms, search {narrowed * 1e3:.1f} ms, idle frame {idle * 1e3:.2f} ms')
    assert narrowed < 0.1


def test_the_wheel_brings_in_rows_that_pick_their_own_id(show):
    host = show(input_value=None)
    middle = (LEFT + 150.0, TOP + 100.0)
    for _ in range(10):
        host.frame(middle, wheel=-1.0)
    host.frame(middle)
    shown = rows(host)
    assert shown[0][0] > 'R-00010', shown[0][0]
    assert press(host, shown[5]) == (True, shown[5][0])


def test_the_end_is_reachable_and_a_narrower_search_still_shows_rows(show):
    host = show(input_value=None)
    middle = (LEFT + 150.0, TOP + 100.0)
    for _ in range(3):
        host.frame(middle, wheel=-1e4)
    host.frame(middle)
    assert rows(host)[-1][0] == 'R-09999'
    host.frame(middle, search_text='R-0000')
    assert [tag for tag, _ in rows(host)] == [f'R-0000{n}' for n in range(10)]
