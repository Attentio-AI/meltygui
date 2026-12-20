"""`draw_axis` (view/common/axis_view.py): its tick choice, and its height as a view."""
import pytest

from editor_host import Host
from meltygui.view.common.axis_view import GAP, draw_axis, label, ticks
from meltygui.view.common.value_view import LEAD

ROW = 13.0 + 2.0 * LEAD


def measure(text):
    return 7.0 * len(text)


SPANS = [(0, 0), (0, 4), (0, 199999), (123, 130), (-50, 50), (10**12, 10**12 + 30), (5, 3), (0, 9)]


@pytest.mark.parametrize('span', SPANS)
def test_labels_never_overlap_and_ticks_are_integer_steps_inside(span):
    low, high = sorted(span)
    for width in (0, 1, 10, 25, 60, 120, 333, 800, 1900):
        found = ticks(*span, width, measure)
        edge = -1e9
        for step, x, text in found:
            assert type(step) is int and low <= step <= high
            assert x == pytest.approx((step - low + 0.5) * width / (high - low + 1))
            size = measure(text)
            left = min(max(x - size / 2, 0.0), width - size)
            assert left >= 0 and left + size <= width
            assert left >= edge + GAP - 1e-9
            edge = left + size


def test_small_spans_label_every_step_and_big_ones_compactly():
    assert [s for s, _, _ in ticks(0, 4, 800, measure)] == [0, 1, 2, 3, 4]
    assert [t for _, _, t in ticks(5, 5, 100, measure)] == ['5']
    big = [t for _, _, t in ticks(0, 199999, 600, measure)]
    assert big and all(t.endswith('k') or t == '0' for t in big)
    assert ticks(None, None, 100, measure) == [] and ticks(0, 5, -3, measure) == []


def test_labels_name_their_step():
    assert [label(v) for v in (0, 999, 1000, 1200, 12345, 250000, 3000000, -1500)] == \
        ['0', '999', '1k', '1.2k', '12345', '250k', '3M', '-1.5k']


@pytest.mark.parametrize('span', [(0, 99), None, (), (9, 0), (7, 7), (-5, 10**15), 'ab', (1,)])
def test_draws_and_wraps_to_one_row(span):
    host = Host(lambda **a: draw_axis(span, name='axis', left=10.0, top=10.0, width=300.0, **a))
    try:
        host.frame()
        body = draw_axis.__gui_definition__[0]
        (node,) = [n for n, r in host.cache.records.items() if r[2] is body]
        assert tuple(host.cache.graph.rect(node)[2:]) == pytest.approx((300.0, ROW), abs=1.0)
    finally:
        host.close()


def test_one_axis_has_one_format():
    assert [label(v, 50) for v in (6000, 6050, 6100)] == ['6000', '6050', '6100']
    assert [label(v, 100) for v in (6000, 6100)] == ['6k', '6.1k']
    texts = [t for _, _, t in ticks(5970, 6670, 944, measure)]
    assert all(t.endswith('k') for t in texts) or not any(t.endswith('k') for t in texts)
