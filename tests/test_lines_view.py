"""`draw_lines` (view/common/lines_view.py): bad input draws, the envelope keeps a spike, the body is fast."""
import math
import time

import pytest

from editor_host import Host
from meltygui.view.common.lines_view import INSET, curve, draw_lines, steps

NAN, INF = float('nan'), float('inf')


def draw(series, span=None, **size):
    host = Host(lambda **a: draw_lines(a['series'], a['span'], name='lines', left=0.0, top=0.0,
                                       width=size.get('width', 300.0), height=size.get('height', 80.0)),
                series=series, span=span)
    host.close()


@pytest.mark.parametrize('series, span', [
    ({'a': (1.0, 2.0, 3.0), 'b': (3.0, 1.0, 2.0)}, None),
    ({}, None), (None, None), ({'a': ()}, (0, 5)), ({'a': 5, 'b': 'xy', 'c': (1.0, None)}, None),
    ({'a': (1.0, 2.0, 3.0), 'b': (1.0,)}, None),
    ({'a': (1.0, NAN, INF, -INF, 2.0)}, None), ({'a': (NAN, NAN)}, None),
    ({'a': (1.0, 2.0, 3.0)}, (50, 90)), ({'a': (1.0, 2.0, 3.0)}, (2, 0)), ({'a': (1.0, 2.0)}, (-9, 'x')),
    ({'a': tuple(range(5000))}, (10, 4000)),
])
def test_draws_without_error(series, span):
    draw(series, span)


def test_steps_are_ordered_and_clamped():
    series = {'a': (0.0,) * 10, 'b': (0.0,) * 4}
    assert steps(series, None) == (0, 9)
    assert steps(series, (7, 2)) == (2, 7)
    assert steps(series, (-5, 99)) == (0, 9)
    assert steps({}, None) is None


def test_one_point_per_step_at_cell_centres():
    points = curve((0.0, 1.0, 0.0, 1.0), 0, 3, 100.0, 50.0)
    assert [x for x, _ in points] == [12.5, 37.5, 62.5, 87.5]
    assert points[1][1] == INSET and points[0][1] == 50.0 - INSET
    assert curve((5.0, 5.0), 0, 1, 10.0, 40.0)[0][1] == 20.0          # flat sits in the middle


def test_span_shifts_the_cells():
    points = curve(tuple(range(10)), 4, 5, 100.0, 50.0)
    assert [x for x, _ in points] == [25.0, 75.0]


def test_a_single_step_spike_survives_the_column_reduction():
    values = [0.0] * 200_000
    values[123_457] = 1.0
    points = curve(tuple(values), 0, len(values) - 1, 500.0, 60.0)
    assert min(y for _, y in points) == INSET                         # the spike reaches the top inset
    assert max(y for _, y in points) == 60.0 - INSET
    assert len(points) <= 2 * 500 + 2


def test_non_finite_steps_are_skipped():
    points = curve((0.0, NAN, 1.0, INF, 2.0), 0, 4, 100.0, 50.0)
    assert [x for x, _ in points] == [10.0, 50.0, 90.0]
    assert all(math.isfinite(y) for _, y in points)
    assert curve((NAN, NAN), 0, 1, 10.0, 10.0) == []


def test_body_time_for_eight_long_series():
    series = {f's{k}': tuple(math.sin(i * 0.001 * (k + 1)) for i in range(200_000)) for k in range(8)}
    begin = time.perf_counter()
    for values in series.values():
        curve(values, 0, 199_999, 1600.0, 120.0)
    assert time.perf_counter() - begin < 0.25
