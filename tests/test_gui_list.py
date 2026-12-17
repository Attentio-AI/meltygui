"""`draw_list` (view/common/list_view.py): 10,000 records whose titles repeat, a press picks one by
its ID, a search narrows the rows, the arrows move the pick. Driven through the GL test host."""
import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.view.common.list_view import Matches, draw_list
from meltygui.view.common.value_view import LEAD

ROW = 13.0 + 2.0 * LEAD             # box_row() at the test context's font
TITLES = ('Alpha', 'Beta', 'Gamma')
RECORDS = {1000 + at: {'title': TITLES[at % 3]} for at in range(10_000)}
LEFT, TOP, WIDTH, HEIGHT = 10.0, 10.0, 300.0, 200.0


def title(record):
    return record['title']


def app(input_value=None, search_text=''):
    return draw_list(input_value, name='records', options=RECORDS, label=title, search_text=search_text,
                     left=LEFT, top=TOP, width=WIDTH, height=HEIGHT)


@pytest.fixture
def host():
    host = Host(app, input_value=None, search_text='')
    host.frame()
    yield host
    host.close()


def at(row):
    return LEFT + 20.0, TOP + row * ROW + ROW * 0.5


def test_matches_keep_ids_and_search_label_or_id():
    found = Matches(RECORDS, title, 'gAm')
    assert len(found.rows) == 3333 and found.rows[0] == (1002, 'Gamma')
    assert Matches(RECORDS, title, '10999').rows == [(10999, 'Alpha')]
    assert Matches((), title, '').rows == [] and Matches(['a', 'a'], str, 'A').rows == [(0, 'a'), (1, 'a')]


def test_a_press_picks_the_id_of_a_repeated_title(host):
    host.click(*at(3))                      # the second 'Alpha'
    host.frame()
    assert host.arguments['input_value'] == 1003
    host.frame(search_text='alpha')
    host.click(*at(2))                      # the third 'Alpha' of the matches
    host.frame()
    assert host.arguments['input_value'] == 1006


def test_the_arrows_move_the_pick_and_scroll_to_it(host):
    host.click(*at(0))
    host.frame()
    for _ in range(20):
        host.frame(keys=[(glfw.KEY_DOWN, 0)])
    host.frame()
    assert host.arguments['input_value'] == 1020
    offset = 21 * ROW - HEIGHT              # the pick, row 20, is the last row in view
    host.click(*at(20 - offset / ROW))
    host.frame()
    assert host.arguments['input_value'] == 1020


def test_no_value_and_no_options_draw(host):
    host.frame(search_text='nothing like it')
    host.click(*at(0))
    host.frame()
    assert host.arguments['input_value'] is None


def test_a_caller_with_a_view_before_the_list_keeps_the_pick():
    """The demo's shape: a search box first, the pick held by the caller. -1 is "nothing picked":
    a None held this way loses the edit (bug c9d1784b33ea)."""
    from meltygui.view.common.search_box_view import draw_search_box
    held = {'id': -1, 'text': ''}

    def root():
        typed, held['text'] = draw_search_box(held['text'], name='search', left=LEFT, top=TOP + HEIGHT + 10.0, width=WIDTH, height=ROW)
        picked, held['id'] = app(held['id'], held['text'])

    host = Host(root)
    host.frame()
    host.click(*at(4))
    host.frame()
    host.frame()
    assert held['id'] == 1004
    host.frame(keys=[(glfw.KEY_DOWN, 0)])
    host.frame()
    assert held['id'] == 1005
    host.close()
