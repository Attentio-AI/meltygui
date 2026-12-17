"""`draw_finder` (view/common/finder_view.py): typing narrows the rows and the count, and a press
picks the record under it by ID, also among records with one title. Driven through the GL test host."""
import pytest

import meltygui.core.windowing.window_constants as glfw

from editor_host import Host
from meltygui.view.common.finder_view import count, draw_finder
from meltygui.view.common.list_view import Matches, rows
from meltygui.view.common.value_view import box_row

RECORDS = {1041: {'title': 'Invoice'}, 2207: {'title': 'Invoice'}, 3300: {'title': 'Receipt'}, 4410: {'title': 'Quote'}}


def title(record):
    return record['title']


def app(input_value=None, matches=None):
    return draw_finder(input_value, options=RECORDS, label=title, matches=matches, name='finder', left=0.0, top=0.0,
                       width=360.0, height=240.0)


@pytest.fixture
def host():
    made = Host(app, input_value=None, matches=Matches())
    yield made
    made.close()


def rect(host, view):
    body = view.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return host.cache.graph.rect(node)


def test_the_count_says_how_many_matched():
    assert count(4, 4) == '4'
    assert count(2, 4) == '2 of 4'


def press_row(host, at):
    left, top, _, _ = rect(host, rows)
    spot = (left + 20.0, top + box_row() * (at + 0.5))
    result = host.frame(spot, True)
    host.frame(spot, False)
    return result


def test_typing_narrows_and_a_press_picks_the_second_of_two_titles(host):
    matches = host.arguments['matches']
    assert matches.found == list(RECORDS)
    host.click(200.0, 10.0)                         # into the search field
    host.frame(text='quo')
    host.frame()
    assert matches.found == [4410]
    assert press_row(host, 0) == (True, 4410)
    host.click(200.0, 10.0)                         # back into the field: the press ended its typing
    host.frame(keys=[(glfw.KEY_BACKSPACE, 0)] * 3)
    host.frame(text='inv')
    host.frame()
    assert matches.found == [1041, 2207]
    assert press_row(host, 1) == (True, 2207)       # the second Invoice, by its ID
    assert host.arguments['input_value'] == 2207
