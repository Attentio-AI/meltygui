"""`draw_log` (view/common/log_view.py): search, page, open an entry, and the last page following appends.

The app is one log at (0, 0), 400 by 300, driven through the GL test host.
"""
import pytest

from editor_host import Host
from meltygui.view.common.log_view import Reading, draw_log, tall
from meltygui.view.common.value_view import row

WIDTH, HEIGHT = 400.0, 300.0
LOG = tuple(f'event {at}' for at in range(45)) + ('error: disk full\nwhile writing model.pt\nretrying in 5 s',)


def app(input_value=(), **arguments):
    return draw_log(input_value, name='log', left=0.0, top=0.0, width=WIDTH, height=HEIGHT, return_extras=True,
                    **arguments)


@pytest.fixture
def host():
    made = Host(app, input_value=LOG, page_size=10)
    made.adopt = False
    made.frame()
    yield made
    made.close()


def reading(host) -> Reading:
    return host.result[2].reading


def test_the_last_page_is_shown_and_follows_appends(host):
    assert reading(host).page == 0
    host.frame(input_value=LOG + ('late',))
    assert reading(host).page == 0


def test_search_pages_and_opens(host):
    line = row()
    host.click(WIDTH - 20.0, line * 0.5)                # into the field, past the Clear button
    host.frame(text='error')
    assert reading(host).query == 'error'
    top = 2.0 * (line + 4.0)
    host.click(WIDTH * 0.5, top + 4.0)                  # the one match
    assert reading(host).opened == [45]
    host.click(WIDTH * 0.5, top + 4.0)
    assert reading(host).opened == []


def test_the_back_button_leaves_the_follow(host):
    host.click(4.0, row() * 1.5 + 4.0)                  # the pager's back button
    assert reading(host).page == 4
    host.frame(input_value=LOG + tuple('more' for _ in range(20)))
    assert reading(host).page == 4


def test_an_open_entry_is_as_tall_as_its_lines():
    host = Host(app, input_value=LOG)
    closed = tall(LOG[-1], False, 300.0)
    assert tall(LOG[-1], True, 300.0) == pytest.approx(closed + 2.0 * (closed - 6.0))   # three lines, LEAD 3 twice
    host.close()


def test_nothing_to_show():
    host = Host(app)
    assert host.result[0] is False
    host.close()
