"""`draw_axis` (view/common/axis_view.py): its ticks, labels and wrapped height."""
import pytest
from editor_host import Host

from meltygui.view.common.axis_view import GAP, TICK, centre, draw_axis, short, ticks

SPANS = ((0, 0), (0, 1), (0, 9), (3, 7), (0, 99_999))


@pytest.fixture
def show():
    hosts = []

    def make(span, **size):
        hosts.append(Host(draw_axis, input_value=span, left=10.0, top=10.0, **size))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


@pytest.mark.parametrize('span', SPANS)
def test_ticks_are_integers_inside_the_span_and_never_overlap(span):
    lo, hi = span
    for width in range(50, 3001, 7):
        for label in (12, 24, 40):
            steps = ticks(span, width, label)
            assert steps and all(type(s) is int and lo <= s <= hi for s in steps)
            xs = [centre(width * .5 if hi <= lo else (s - lo) / (hi - lo) * width, label, width) for s in steps]
            assert all(b - a >= label + GAP for a, b in zip(xs, xs[1:])), (width, label, steps)


def test_a_wider_box_gets_more_ticks():
    assert len(ticks((0, 99_999), 3000, 30)) > len(ticks((0, 99_999), 300, 30))
    assert ticks((0, 9), 3000, 10) == list(range(10))


@pytest.mark.parametrize('step, text', [(0, '0'), (7, '7'), (999, '999'), (1000, '1k'), (1200, '1.2k'),
                                        (1250, '1.25k'), (99_950, '99.95k'), (999_999, '1M'),
                                        (3_000_000, '3M'), (2_500_000_000, '2.5B'), (-1200, '-1.2k')])
def test_short(step, text):
    assert short(step) == text


def test_the_height_wraps_to_a_row_and_a_tick(show):
    host = show((0, 100))
    body = draw_axis.__gui_definition__[0]
    (node,) = [n for n, record in host.cache.records.items() if record[2] is body]
    _, _, width, height = host.cache.graph.rect(node)
    assert width > 100
    assert TICK + 8 <= height <= TICK + 30


def test_none_and_single_step_keep_the_row(show):
    body = draw_axis.__gui_definition__[0]
    for span in (None, (5, 5)):
        host = show(span)
        (node,) = [n for n, record in host.cache.records.items() if record[2] is body]
        assert host.cache.graph.rect(node)[3] >= TICK + 8


def test_no_idle_runs(show):
    host = show((0, 100))
    host.frame()
    executor = host.cache.executor
    before = executor.runs
    host.frame()
    assert executor.runs == before
