"""`draw_readout` (view/common/readout_view.py): exact values, wrapped height, narrow boxes."""
import pytest

from editor_host import Host
from meltygui.view.common.readout_view import NONE, draw_readout, exact, wrapped

RUNS = {'loss': (0.1, 1e-08, 3), 'acc': (0.5, float('nan'), 4.0)}


@pytest.fixture
def show():
    hosts = []

    def make(runs, **arguments):
        hosts.append(Host(draw_readout, input_value=runs, **arguments))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def height(host):
    body = draw_readout.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return host.cache.graph.rect(node)[3]


def test_exact_formatting():
    assert exact(0.1) == '0.1'
    assert exact(1e-08) == '1e-08'
    assert exact(3) == '3'
    assert exact(3.0) == '3.0'
    assert exact(float('nan')) == NONE
    assert exact(None) == NONE


def test_wrapped_height_for_none_and_several(show):
    for runs in ({}, {'a': (1.0,)}, RUNS, {n: (1.0,) for n in 'abcde'}):
        host = show(runs, step=0, width=200.0, height=None)
        assert height(host) == pytest.approx(wrapped(len(runs)), abs=1)
    assert wrapped(3) > wrapped(0)


def test_fixed_height_and_out_of_range_and_step_none(show):
    host = show(RUNS, step=99, width=200.0, height=40.0)
    assert height(host) == 40.0
    host.frame(step=None)
    host.frame(step=-1)
    host.frame(step=2)
    assert height(host) == 40.0


def test_long_name_in_a_narrow_box(show):
    host = show({'a' * 200: (1.0,)}, step=0, width=60.0, height=None)
    host.frame(width=1.0)
    assert height(host) == pytest.approx(wrapped(1), abs=1)


def test_empty_and_missing(show):
    show({}, step=None, width=100.0, height=None)
    show(None, step=0, width=100.0, height=None)
