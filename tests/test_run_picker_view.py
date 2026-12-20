"""draw_run_picker (view/common/run_picker_view.py): rows toggle runs in the selection list in
place; the search hides rows, never selections, which wait as chips."""
import pytest
from editor_host import Host

from meltygui.rust import draw_chip, draw_chips, draw_run_picker
from meltygui.view.common.run_picker_view import run_list, run_row

LEFT = TOP = 10.0
RUNS = {f'lr{i % 3}_seed{i}': (1.0, 0.5, 0.25) for i in range(12)}


@pytest.fixture
def show():
    hosts = []

    def make(**arguments):
        hosts.append(Host(draw_run_picker, left=LEFT, top=TOP, width=340.0, height=500.0, **arguments))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def rects(host, view):
    body = view.__gui_definition__[0]
    return [host.cache.graph.rect(node) for node, record in host.cache.records.items() if record[2] is body]


def row(host, index):
    """The window point in the middle of row `index` of the list."""
    (_, top, _, _), = rects(host, run_list)
    _, y, _, height = rects(host, run_row)[index]
    return LEFT + 50.0, TOP + top + y + height / 2


def press(host, point):
    result = host.frame(point, True)
    host.frame(down=False)
    return result


def test_rows_toggle_in_place(show):
    chosen = []
    host = show(input_value=chosen, options=RUNS)
    changed, value = press(host, row(host, 1))
    assert changed and value is chosen and chosen == ['lr1_seed1']
    assert press(host, row(host, 4)) == (True, ['lr1_seed1', 'lr1_seed4'])
    assert press(host, row(host, 1)) == (True, ['lr1_seed4'])


def test_search_hides_rows_but_keeps_choices(show):
    chosen = ['lr0_seed0', 'lr1_seed1']
    host = show(input_value=chosen, options=RUNS, query='lr1')
    assert len(rects(host, run_row)) == 4
    (x, y, width, height), = rects(host, draw_chip)          # only the hidden choice is a chip
    (left, top, _, _), = rects(host, draw_chips)
    press(host, (LEFT + left + x + width - 6.0, TOP + top + y + height / 2))
    assert chosen == ['lr1_seed1']
    assert rects(host, draw_chip) == []


def test_empty_options(show):
    host = show(input_value=[], options={})
    assert host.result in (None, (False, []))
    assert rects(host, run_row) == []
