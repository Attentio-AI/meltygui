"""`draw_readout` (view/common/readout_view.py): rows, sizes, exact digits and when its body runs."""
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui.view.common import readout_view
from meltygui.view.common.readout_view import GAP, SWATCH, draw_readout, exact
from meltygui.view.common.value_view import LEAD, PAD

ROW = 13.0 + 2.0 * LEAD           # value_view.row() at the test context's font

RUNS = {'a': (0.1 + 0.2, 2.0, float('nan')), 'long name': (float('inf'), -float('inf'), 3.0)}


def app(input_value=None, step=0, **size):
    return draw_readout(input_value, step=step, name='readout', left=10.0, top=10.0, **size)


@pytest.fixture
def show():
    hosts = []

    def make(value, **arguments):
        hosts.append(Host(app, input_value=value, **arguments))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def size(host):
    body = draw_readout.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return tuple(host.cache.graph.rect(node)[2:])


def test_exact_round_trips():
    assert exact(0.1 + 0.2) == '0.30000000000000004'
    assert exact(float('nan')) == 'nan'
    assert (exact(float('inf')), exact(-float('inf'))) == ('inf', '-inf')
    assert float(exact(1 / 3)) == 1 / 3


def test_height_wraps_to_rows(show):
    assert size(show(RUNS, step=0, width=200.0))[1] == 2 * ROW


def test_width_wraps_to_the_widest_row(show):
    host = show(RUNS, step=0, width=None)
    widest = max(PAD + SWATCH + 4 + imgui.calc_text_size(n).x + GAP + imgui.calc_text_size(exact(v[0])).x + PAD
                 for n, v in RUNS.items())
    assert size(host)[0] == pytest.approx(widest, abs=1.0)


def test_fixed_width_is_kept_and_clips(show):
    assert size(show(RUNS, width=40.0))[0] == 40.0


@pytest.mark.parametrize('value', [None, {}])
def test_nothing_to_show(show, value):
    host = show(value, width=None)
    host.frame()
    assert not host.cache.records or size(host)[1] == 0.0


@pytest.mark.parametrize('step', [-1, 3, 99, 2])
def test_missing_and_nan_steps_render(show, step):
    show(RUNS, step=step, width=200.0).frame()


def test_body_runs_only_for_new_arguments(show, monkeypatch):
    runs = []
    monkeypatch.setattr(readout_view, 'exact', lambda v: runs.append(v) or repr(float(v)))
    host = show(RUNS, step=0, width=200.0)
    first = len(runs)
    assert first
    host.frame()
    host.frame(step=0)
    assert len(runs) == first
    host.frame(step=1)
    assert len(runs) > first
