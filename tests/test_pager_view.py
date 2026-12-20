"""`draw_pager` (view/common/pager_view.py): stepping, the ends, and a result set that shrinks."""
import pytest
from editor_host import Host

from meltygui.rust import draw_button, draw_pager

LEFT, TOP = 10.0, 10.0


@pytest.fixture
def show():
    hosts = []

    def make(page, total):
        hosts.append(Host(draw_pager, input_value=page, total=total, left=LEFT, top=TOP))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def press(host, index):
    """A press on the back (0) or forward (1) arrow; returns its frame's result."""
    body = draw_button.__gui_definition__[0]
    rects = [host.cache.graph.rect(node) for node, record in host.cache.records.items() if record[2] is body]
    x, y, width, height = sorted(rects)[index]
    point = (LEFT + x + width / 2, TOP + y + height / 2)
    result = host.frame(point, True)
    host.frame(point, False)
    return result


def test_the_arrows_step_one_page_and_stop_at_the_ends(show):
    host = show(1, 3)
    assert press(host, 0) == (False, 1)
    assert press(host, 1) == (True, 2)
    assert press(host, 1) == (True, 3)
    assert press(host, 1) == (False, 3)
    assert press(host, 0) == (True, 2)


def test_a_shrinking_total_pulls_the_page_back(show):
    host = show(5, 9)
    assert host.result == (False, 5)
    assert host.frame(total=2) == (True, 2)
    assert host.frame(total=0) == (True, 1)
    assert host.frame(total=0) == (False, 1)
