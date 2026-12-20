"""Drive draw_chips through the hidden host."""
import pytest
from editor_host import Host

from meltygui.view.common.chips_view import draw_chips, flow
from strict_views import failures  # noqa: F401

pytestmark = pytest.mark.usefixtures('failures')

NAMES = ['alpha', 'beta', 'gamma', 'delta']


@pytest.fixture
def show():
    hosts = []

    def open_chips(value, **arguments):
        host = Host(draw_chips, input_value=value, left=10.0, top=10.0, **arguments)
        hosts.append(host)
        host.frame()
        return host

    yield open_chips
    for host in hosts:
        host.close()


def rects(host):
    """Local chip boxes of the host's view, from the same flow the body uses."""
    body = draw_chips.__gui_definition__[0]
    graph = host.cache.graph
    node = next(n for n, r in host.cache.records.items() if r[2] is body)
    width = graph.rect(node)[2]
    label = host.arguments.get('label', str)
    texts = [str(label(i)) for i in host.arguments['input_value']]
    return flow(texts, width, 17.0)[0], graph.rect(node)


def click(host, x, y):
    point = (10.0 + x, 10.0 + y)
    host.frame(point, True)
    result = host.result
    host.frame(point, False)
    return result


def test_press_removes_the_right_chip_in_place(show):
    names = list(NAMES)
    host = show(names, width=400.0)
    boxes, _ = rects(host)
    x, y, w, h = boxes[1]
    changed, value = click(host, x + w / 2, y + h / 2)
    assert changed and value is names and names == ['alpha', 'gamma', 'delta']


def test_press_between_chips_changes_nothing(show):
    names = list(NAMES)
    host = show(names, width=400.0)
    boxes, _ = rects(host)
    x, y, w, h = boxes[0]
    assert click(host, x + w + 2.0, y + h / 2) == (False, names)
    assert names == NAMES


def test_wrap_height_grows_with_rows(show):
    one = show(list(NAMES), width=400.0)
    narrow = show(list(NAMES), width=100.0)
    assert rects(narrow)[1][3] > rects(one)[1][3]


def test_empty_and_missing(show):
    for value in ([], None):
        host = show(value, width=200.0)
        assert host.result == (False, value)
        assert click(host, 5.0, 5.0) == (False, value)


def test_label_function_and_long_label_clipped(show):
    host = show([{'n': 'x' * 200}], label=lambda d: d['n'], width=120.0)
    boxes, _ = rects(host)
    assert boxes[0][2] <= 120.0
