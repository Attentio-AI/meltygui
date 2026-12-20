"""`draw_trace` (view/common/trace_view.py): a press on the curves scrubs, and the readout is exact."""
import pytest
from editor_host import Host

from meltygui.view.common.scrub_view import column, draw_scrub, step_at
from meltygui.view.common.trace_view import bounds, chips, draw_trace

LEFT, TOP, WIDE, HIGH = 10.0, 10.0, 400.0, 240.0
RUNS = {'a': (1.0, 0.5, 0.25, 0.125, 0.1), 'b': (2.0, 1.0 / 3.0, 0.2, float('nan'), 0.05)}


@pytest.fixture
def show():
    hosts = []

    def make(**arguments):
        host = Host(draw_trace, left=LEFT, top=TOP, width=WIDE, height=HIGH, **arguments)
        hosts.append(host)
        host.frame()
        return host
    yield make
    for host in hosts:
        host.close()


def rect(host, view):
    body = view.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return host.cache.graph.rect(node)


def test_a_press_on_the_curves_sets_the_step(show):
    host = show(input_value=0, series=RUNS, span=(1, 4))
    x, y, wide, high = rect(host, draw_scrub)
    assert (x, y, wide) == (0.0, 0.0, WIDE) and high > 100.0
    at = column(3, 1, 4, wide)
    result = host.frame((LEFT + at, TOP + high / 2), True)
    assert result == (True, 3) and step_at(at, 1, 4, wide) == 3
    host.arguments['input_value'] = 3
    assert host.frame((LEFT + at, TOP + high / 2), False) == (False, 3)


def test_readout_is_exact_and_ordered():
    texts = [text for _, text in chips(RUNS, 1)]
    assert texts == ['step 1', 'a  0.5', f'b  {1.0 / 3.0!r}']
    assert chips(RUNS, 3)[2][1] == 'b  nan'
    assert chips({'short': (1.0,)}, 2)[1][1] == 'short  none'


def test_span_is_clamped_and_kept_when_it_fits():
    span = (1, 3)
    assert bounds(RUNS, span) is span
    assert bounds(RUNS, (-5, 99)) == (0, 4)
    assert bounds(RUNS, None) == (0, 4)
    assert bounds({}, None) == (0, -1)


def test_empty_and_missing_inputs_draw(show):
    host = show(input_value=None, series={})
    assert host.result == (False, None)
    host = show(input_value=None, series=None)
    assert host.result == (False, None)
    host = show(input_value=7, series=RUNS, span=(4, 2))
    assert host.result == (False, 7)


def test_idle_frames_run_nothing_and_a_scrub_runs_the_trace_once(show, monkeypatch):
    from meltygui.view.common import plot_view, trace_view
    runs, computes = [], []
    monkeypatch.setattr(trace_view, 'chips', lambda *a, original=trace_view.chips: runs.append(a) or original(*a))
    monkeypatch.setattr(plot_view, 'compute', lambda *a, original=plot_view.compute: computes.append(a) or original(*a))
    host = show(input_value=0, series=RUNS, span=(0, 4))
    runs.clear(), computes.clear()
    for _ in range(5):
        host.frame()
    assert runs == [] and computes == []
    host.frame(input_value=2)
    assert len(runs) == 1 and computes == []          # the step alone repaints the dots, not the curves
