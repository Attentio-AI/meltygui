"""Drive draw_lines through the hidden host: edge inputs, wrapping, idle and the frame time of a crowd."""
import math
import time

import pytest
from editor_host import Host

from meltygui.view.common.lines_view import draw_lines, level

NAN, INF = math.nan, math.inf


@pytest.fixture
def show():
    hosts = []

    def open_view(**arguments):
        host = Host(draw_lines, left=10.0, top=10.0, **arguments)
        hosts.append(host)
        host.frame()
        return host

    yield open_view
    for host in hosts:
        host.close()


def test_level():
    assert level(1., (0., 1.), 100.) < level(0., (0., 1.), 100.)
    assert 0. < level(1., (0., 1.), 100.) < 10. and 90. < level(0., (0., 1.), 100.) < 100.
    assert level(7., (7., 7.), 100.) == 50.


def test_empty_and_flat(show):
    show(input_value={}, width=200., height=100.)
    show(input_value={'a': ()}, width=200., height=100.)
    show(input_value={'a': (2., 2., 2.), 'b': (2.,)}, width=200., height=100.)


def test_nan_inf_and_ragged(show):
    host = show(input_value={'a': (1., NAN, 3., INF, -INF, 2., 5.), 'b': (NAN, NAN), 'c': (1., 2.)},
                width=200., height=100.)
    host.frame(bounds=(0., 10.), bold='a')
    host.frame(bounds=(5., 5.))


def test_span_narrower_than_data(show):
    data = {'a': tuple(float(i % 7) for i in range(1000))}
    host = show(input_value=data, span=(100, 120), width=200., height=100.)
    host.frame(span=(990, 2000))
    host.frame(span=(-50, 5))
    host.frame(span=(7, 7))
    host.frame(span=(500, 400))


def test_reduced_columns_with_gaps(show):
    data = {'a': tuple(NAN if 300 < i < 700 else float(i % 13) for i in range(5000))}
    show(input_value=data, width=100., height=80., bold='a')


def test_bold_and_unknown_bold(show):
    data = {'a': (1., 2., 3.), 'b': (3., 2., 1.)}
    host = show(input_value=data, bold='a', width=200., height=100.)
    host.frame(bold='zzz')
    host.frame(bold=None)


def test_wrap(show):
    host = show(input_value={'a': (1., 2., 3.)}, width=None, height=None)
    host.frame(width=None, height=None)
    host.frame(width=150., height=None)
    host.frame(width=None, height=60.)


def test_no_idle_runs(show):
    host = show(input_value={'a': (1., 2., 3.)}, width=200., height=100.)
    host.frame()
    executor = host.cache.executor
    before = executor.runs
    host.frame()
    assert executor.runs == before


class Stamp:
    """The draw list of the body, stamping the time of its last call."""

    def __init__(self, real, marks):
        self.real, self.marks = real, marks

    def __getattr__(self, name):
        if name == 'pop_clip_rect':
            self.marks.append(time.perf_counter())
        return getattr(self.real, name)


def test_crowd_frame_time(show, monkeypatch):
    from meltygui.view.common import lines_view, series_view
    data = {f'run{i}': tuple(math.sin(i + s / 50.) + s * 1e-4 for s in range(10_000)) for i in range(100)}
    host = show(input_value=data, width=2000., height=400.)
    marks = []
    real = lines_view.imgui.get_window_draw_list
    monkeypatch.setattr(lines_view.imgui, 'get_window_draw_list', lambda: Stamp(real(), marks))

    entry = []
    made = lines_view.array
    monkeypatch.setattr(lines_view, 'array', lambda *a: entry.append(time.perf_counter()) or made(*a))

    def body(**arguments):
        """Milliseconds from the body's first call to its last draw call."""
        marks.clear()
        entry.clear()
        host.frame(**arguments)
        return (marks[-1] - entry[0]) * 1e3

    series_view.ARRAYS.clear()
    cold = body(bold='run0')                    # first frame: the arrays are made
    warm = min(body(bold=f'run{i}') for i in range(1, 8))
    print(f'body 100 x 10000 at 2000 px: warm {warm:.2f} ms, first {cold:.2f} ms')
    assert warm < 8.
