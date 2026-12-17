"""`draw_log` (view/common/log_view.py): typing a search keeps the matching entries a page at a
time, the pager steps through them, and an append keeps the reader where they were.

The app is one log at (0, 0), 600 by 400, driven through the GL test host.
"""
import pytest

from editor_host import Host
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.log_view import draw_log, line
from meltygui.view.common.value_view import draw_str

LINES = tuple(f'event {at} ' + ('disk full ' * 80 if at % 7 == 0 else 'ok') for at in range(95))


def app(input_value=(), page_size=20):
    return draw_log(input_value, name='log', page_size=page_size, left=0.0, top=0.0, width=600.0, height=400.0,
                    return_extras=True)


@pytest.fixture
def host():
    made = Host(app, input_value=LINES)
    made.frame()
    yield made
    made.close()


def nodes(host, view):
    body = view.__gui_definition__[0]
    return [node for node, record in host.cache.records.items() if record[2] is body and host.cache.graph.rect(node)]


def shown(host):
    """The indices of the entries on the page, after checking that each one is drawn."""
    _, _, state = host.result
    reading, size = state.reading, state.page_size
    page = reading.matches[(reading.page - 1) * size:reading.page * size]
    assert len(nodes(host, line)) == len(page)
    return page


def press(host, node):
    x, y = host.cache._position(node)
    host.click(x + 4.0, y + 4.0)


def test_typing_keeps_the_matches_and_pages_through_them(host):
    assert shown(host)[:3] == [0, 1, 2] and len(shown(host)) == 20
    (field,) = nodes(host, draw_str)[-1:]                   # the search field: the pager's number is the first
    press(host, field)
    host.frame(text='disk')
    host.frame()
    assert shown(host) == list(range(0, 95, 7))             # 14 matches: one page
    host.frame(text=' full')
    host.frame()
    assert len(shown(host)) == 14
    host.arguments['page_size'] = 5
    host.frame()
    assert shown(host) == [0, 7, 14, 21, 28]
    ahead = [node for node in nodes(host, draw_button) if host.cache.graph.rect(node)[0] < 120.0][1]
    press(host, ahead)
    host.frame()
    assert shown(host) == [35, 42, 49, 56, 63]
    host.arguments['input_value'] = LINES + ('disk full again',)    # an append keeps the page
    host.frame()
    assert shown(host) == [35, 42, 49, 56, 63]


def test_no_entries_and_no_matches_draw(host):
    host.arguments['input_value'] = ()
    host.frame()
    assert shown(host) == []
    assert host.result[:2] == (False, ())
