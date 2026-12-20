"""`draw_ruler` (view/common/ruler_view.py): its ticks, labels and wrapped height."""
import pytest

from editor_host import Host
from meltygui.view.common.lines_view import INSET, place
from meltygui.view.common.ruler_view import MIN_GAP, TICK, compact, draw_ruler, ticks


def nice(step):
    while step % 10 == 0 and step > 1:
        step //= 10
    return step in (1, 2, 5)


@pytest.mark.parametrize('span, width', [
    ((0, 3), 400.0), ((0, 3), 20.0), ((0, 99), 600.0), ((0, 99), 100.0), ((0, 999), 300.0),
    ((13, 4817), 800.0), ((0, 2_000_000), 900.0), ((-50, 50), 500.0), ((0, 10), 1e6)])
def test_ticks_are_nice_whole_and_apart(span, width):
    found = ticks(span, width)
    assert all(span[0] <= t <= span[1] for t in found)
    steps = {b - a for a, b in zip(found, found[1:])}
    assert len(steps) <= 1
    for step in steps:
        assert nice(step) and step >= 1
        gap = place(found[1], span, width) - place(found[0], span, width)
        assert gap >= MIN_GAP - 1e-6
    if len(found) > 1:                          # no finer step would still fit
        step = steps.pop()
        assert step == 1 or (step / 2.5) * (width - 2 * INSET) / (span[1] - span[0]) < MIN_GAP


def test_tiny_and_huge_spans():
    assert ticks((0, 3), 400.0) == [0, 1, 2, 3]
    assert ticks((0, 2_000_000), 900.0)[:3] == [0, 200_000, 400_000]
    assert ticks((0, 99), 600.0) == list(range(0, 100, 20))


def test_compact():
    assert [compact(n) for n in (0, 950, 999, 1000, 1500, 12_000, 999_950, 1_200_000, -1500)] == [
        '0', '950', '999', '1k', '1.5k', '12k', '1M', '1.2M', '-1.5k']


def test_single_step_and_none():
    assert ticks((7, 7), 300.0) == [7]
    assert ticks(None, 300.0) == []
    assert ticks((5, 2), 300.0) == [5]


def height_of(**arguments):
    host = Host(lambda **a: draw_ruler(name='ruler', left=0.0, top=0.0, **a), **arguments)
    try:
        host.frame()
        body = draw_ruler.__gui_definition__[0]
        (node,) = [n for n, record in host.cache.records.items() if record[2] is body]
        return host.cache.graph.rect(node)[3]
    finally:
        host.close()


def test_height_wraps_to_a_tick_and_a_row():
    wrapped = height_of(input_value=(0, 100), width=400.0, height=None)
    assert wrapped > TICK
    assert height_of(input_value=None, width=400.0, height=None) == wrapped
    assert height_of(input_value=(4, 4), width=400.0, height=None) == wrapped
    assert height_of(input_value=(0, 100), width=400.0, height=50.0) == 50.0
