"""Drive draw_chips through the native input and cache paths."""
import pytest
from editor_host import Host

from meltygui.view.common.chips_view import draw_chip, draw_chips


@pytest.fixture
def show():
    hosts = []

    def open_chips(**arguments):
        host = Host(draw_chips, left=10.0, top=10.0, **arguments)
        hosts.append(host)
        host.frame()
        return host

    yield open_chips
    for host in hosts:
        host.close()


def boxes(host):
    body = draw_chip.__gui_definition__[0]
    graph = host.cache.graph
    return [graph.rect(node) for node, record in host.cache.records.items() if record[2] is body]


def press(host, index, at=0.95):
    x, y, width, height = sorted(boxes(host), key=lambda b: (b[1], b[0]))[index]
    point = (10.0 + x + width * at, 10.0 + y + height / 2)
    executor = host.cache.executor
    executor.end_frame()
    result = host.frame(point, True)
    executor.end_frame()
    after = host.frame(point, False)
    executor.end_frame()
    return result, after


def test_x_removes_in_place_once(show):
    picks = ['alpha', 'beta', 'gamma']
    host = show(input_value=picks, width=400.0)
    (down, up) = press(host, 1)
    assert down == (True, picks) and down[1] is picks
    assert picks == ['alpha', 'gamma']
    assert up == (False, picks)


def test_body_press_does_nothing(show):
    picks = ['alpha', 'beta']
    host = show(input_value=picks, width=400.0)
    down, up = press(host, 0, at=0.3)
    assert down == (False, picks) and up == (False, picks)
    assert picks == ['alpha', 'beta']


def test_chips_wrap_in_narrow_width(show):
    wide = show(input_value=['alpha', 'beta', 'gamma'], width=600.0)
    narrow = show(input_value=['alpha', 'beta', 'gamma'], width=130.0)
    assert len({round(b[1]) for b in boxes(wide)}) == 1
    assert len({round(b[1]) for b in boxes(narrow)}) >= 2


def test_empty_list_has_no_height(show):
    picks = []
    host = show(input_value=picks, width=300.0)
    assert boxes(host) == []
    assert host.frame() == (False, picks)
    body = draw_chips.__gui_definition__[0]
    sizes = [host.cache.graph.rect(n)[3] for n, r in host.cache.records.items() if r[2] is body]
    assert sizes == [0.0]
