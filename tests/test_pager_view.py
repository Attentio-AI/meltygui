"""`draw_pager` (view/common/pager_view.py): stepping, jumping by typing, and the 1..total hold."""
import pytest

from editor_host import Host
from meltygui.core.windowing import window_constants as keys
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.pager_view import draw_pager

LEFT, TOP = 10.0, 10.0


def app(input_value=None, **rest):
    return draw_pager(input_value, name='pager', left=LEFT, top=TOP, **rest)


@pytest.fixture
def show():
    hosts = []

    def make(page, total):
        hosts.append(Host(app, input_value=page, total=total))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def centre(host, label):
    """Middle of the button captioned `label` ('<' is the left one, '>' the right), in window coordinates."""
    body = draw_button.__gui_definition__[0]
    rects = sorted(host.cache.graph.rect(node) for node, record in host.cache.records.items() if record[2] is body)
    x, y, w, h = rects[label == '>']
    return LEFT + x + w * 0.5, TOP + y + h * 0.5          # rects are the pager's own


def press(host, label):
    host.click(*centre(host, label))
    host.frame()
    return host.arguments['input_value']


def test_steps_and_stops_at_both_ends(show):
    host = show(1, 3)
    assert press(host, '<') == 1
    assert press(host, '>') == 2
    assert press(host, '>') == 3
    assert press(host, '>') == 3
    assert press(host, '<') == 2


def test_a_shrinking_total_moves_to_the_last_page(show):
    host = show(9, 12)
    assert host.frame(total=4) == (True, 4)
    assert host.frame(total=0) == (True, 1)          # no results is still page 1 of 1


def test_typing_jumps_to_a_page(show):
    host = show(1, 50)
    x, y = centre(host, '<')
    host.click(x + 30.0, y)                           # the number, right of '<'
    for char in '37':
        host.frame(keys=[(ord(char), 0)], text=char)
    host.frame(keys=[(keys.KEY_ENTER, 0)])
    host.frame()
    assert host.arguments['input_value'] == 37
