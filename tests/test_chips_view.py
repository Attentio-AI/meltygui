"""Drive the chip shortlist through the native input and cache paths."""
import pytest
from editor_host import Host

from meltygui.rust import draw_chip, draw_chips

NAMES = ('alpha', 'beta', 'gamma')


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


def boxes(host, view=draw_chip):
    body = view.__gui_definition__[0]
    graph = host.cache.graph
    return [graph.rect(node) for node, record in host.cache.records.items() if record[2] is body]


def nodes(host):
    body = draw_chip.__gui_definition__[0]
    return [node for node, record in host.cache.records.items() if record[2] is body]


def press(host, index, where=0.5):
    """Press and release at `where` (0 left edge, 1 right edge) of chip `index`; the press frame's result."""
    x, y, width, height = boxes(host)[index]
    point = (10.0 + x + width * where, 10.0 + y + height / 2)
    host.cache.executor.end_frame()
    host.frame(point)
    result = host.frame(point, True)
    host.cache.executor.end_frame()
    release = host.frame(point, False)
    return result, release


def test_close_mark_removes_in_place_once(show):
    selection = list(NAMES)
    host = show(input_value=selection, label=str.upper)
    pressed, released = press(host, 1, where=0.95)
    assert pressed == (True, selection) and pressed[1] is selection
    assert selection == ['alpha', 'gamma']
    assert released == (False, selection)


def test_press_on_the_body_does_nothing(show):
    selection = list(NAMES)
    host = show(input_value=selection)
    assert press(host, 1, where=0.15) == ((False, selection), (False, selection))
    assert selection == list(NAMES)


def test_empty_list_takes_no_height(show):
    host = show(input_value=[])
    assert host.result == (False, [])
    assert boxes(host) == []
    assert boxes(host, draw_chips)[0][3] == 0


def test_wraps_onto_a_second_row(show):
    host = show(input_value=list(NAMES), width=None)
    row = {round(y) for _, y, _, _ in boxes(host)}
    assert len(row) == 1
    host.frame(width=100)
    rows = {round(y) for _, y, _, _ in boxes(host)}
    assert len(rows) > 1
    assert all(x + w <= 101 for x, _, w, _ in boxes(host))


def test_keys_stay_after_removal(show):
    host = show(input_value=list(NAMES))
    first, middle, last = nodes(host)
    press(host, 1, where=0.95)
    host.frame()
    assert nodes(host) == [first, last] and middle not in nodes(host)


def test_no_idle_runs(show):
    host = show(input_value=list(NAMES))
    host.frame()
    executor = host.cache.executor
    before = executor.runs
    host.frame()
    assert executor.runs == before
