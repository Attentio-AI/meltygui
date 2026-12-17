"""`draw_finder` (view/common/finder_view.py): typing filters the rows and the count, and a press on a
row of a repeated name returns that row's ID. One finder at (0, 0), driven through the GL test host."""
import pytest

from editor_host import Host
from meltygui.view.common.finder_view import draw_finder
from meltygui.view.common.list_view import draw_list
from meltygui.view.common.search_box_view import draw_search_box
from meltygui.view.common.text_view import draw_text
from meltygui.view.common.value_view import box_row

PEOPLE = {7: 'Ada', 8: 'Grace', 9: 'Ada', 10: 'Alan'}      # two 'Ada': only the ID tells them apart


def app(input_value=None):
    return draw_finder(input_value, name='finder', options=PEOPLE, left=0.0, top=0.0, width=300.0, height=300.0)


@pytest.fixture
def host():
    host = Host(app, input_value=None)
    yield host
    host.close()


def node(host, view):
    body = view.__gui_definition__[0]
    (found,) = [key for key, record in host.cache.records.items() if record[2] is body]
    return found


def rect(host, view):
    return tuple(host.cache.graph.rect(node(host, view)))


def shown(host):
    return host.cache.states[node(host, draw_text)].input_value


def test_typing_filters_and_a_press_picks_the_repeated_name_by_id(host):
    assert shown(host) == '4 records'
    left, top, width, _ = rect(host, draw_search_box)
    host.click(left + width - 20.0, top + 5.0)              # into the field, right of Clear
    host.frame(text='ad')
    host.frame()
    assert shown(host) == '2 of 4'
    rows = rect(host, draw_list)[1]
    host.click(20.0, rows + 1.5 * box_row())                # the second 'Ada'
    assert host.arguments['input_value'] == 9
    host.click(20.0, rows + 0.5 * box_row())                # the first
    assert host.arguments['input_value'] == 7
