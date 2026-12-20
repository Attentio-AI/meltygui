"""`draw_brush` (view/common/brush_view.py): narrow an interval of the whole history, get back to it."""
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui.rust import draw_brush
from meltygui.view.common.brush_view import WHOLE
from meltygui.view.common.value_view import PAD
from strict_views import failures  # noqa: F401

pytestmark = pytest.mark.usefixtures('failures')

L, T, W, H = 10.0, 10.0, 200.0, 60.0                # 101 steps: two pixels a step
SERIES = {'a': tuple(float(s % 7) for s in range(101))}


@pytest.fixture
def host():
    made = Host(draw_brush, input_value=None, series=SERIES, left=L, top=T, width=W, height=H)
    yield made
    made.close()


def drag(host, start, stop):
    y = T + H - 10.
    host.frame((L + start, y), True)
    for i in range(1, 5):
        host.frame((L + start + (stop - start) * i / 4, y), True)
    host.frame((L + stop, y), False)
    return host.arguments['input_value']


def test_a_missing_span_stays_missing_until_a_gesture(host):
    assert host.frame() == (False, None)


def test_brush_then_whole(host):
    assert drag(host, 60., 100.) == (30, 50)
    across = imgui.calc_text_size(WHOLE).x + 2. * PAD
    host.click(L + W - PAD - across / 2, T + PAD + 5.)
    assert host.arguments['input_value'] == (0, 100)


def test_double_click_is_the_whole(host):
    drag(host, 60., 100.)
    host.click(L + 80., T + H - 10., count=2)
    assert host.arguments['input_value'] == (0, 100)


def test_no_series():
    made = Host(draw_brush, input_value=(3, 9), series={}, left=L, top=T, width=W, height=H)
    assert made.frame() == (False, (3, 9))
    made.close()
