"""`draw_log` (view/common/log_view.py): search, pages that follow the newest, entries opened in full.

The log fills a 600 x 400 view at (0, 0) of the GL test host. Shown entries are read off the calls
`page` makes to `entry`.
"""
import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.view.common import log_view
from meltygui.view.common.search_box_view import draw_search_box

ENTRY = log_view.entry
LINES = tuple(f'event {n} {"odd" if n % 2 else "even"}' for n in range(95)) + ('long ' * 300,)


@pytest.fixture
def log(monkeypatch):
    shown, original, hosts = [], log_view.entry, []

    def entry(text, number=0, **arguments):
        shown.append(number)
        return original(text, number=number, **arguments)
    monkeypatch.setattr(log_view, 'entry', entry)

    def make(lines=LINES, **arguments):
        host = Host(log_view.draw_log, input_value=lines, page_size=10, left=0., top=0., width=600., height=400.,
                    **arguments)
        host.shown = shown
        hosts.append(host)
        return host
    yield make
    for host in hosts:
        host.close()


def rect(host, view, at=0):
    body = view.__gui_definition__[0]
    return [host.cache.graph.rect(node) for node, record in host.cache.records.items() if record[2] is body][at]


def entries(host, **arguments):
    host.shown.clear()
    host.frame(**arguments)
    host.cache.invalidate(host.arguments['input_value'])
    host.frame()
    return list(dict.fromkeys(host.shown))


def back(host):
    host.click(9., 8.)


def search(host, text):
    x, y, width, height = rect(host, draw_search_box)
    host.click(x + width - 20., y + height / 2)
    host.frame(text=text)
    host.frame(keys=[(glfw.KEY_ENTER, 0)])
    host.frame()


def test_opens_on_the_newest_page_and_pages_back(log):
    host = log()
    assert entries(host) == list(range(91, 97))
    back(host)
    assert entries(host) == list(range(81, 91))


def test_search_keeps_matches_and_starts_on_their_newest_page(log):
    host = log()
    search(host, 'ODD')
    odd = [n + 1 for n in range(95) if n % 2]
    assert entries(host) == odd[40:]
    back(host)
    assert entries(host) == odd[30:40]


def test_the_newest_page_follows_appends_and_an_older_page_stays(log):
    host = log()
    longer = LINES + ('event appended',) * 5
    assert entries(host, input_value=longer) == list(range(101, 102))
    back(host)
    assert entries(host, input_value=longer + ('event more',)) == list(range(91, 101))


def test_a_click_opens_an_entry_in_full_and_another_closes_it(log):
    host = log()
    page_top = rect(host, log_view.page)[1]
    x, y, width, height = rect(host, ENTRY, 5)
    host.click(300., page_top + y + height / 2)
    host.frame()
    tall = rect(host, ENTRY, 5)[3]
    assert tall > 3 * height
    host.click(300., page_top + y + height / 2)
    host.frame()
    assert rect(host, ENTRY, 5)[3] == height


def test_empty_and_no_match(log):
    host = log(lines=())
    assert entries(host) == []
    host = log()
    search(host, 'nothing like this')
    assert entries(host) == []

