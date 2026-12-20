"""`draw_log` (view/common/log_view.py): search, pages of matches, following appends, opening an entry.

The app is one log at (0, 0), driven through the GL test host.
"""
import pytest
from editor_host import Host

import meltygui.core.windowing.window_constants as glfw
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.log_view import Found, draw_log, entry
from meltygui.view.common.value_view import draw_str

LINES = tuple(f'{i} ' + ('alpha' if i % 3 == 0 else 'beta') for i in range(95))


def app(input_value=(), **arguments):
    return draw_log(input_value, name='log', left=0., top=0., width=600., height=500., **arguments)


@pytest.fixture
def show():
    hosts = []

    def make(lines=LINES, **arguments):
        hosts.append(Host(app, input_value=lines, **arguments))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def boxes(host, view):
    body = view.__gui_definition__[0]
    graph = host.cache.graph
    found = []
    for node, record in host.cache.records.items():
        if record[2] is body and graph.visible(node):
            left, top = graph.origin(node)
            found.append((left, top, *graph.rect(node)[2:], node))
    return sorted(found, key=lambda box: (box[1], box[0]))


def shown(host):
    """The entries on the page, as the numbers they show."""
    return [int(host.cache.graph.state(box[4]).input_value.split()[0]) for box in boxes(host, entry)]


def click(host, box):
    host.click(box[0] + box[2] * .5, box[1] + min(box[3] * .5, 8.))       # an open entry: its first line
    host.frame()


def test_it_starts_on_the_last_page_and_follows_appends(show):
    host = show()
    assert shown(host) == list(range(80, 95))
    host.frame(input_value=LINES + ('95 new',))
    host.frame()
    assert shown(host)[-1] == 95
    more = LINES + tuple(f'{i} new' for i in range(95, 101))
    host.frame(input_value=more)
    host.frame()
    assert shown(host) == [100]                     # a new page: the log moves onto it


def test_an_earlier_page_holds_still_while_lines_arrive(show):
    host = show()
    back = boxes(host, draw_button)[0]
    click(host, back)
    assert shown(host) == list(range(60, 80))
    host.frame(input_value=LINES + tuple(f'{i} new' for i in range(95, 140)))
    host.frame()
    assert shown(host) == list(range(60, 80))


def test_typing_filters_to_pages_of_matches(show):
    host = show()
    field = boxes(host, draw_str)[0]
    click(host, field)
    host.frame(text='alpha')
    host.frame()
    hits = [i for i in range(95) if i % 3 == 0]         # 32 matches: two pages of 20
    assert shown(host) == hits[20:]
    click(host, boxes(host, draw_button)[0])
    assert shown(host) == hits[:20]
    host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
    host.frame()
    click(host, boxes(host, draw_button)[2])            # Clear: the whole log again, on its last page
    assert shown(host) == list(range(80, 95))


def test_a_click_opens_an_entry_in_full_and_a_second_closes_it(show):
    long = '95 ' + 'word ' * 400 + '\nsecond line'
    host = show(lines=LINES + (long,))
    last = boxes(host, entry)[-1]
    click(host, last)
    opened = boxes(host, entry)[-1]
    assert opened[3] > 10 * last[3]                 # wrapped onto many lines
    click(host, opened)
    assert boxes(host, entry)[-1][3] == last[3]


def test_a_saved_page_is_kept_on_reopening(show):
    host = show(number=1)                           # a restart: the saved first page, no matches yet
    assert shown(host) == list(range(20))
    host.frame(input_value=LINES + ('95 new',))
    host.frame()
    assert shown(host) == list(range(20))


def test_empty_log_and_page_size(show):
    host = show(lines=())
    assert shown(host) == []
    host.frame(input_value=('0 first',))
    host.frame()
    assert shown(host) == [0]
    small = show(page_size=7)
    assert len(shown(small)) == 95 - 91


def test_found_scans_only_appended_lines():
    found = Found()
    assert found.update(LINES, 'ALPHA') == [i for i in range(95) if i % 3 == 0]
    hits = found.hits
    found.update(LINES + ('95 alpha',), 'alpha')
    assert found.hits is hits and hits[-1] == 95       # extended in place
    assert found.update(('x alpha',), 'alpha') == [0]   # another log starts over
