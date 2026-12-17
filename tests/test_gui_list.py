"""`draw_list` (view/common/list_view.py): 10,000 records whose titles repeat, a query that narrows
them, and a press that picks one by its ID. The app is one list at (0, 0), 300 by 400, driven
through the GL test host frame by frame."""
import pytest

from editor_host import Host
from meltygui.view.common.list_view import Matches, draw_list, entry, rows
from meltygui.view.common.value_view import LEAD

ROW = 13.0 + 2.0 * LEAD             # box_row() at the test context's font (ImGui's own, 13 high)
RECORDS = {1000 + at: {'title': f'Invoice {at % 50}'} for at in range(10_000)}


def title(record):
    return record['title']


def app(input_value=None, search_text=''):
    return draw_list(input_value, name='records', options=RECORDS, label=title, search_text=search_text,
                     left=0.0, top=0.0, width=300.0, height=400.0)


@pytest.fixture
def host():
    host = Host(app, input_value=None, search_text='')
    host.frame()
    yield host
    host.close()


def declared(host, view):
    body = view.__gui_definition__[0]
    return [node for node, record in host.cache.records.items() if record[2] is body]


def test_a_query_finds_titles_and_ids():
    matches = Matches()
    assert len(matches.find(RECORDS, title, '')) == 10_000
    assert len(matches.find(RECORDS, title, 'invoice 4')) == 2_200      # 'Invoice 4' and 'Invoice 40' to 49
    found = matches.find(RECORDS, title, 'Invoice 4 ')                   # narrowed from the last query
    assert len(found) == 200 and found[0] == 1004
    assert matches.find(RECORDS, title, 'invoice 7 1057') == [1057]
    assert matches.find(RECORDS, title, '10999') == [10999]


def test_only_the_rows_in_view_are_declared(host):
    assert len(declared(host, entry)) < 40


def test_a_press_picks_the_id_of_a_repeated_title(host):
    host.frame(search_text='Invoice 7 ')                     # 'Invoice 7' alone: 200 records of one title
    (view,) = declared(host, rows)
    x, y = host.cache.position(view)
    host.click(x + 20.0, y + 2.5 * ROW)
    host.frame()
    assert host.arguments['input_value'] == 1107              # the third 'Invoice 7', not the first
    assert RECORDS[1107]['title'] == 'Invoice 7'


def test_a_press_after_a_scroll_picks_the_row_under_it(host):
    (view,) = declared(host, rows)
    x, y = host.cache.position(view)
    host.frame((x + 20.0, y + 50.0), wheel=-10.0)
    host.frame()
    top = host.cache.states[view].scroll_offset[1]
    assert top > ROW
    host.click(x + 20.0, y + 0.5 * ROW)
    host.frame()
    assert host.arguments['input_value'] == 1000 + int((top + 0.5 * ROW) // ROW)
    assert len(declared(host, entry)) < 40
