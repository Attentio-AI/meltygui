"""Drive the public chip strip through the native input and cache paths."""
import pytest
from editor_host import Host

from meltygui.view.common.chips_view import draw_chip, draw_chips
from meltygui.view.common.series_view import ink

NAMES = ('alpha', 'beta', 'gamma')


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


def nodes(host):
    body = draw_chip.__gui_definition__[0]
    return [node for node, record in host.cache.records.items() if record[2] is body]


def press(host, index, close=True):
    """Press the close mark of a chip (or its body) and release."""
    x, y, width, height = boxes(host)[index]
    at = x + width - 6 if close else x + 8
    point = (10.0 + at, 10.0 + y + height / 2)
    executor = host.cache.executor
    executor.end_frame()
    result = host.frame(point, True)
    assert not executor.end_frame()
    host.frame(point, False)
    assert not executor.end_frame()
    return result


def test_close_removes_in_place(show):
    picks = list(NAMES)
    host = show(input_value=picks, color=ink)
    changed, result = press(host, 0)
    assert changed and result is picks and picks == ['beta', 'gamma']


def test_removing_the_middle_keeps_the_others(show):
    picks = list(NAMES)
    host = show(input_value=picks)
    before = nodes(host)
    first, last = before[0], before[2]
    assert press(host, 1)[0] and picks == ['alpha', 'gamma']
    after = nodes(host)
    assert len(after) == 2 and first in after and last in after


def test_body_press_changes_nothing(show):
    picks = list(NAMES)
    host = show(input_value=picks)
    assert press(host, 1, close=False) == (False, picks)
    assert picks == list(NAMES)


def test_wrap_to_a_second_row_without_clipping(show):
    host = show(input_value=list(NAMES), width=None)
    rows = {y for _, y, _, _ in boxes(host)}
    assert len(rows) == 1
    host.frame(width=110)
    found = boxes(host)
    assert len({y for _, y, _, _ in found}) > 1
    assert all(x + w <= 110 + 1 for x, _, w, _ in found)
    assert press(host, 2)[0] and host.arguments['input_value'] == ['alpha', 'beta']


def test_empty_and_none(show):
    assert show(input_value=None).result == (False, None)
    host = show(input_value=[], width=None)
    assert host.result == (False, [])
    assert boxes(host) == [] and boxes(host, draw_chips)[0][3] == 0


def test_no_idle_runs(show):
    host = show(input_value=list(NAMES), color=ink)
    press(host, 1)
    host.frame()
    executor = host.cache.executor
    before = executor.runs
    host.frame()
    assert executor.runs == before
