"""draw_run_picker (view/common/run_picker_view.py): rows toggle runs in the selection list in
place; the search hides rows, never selections, which wait as chips."""
import pytest
from editor_host import Host

from meltygui.rust import draw_chip, draw_run_picker
from meltygui.view.common.run_picker_view import run_row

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


def press(host, x, y):
    result = host.frame((x, y), True)
    host.frame(down=False)
    return result


def test_rows_toggle_in_place(show):
    chosen = []
    host = show(input_value=chosen, options=RUNS)
    x, y, width, height = rects(host, run_row)[1]
    list_top = 500.0 - rects(host, run_row)[0][1]           # rows are placed in the list
    point = (LEFT + 50.0, TOP + rects(host, draw_run_picker)[0][1] + y + height / 2)
    del list_top
    changed, value = press(host, LEFT + 50.0, host_row_y(host, 1))
    assert changed and value is chosen and chosen == ['lr1_seed1']
    assert press(host, LEFT + 50.0, host_row_y(host, 1)) == (True, [])


def host_row_y(host, index):
    """The window y of the middle of row `index` of the list."""
    from meltygui.view.common.run_picker_view import run_list
    (_, top, _, _), = rects(host, run_list)
    _, y, _, height = rects(host, run_row)[index]
    return TOP + top + y + height / 2


def test_search_hides_rows_but_keeps_choices(show):
    chosen = ['lr0_seed0']
    host = show(input_value=chosen, options=RUNS, query='lr1')
    assert len(rects(host, run_row)) == 4
    (x, y, width, height), = rects(host, draw_chip)          # the hidden choice waits as a chip
    assert chosen == ['lr0_seed0']
    press(host, LEFT + x + width - 6.0, TOP + y + height / 2)
    assert chosen == []


def test_empty_options(show):
    host = show(input_value=[], options={})
    assert host.result in (None, (False, []))
    assert rects(host, run_row) == []
