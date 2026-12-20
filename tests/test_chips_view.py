"""Drive the public chip strip through the native input and cache paths."""
import pytest
from editor_host import Host

from meltygui.view.common.chips_view import draw_chip, draw_chips

RUNS = ['run-a', 'run-b', 'run-c']


@pytest.fixture
def show():
    hosts = []

    def open_strip(**arguments):
        host = Host(draw_chips, left=10.0, top=10.0, **arguments)
        hosts.append(host)
        host.frame()
        return host

    yield open_strip
    for host in hosts:
        host.close()


def boxes(host, view=draw_chip):
    body = view.__gui_definition__[0]
    graph = host.cache.graph
    return [graph.rect(node) for node, record in host.cache.records.items() if record[2] is body]


def press(host, index, **arguments):
    x, y, width, height = boxes(host)[index]
    point = (10.0 + x + width / 2, 10.0 + y + height / 2)
    executor = host.cache.executor
    executor.end_frame()
    result = host.frame(point, True, **arguments)
    assert not executor.end_frame()
    host.frame(point, False, **arguments)
    assert not executor.end_frame()
    return result


def test_press_removes_in_place(show):
    chosen = list(RUNS)
    host = show(input_value=chosen)
    removed, result = press(host, 1)
    assert removed and result is chosen and chosen == ['run-a', 'run-c']
    assert host.result == (False, chosen)


def test_keys_survive_a_removal(show):
    chosen = list(RUNS)
    host = show(input_value=chosen)
    press(host, 0)
    assert len(boxes(host)) == 2
    removed, result = press(host, 0)
    assert removed and result is chosen and chosen == ['run-c']


def test_label_and_object_items(show):
    items = [(1, 2), (3, 4)]
    host = show(input_value=items, label=lambda p: f'{p[0]}+{p[1]}')
    press(host, 1)
    assert items == [(1, 2)]


def test_narrow_width_wraps(show):
    host = show(input_value=list(RUNS), width=None)
    (strip,) = boxes(host, draw_chips)
    row = boxes(host)[0][3]
    assert all(box[1] == 0 for box in boxes(host))
    host.frame(width=110)
    assert boxes(host)[-1][1] > 0
    assert boxes(host, draw_chips)[0][3] > row
    assert press(host, 2, width=110)[0]


def test_empty_and_none_draw_nothing(show):
    for value in ([], None):
        host = show(input_value=value)
        assert host.result == (False, value)
        assert boxes(host) == []
        assert all(box[3] == 0 for box in boxes(host, draw_chips))


def test_long_label_is_cut(show):
    host = show(input_value=['x' * 200], width=100)
    (box,) = boxes(host)
    assert box[2] <= 100.5


def test_no_idle_runs(show):
    host = show(input_value=list(RUNS))
    press(host, 1)
    host.frame()
    executor = host.cache.executor
    before = executor.runs
    host.frame()
    assert executor.runs == before
