"""Drive draw_range through real frames: sweep, band, edges, whole, empty and huge counts."""
import pytest
from editor_host import Host

from meltygui.view.common.range_view import draw_range

W, H = 400, 40


@pytest.fixture
def show():
    hosts = []

    def open_range(span=None, count=100, width=W):
        host = Host(draw_range, input_value=span, count=count, left=0.0, top=0.0, width=width, height=H)
        hosts.append(host)
        host.width = width
        host.frame()
        return host

    yield open_range
    for host in hosts:
        host.close()


def span_of(host):
    return host.arguments['input_value']


def drag(host, *xs):
    """Press at the first x, move through the rest, release at the last."""
    y = H / 2
    host.frame((xs[0], y), True)
    for x in xs[1:]:
        host.frame((x, y), True)
    host.frame((xs[-1], y), False)


def test_sweep_both_directions(show):
    host = show()
    drag(host, 100, 200)
    assert span_of(host) == (25, 50)
    host = show()
    drag(host, 200, 100)
    assert span_of(host) == (25, 50)


def test_band_drag_moves_and_stops_at_the_ends(show):
    host = show((20, 39))
    drag(host, 120, 160)                       # 10 steps right
    assert span_of(host) == (30, 49)
    drag(host, 160, 1000)
    assert span_of(host) == (80, 99)
    drag(host, 360, -500)
    assert span_of(host) == (0, 19)


def test_edge_drag_swaps_and_reverses_in_one_drag(show):
    host = show((20, 39))
    y = H / 2
    host.frame((80, y), True)                  # the lo edge at step 20
    host.frame((40, y), True)
    assert span_of(host) == (10, 39)
    host.frame((240, y), True)                 # past the hi edge: roles swap
    assert span_of(host) == (39, 60)
    host.frame((120, y), True)                 # back again
    assert span_of(host) == (30, 39)
    host.frame((120, y), False)


def test_one_step_band_is_grabbable(show):
    host = show((50, 50))
    drag(host, 200, 300)
    assert span_of(host) == (50, 75)


def test_double_click_returns_the_whole_and_plain_click_does_nothing(show):
    host = show((20, 39))
    drag(host, 300, 300)
    assert span_of(host) == (20, 39) and host.result == (False, (20, 39))
    host.click(300, H / 2, 2)
    assert span_of(host) == (0, 99)
    host.frame((10, 10), False)
    assert host.result[0] is False


def test_none_empty_and_single(show):
    assert show(None).result == (False, None)
    host = show(None, count=0)
    assert host.result == (False, None)
    host.click(100, 10, 2)
    assert host.result == (False, None)
    host = show((3, 9), count=1)
    assert host.result == (False, (3, 9))
    drag(host, 50, 300)
    assert span_of(host) == (3, 9)             # clamped to (0, 0): nothing changed
    host.click(100, 10, 2)
    assert span_of(host) == (3, 9)


def test_clamping_is_not_a_change(show):
    host = show((-5, 500), count=10)
    assert host.result == (False, (-5, 500))
    drag(host, 100, 100)
    assert span_of(host) == (-5, 500)


def test_million_steps_reach_both_ends_as_ints(show):
    host = show(None, count=10 ** 6, width=800)
    drag(host, 400, 800)
    assert span_of(host) == (500000, 999999)
    drag(host, 400, 0)
    assert span_of(host)[0] == 0
    lo, hi = span_of(host)
    assert type(lo) is int and type(hi) is int
    drag(host, 799, 1)
    assert span_of(host)[0] == 0


def test_few_steps(show):
    host = show(None, count=5)
    drag(host, 90, 310)
    assert span_of(host) == (1, 3)
    drag(host, 399, 1)
    assert span_of(host) == (0, 4)


def test_idle_frames_report_nothing(show):
    host = show((10, 20))
    for _ in range(3):
        assert host.frame() == (False, (10, 20))
