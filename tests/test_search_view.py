"""`draw_search` (view/common/search_view.py): the match rule, typing, clear and its height."""
import pytest

from editor_host import Host
from meltygui.view.common.search_view import draw_search, match
from meltygui.view.common.value_view import box_row

LEFT, TOP, WIDTH = 10.0, 10.0, 300.0
FIELD = (LEFT + 100.0, TOP + 8.0)
CLEAR = (LEFT + WIDTH - 8.0, TOP + 8.0)


def app(input_value=None, **size):
    return draw_search(input_value, name='search', left=LEFT, top=TOP, **size)


@pytest.fixture
def show():
    hosts = []

    def make(text, **size):
        hosts.append(Host(app, input_value=text, **size))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def test_match_rules():
    assert match('', 'lr3e-4_wd0.1') and match('   ', 'anything') and match('', '')
    assert match('lr3e wd0.1', 'lr3e-4_wd0.1_bs256_seed2')
    assert match('SEED2 Lr3E', 'lr3e-4_wd0.1_bs256_seed2')
    assert not match('lr3e wd0.2', 'lr3e-4_wd0.1_bs256_seed2')
    assert not match('x', '')


def test_typing_returns_the_text(show):
    host = show('', width=WIDTH)
    host.click(*FIELD)
    assert host.frame(text='lr')[:2] == (True, 'lr')
    assert host.frame(text='3')[:2] == (True, 'lr3')


def test_clear_returns_empty_once(show):
    host = show('lr3', width=WIDTH)
    assert host.frame(CLEAR, True) == (True, '')
    assert host.frame(CLEAR, False)[0] is False
    assert host.frame(CLEAR, True)[0] is False


def test_no_clear_for_empty_text(show):
    host = show('', width=WIDTH)
    assert host.frame(CLEAR, True) == (False, '')
    assert host.frame(CLEAR, False) == (False, '')


def test_height_wraps_to_one_row(show):
    host = show('abc', width=WIDTH, height=None)
    body = draw_search.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    assert host.cache.graph.rect(node)[3] == pytest.approx(box_row(), abs=1.0)
