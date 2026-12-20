"""draw_finder through the native input and cache paths: type, count, pick among equal names."""
import pytest
from editor_host import Host

from meltygui.rust import draw_finder
from meltygui.view.common.finder_view import tally
from meltygui.view.common.list_view import draw_list, item
from meltygui.view.common.value_view import draw_str

PEOPLE = {101: 'Ada Lovelace', 102: 'Alan Turing', 103: 'Ada Lovelace', 104: 'Grace Hopper'}
IDS = tuple(PEOPLE)
LEFT = TOP = 10.0


def title(id):
    return PEOPLE[id]


@pytest.fixture
def show():
    hosts = []

    def open_finder(**arguments):
        host = Host(draw_finder, left=LEFT, top=TOP, width=320.0, height=240.0, **arguments)
        hosts.append(host)
        host.frame()
        return host

    yield open_finder
    for host in hosts:
        host.close()


def drawn(host, view):
    """(rect in its parent, state) of every declared `view`, in declaration order."""
    body = view.__gui_definition__[0]
    cache = host.cache
    return [(cache.graph.rect(node), cache.states[node]) for node, record in cache.records.items()
            if record[2] is body and cache.graph.rect(node)]


def count(host):
    return [state.input_value for _, state in drawn(host, tally)]


def press(host, rect):
    x, y, width, height = rect
    point = (LEFT + x + width / 2, TOP + y + height / 2)
    host.frame(point, True)
    host.frame(point, False)
    return host.frame()


def search(host, text):
    press(host, drawn(host, draw_str)[0][0])
    host.frame(text=text)
    host.frame()


def test_typing_counts_and_equal_names_pick_their_own_id(show):
    host = show(input_value=None, options=IDS, label=title)
    assert count(host) == ['4 of 4']
    search(host, 'ada')
    assert count(host) == ['2 of 4']
    rows = drawn(host, item)
    assert [state.input_value for _, state in rows] == ['Ada Lovelace', 'Ada Lovelace']
    x, y, width, height = rows[1][0]
    pane = drawn(host, draw_list)[0][0]
    assert press(host, (pane[0] + x, pane[1] + y, width, height)) == (False, 103), 'the second Ada is 103'
    assert host.arguments['input_value'] == 103
    search(host, 'xyz')
    assert count(host) == ['0 of 4'] and not drawn(host, item)
    assert host.frame()[1] == 103, 'a hidden selection stays'


def test_an_id_finds_its_record(show):
    host = show(input_value=None, options=IDS, label=title)
    search(host, '104')
    assert count(host) == ['1 of 4']


def test_empty_and_omitted(show):
    host = show(options=())
    assert count(host) == ['0 of 0'] and not drawn(host, item)
    assert host.frame() == (False, None)
