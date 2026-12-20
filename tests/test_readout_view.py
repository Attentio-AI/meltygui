"""`draw_readout` (view/common/readout_view.py): values at a step, the run under the pointer, its height."""
import pytest

from editor_host import Host
from meltygui.view.common.readout_view import draw_readout
from meltygui.view.common.value_view import row

LEFT, TOP, WIDTH = 10.0, 10.0, 240.0
RUNS = {'a': (1.0, 2.0, 3.0), 'b': (0.5, float('nan')), 'c': (9.0, 8.0, 7.0, 6.0)}


@pytest.fixture
def show():
    hosts = []

    def make(step=1, series=RUNS, **size):
        host = Host(draw_readout, input_value=None, series=series, step=step, left=LEFT, top=TOP, width=WIDTH, **size)
        hosts.append(host)
        host.frame()
        return host
    yield make
    for host in hosts:
        host.close()


def size(host):
    body = draw_readout.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return tuple(host.cache.graph.rect(node)[2:])


def point(host, index):
    """Pointer position over the row of run `index` (the header is row -1 + 1)."""
    line = size(host)[1] / (len(host.arguments['series']) + 1)
    return LEFT + 20.0, TOP + (index + 1.5) * line


def test_empty_and_none_series_are_one_dim_row(show):
    for series in (None, {}):
        host = show(series=series, height=None)
        assert host.result == (False, None)
        assert size(host)[1] == pytest.approx(row(), abs=1)


def test_missing_step_shows_names_only(show):
    host = show(step=None, height=None)
    assert host.result == (False, None)
    assert size(host)[1] == pytest.approx(4 * row(), abs=1)


def test_step_beyond_length_and_nan_do_not_fail(show):
    host = show(step=3, height=None)       # only c reaches step 3
    assert host.result == (False, None)
    host.frame(step=1)                      # b is nan here
    host.frame(step=-1)
    host.frame(step=99)
    assert host.result == (False, None)


def test_wrapped_height_grows_with_rows(show):
    one = show(series={'a': (1.0,)}, height=None)
    three = show(height=None)
    assert size(one)[1] == pytest.approx(2 * row(), abs=1)
    assert size(three)[1] == pytest.approx(4 * row(), abs=1)
    assert size(three)[0] == pytest.approx(WIDTH, abs=1)
    three.frame(series={**RUNS, 'd': (1.0,)})
    assert size(three)[1] == pytest.approx(5 * row(), abs=1)


def test_hover_reports_the_row_then_none(show):
    host = show(height=None)
    assert host.frame(point(host, 1)) == (True, 'b')
    assert host.frame(point(host, 1)) == (False, 'b')
    assert host.frame(point(host, 2)) == (True, 'c')
    assert host.frame((-100.0, -100.0)) == (True, None)
    assert host.frame((-101.0, -100.0)) == (False, None)


def test_a_given_highlight_shows_until_the_pointer_leaves(show):
    host = show(height=None)
    assert host.frame(input_value='c') == (False, 'c')
    host.frame(point(host, 0))
    assert host.frame((-100.0, -100.0)) == (True, None)
    assert host.frame(input_value='zz') == (True, None)    # a run not shown is no highlight


def test_header_is_no_run(show):
    host = show(height=None)
    host.frame(point(host, 1))
    x, y = point(host, -1)
    assert host.frame((x, y)) == (True, None)


def test_no_idle_runs(show):
    host = show(height=None)
    host.frame(point(host, 0))
    host.frame()
    executor = host.cache.executor
    before = executor.runs
    host.frame()
    assert executor.runs == before
