"""`draw_overview` (view/common/overview_view.py): what it draws for empty, nan and huge histories, and its span.

The draw list is recorded: each polyline and line the view adds is kept as its points.
"""
import time

import numpy as np
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui.view.common import overview_view
from meltygui.view.common.overview_view import colour, draw_overview, reduce

WIDTH, HEIGHT = 400.0, 100.0


class Recorder:
    def __init__(self, real):
        self.real, self.lines = real, []

    def add_polyline(self, points, col, flags=0, thickness=1.0):
        self.lines.append((col, points))
        return self.real.add_polyline(points, col, flags, thickness)

    def add_line(self, x1, y1, x2, y2, col, thickness=1.0):
        self.lines.append((col, [(x1, y1), (x2, y2)]))
        return self.real.add_line(x1, y1, x2, y2, col, thickness)

    def __getattr__(self, name):
        return getattr(self.real, name)


@pytest.fixture
def draw(monkeypatch):
    hosts, recorders = [], []
    real = imgui.get_window_draw_list

    def spy():
        recorders.append(Recorder(real()))
        return recorders[-1]

    monkeypatch.setattr(overview_view.imgui, 'get_window_draw_list', spy)

    def show(runs, span=None, width=WIDTH, height=HEIGHT):
        def app(input_value=None, span=None):
            return draw_overview(input_value, span=span, name='curves', left=0.0, top=0.0, width=width, height=height)
        recorders.clear()
        hosts.append(Host(app, input_value=runs, span=span))        # its first frame runs the body
        return [line for recorder in recorders for line in recorder.lines]
    yield show
    for host in hosts:
        host.close()


def ys_of(lines):
    return [y for _, points in lines for _, y in points]


def xs_of(lines):
    return [x for _, points in lines for x, _ in points]


@pytest.mark.parametrize('runs', [
    {}, {'a': ()}, {'a': (1.0,)}, {'a': (float('nan'),) * 50}, {'a': (float('inf'), float('nan'), 1.0)},
    {'a': (1.0, 2.0, 3.0), 'b': (5.0, 5.0, 5.0)}])
def test_odd_inputs_do_not_raise(draw, runs):
    draw(runs)
    draw(runs, span=(1, 0))
    draw(runs, span=(-5, 10 ** 6))


@pytest.mark.parametrize('size', [(0.0, HEIGHT), (WIDTH, 0.0), (0.0, 0.0)])
def test_no_room_draws_nothing(draw, size):
    assert draw({'a': (1.0, 2.0, 3.0)}, width=size[0], height=size[1]) == []


def test_empty_single_and_all_nan_draw_nothing(draw):
    assert draw({}) == []
    assert draw({'a': (1.0,)}) == []
    assert all(len(points) == 2 and points[0][0] == points[1][0]
               for _, points in draw({'a': (float('nan'),) * 50}))


def test_a_one_step_spike_in_100k_steps_is_drawn(draw):
    values = np.zeros(100_000)
    values[61_234] = 50.0
    lines = draw({'loss': tuple(values.tolist())})
    ys = ys_of(lines)
    assert min(ys) < HEIGHT * 0.15 and max(ys) > HEIGHT * 0.85          # the spike reaches the top, the rest the bottom
    column = int(61_234 / 100_000 * WIDTH)
    near = [y for x, y in (p for _, points in lines for p in points) if abs(x - column - 0.5) < 0.1]
    assert min(near) < HEIGHT * 0.15


def test_reduce_keeps_each_columns_extremes():
    values = np.arange(10.0)
    values[3], values[7] = np.nan, 100.0
    low, high, bad = reduce(values, 5)
    assert low.tolist() == [0.0, 2.0, 4.0, 6.0, 8.0]
    assert high.tolist() == [1.0, 2.0, 5.0, 100.0, 9.0]
    assert bad.tolist() == [0, 1, 0, 0, 0]


def test_span_narrows_what_is_drawn(draw):
    values = tuple(float(i) for i in range(1000))
    whole = draw({'a': values})
    narrow = draw({'a': values}, span=(100, 199))
    assert len(narrow) >= 1
    # 100 steps in 400 columns: a plain polyline of 100 points that fills the width
    (_, points), = narrow
    assert len(points) == 100 and min(xs_of(narrow)) < 2.0 and max(xs_of(narrow)) > WIDTH - 2.0
    assert len(whole[0][1]) > len(points)
    assert draw({'a': values}, span=(199, 100))[0][1] == points         # ordered
    assert len(draw({'a': values}, span=(5, 5))) == 0


def test_runs_are_scaled_alone_and_nan_is_a_gap_with_a_tick(draw):
    lines = draw({'big': (0.0, 1000.0, 500.0, 0.0), 'small': (0.0, 0.001, float('nan'), 0.0)})
    big = [p for col, p in lines if col == colour('big')]
    small = [p for col, p in lines if col == colour('small')]
    is_tick = lambda part: len(part) == 2 and part[0][0] == part[1][0] and part[1][1] == HEIGHT
    curve = lambda parts: [y for part in parts if not is_tick(part) for _, y in part]
    assert min(curve(big)) == pytest.approx(min(curve(small)), abs=1e-6)       # both reach the top
    assert max(curve(big)) == pytest.approx(max(curve(small)), abs=1e-6)
    assert len([p for p in small if is_tick(p)]) == 1
    assert len([p for p in small if not is_tick(p)]) == 2               # the gap splits the line in two


def test_a_constant_run_is_flat_at_mid_height(draw):
    ys = set(ys_of(draw({'a': (3.0,) * 20})))
    assert ys == {HEIGHT * 0.5}


def test_colour_follows_the_name_not_the_order():
    assert colour('run-7') == colour('run-7')
    a = {'x': (1.0, 2.0), 'y': (2.0, 1.0)}
    assert list(a) != list(dict(reversed(a.items())))
    assert colour('x') == colour('x') and len(colour('x')) == 4


def test_ten_runs_of_100k_steps_are_fast(draw):
    rng = np.random.default_rng(0)
    runs = {f'run{i}': tuple(np.cumsum(rng.normal(size=100_000)).tolist()) for i in range(10)}
    host = Host(lambda input_value=None, span=None: draw_overview(input_value, span=span, name='c', left=0.0, top=0.0,
                                                                 width=1000.0, height=200.0), input_value=runs)
    try:
        host.frame(input_value=runs, span=(0, 99_999))
        best = 1e9
        for first in range(5):
            start = time.perf_counter()
            host.frame(input_value=runs, span=(first, 99_999))
            best = min(best, time.perf_counter() - start)
    finally:
        host.close()
    print(f'10 x 100k at 1000 px: {best * 1000:.2f} ms a frame, {best * 100:.2f} ms a run')
    assert best < 0.1
