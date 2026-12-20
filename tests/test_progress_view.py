"""`draw_progress` (view/common/progress_view.py): its size when it wraps, is fixed or fills, the values
outside 0 to 1, and that an unchanged share does not run it again.

The app is one bar at (10, 10), driven through the GL test host.
"""
import math

import pytest

from editor_host import Host
from meltygui.view.common import progress_view
from meltygui.view.common.progress_view import WIDE, draw_progress
from meltygui.view.common.value_view import LEAD

ROW = 13.0 + 2.0 * LEAD                 # a value view's row at the test context's font (see test_button_view.py)
LEFT, TOP = 10.0, 10.0


def app(input_value=0.5, **size):
    draw_progress(input_value, name='bar', left=LEFT, top=TOP, **size)


@pytest.fixture
def show():
    hosts = []

    def make(share, **size):
        hosts.append(Host(app, input_value=share, **size))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def size(host):
    body = draw_progress.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return tuple(host.cache.graph.rect(node)[2:])


def test_it_fills_across_and_wraps_its_height(show):
    width, height = size(show(0.5))
    assert width > WIDE and height == pytest.approx(ROW, abs=1.0)


def test_a_wrapping_bar_is_wide_and_one_row_high(show):
    assert size(show(0.5, width=None, height=None)) == pytest.approx((WIDE, ROW), abs=1.0)


def test_a_fixed_size_is_kept(show):
    assert size(show(0.5, width=90.0, height=40.0)) == (90.0, 40.0)


@pytest.mark.parametrize('share', [0.0, 1.0, -0.5, 2.5, math.nan, math.inf, None, 3])
def test_any_share_draws(show, share):
    assert size(show(share, width=90.0, height=None)) == pytest.approx((90.0, ROW), abs=1.0)


def test_an_unchanged_share_does_not_run_it_again(show, monkeypatch):
    runs = []
    look = progress_view.look
    monkeypatch.setattr(progress_view, 'look', lambda tint: runs.append(tint) or look(tint))
    host = show(0.25)
    first = len(runs)
    host.frame()
    host.frame()
    assert first >= 1 and len(runs) == first
    host.frame(input_value=0.75)
    assert len(runs) == first + 1
