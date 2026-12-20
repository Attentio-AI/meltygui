"""`draw_lines` (view/common/lines_view.py): the plotted range, empty and degenerate input, and its speed."""
import math
import time

import pytest

from editor_host import Host
from meltygui.view.common.lines_view import draw_lines, extent
from strict_views import failures  # noqa: F401

pytestmark = pytest.mark.usefixtures('failures')

NAN = math.nan


def test_extent_pads_the_range():
    lo, hi = extent({'a': (0., 10.), 'b': (2., 5.)}, (0, 1))
    assert (lo, hi) == pytest.approx((-.6, 10.6))


def test_extent_flat_data_gets_one_each_side():
    assert extent({'a': (3., 3., 3.)}, (0, 2)) == (2., 4.)


def test_extent_skips_non_finite():
    assert extent({'a': (NAN, 0., math.inf, 10., -math.inf)}, (0, 4)) == pytest.approx((-.6, 10.6))


def test_extent_without_data():
    assert extent({}, (0, 0)) == (0., 1.)
    assert extent({'a': ()}, (0, 5)) == (0., 1.)
    assert extent({'a': (NAN, NAN)}, (0, 1)) == (0., 1.)


def test_extent_uses_only_the_span():
    assert extent({'a': (100., 0., 10., -50.)}, (1, 2)) == pytest.approx((-.6, 10.6))
    assert extent({'a': (1., 2.)}, (5, 9)) == (0., 1.)          # span past the data


def test_extent_defaults_to_the_whole_series():
    assert extent({'a': (0., 10.)}, None) == extent({'a': (0., 10.)}, (0, 1))


@pytest.fixture
def show():
    hosts = []

    def make(series, **arguments):
        host = Host(draw_lines, input_value=series, left=10., top=10., width=300., height=120., **arguments)
        hosts.append(host)
        host.frame()
        return host
    yield make
    for host in hosts:
        host.close()


@pytest.mark.parametrize('series, arguments', [
    ({}, {}),
    ({}, {'span': (0, 0), 'marker': 0}),
    ({'a': ()}, {}),
    ({'a': (1.,)}, {}),
    ({'a': (1., 2., 3.)}, {'span': (1, 1)}),
    ({'a': (1., 2., 3.)}, {'span': (2, 2), 'marker': 2}),
    ({'a': (1., NAN, 3., 4.), 'b': (1., 2.)}, {'marker': 99}),
    ({'a': (NAN, NAN)}, {}),
    ({'a': tuple(range(5000))}, {'span': (10, 4000), 'marker': 100}),
    ({'a': (1., NAN, 2.) * 3000}, {}),
])
def test_draws_without_error(show, series, arguments):
    host = show(series, **arguments)
    assert host.result == (False, series)       # read only: never changed


def test_a_decimated_span_matches_its_pixel_columns():
    from meltygui.view.common.lines_view import points
    import numpy as np
    part = np.sin(np.arange(10000) / 50.)
    (run,) = points(part, 0, part, (0, 9999), 100., 50., -1., 1.)
    assert len(run) == 200 and all(0. <= x <= 100. for x, _ in run)


def test_speed_six_series_of_100000_steps(show):
    import random
    rng = random.Random(1)
    series = {f's{i}': tuple(rng.random() for _ in range(100000)) for i in range(6)}
    host = Host(draw_lines, input_value=series, left=10., top=10., width=1200., height=300.)
    try:
        host.frame()
        runs = []
        for i in range(20):
            start = time.perf_counter()
            host.frame(marker=i)                # a new marker makes the body run again
            runs.append(time.perf_counter() - start)
        print(f'draw_lines frame 6x100000 at 1200: best {min(runs) * 1e3:.2f} ms')
        assert min(runs) < .005
    finally:
        host.close()


def test_a_decimated_path_never_doubles_back():
    """Columns alternate high-to-low and low-to-high, so a thick line turns at most a right angle."""
    from meltygui.view.common.lines_view import shape
    import numpy as np
    part = np.random.default_rng(0).normal(size=4000)
    x, y, _ = shape(part, 0, part, (0, 3999), 100., )
    assert all(y[0::4] >= y[1::4]) and all(y[2::4] <= y[3::4])
