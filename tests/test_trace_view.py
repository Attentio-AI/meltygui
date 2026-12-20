"""`draw_trace` (view/common/trace_view.py): scrub the plot, read the values there."""
import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.rust import draw_trace
from meltygui.view.common.trace_view import GAP, values
from strict_views import failures  # noqa: F401

pytestmark = pytest.mark.usefixtures('failures')

L, T, W, H = 10.0, 10.0, 400.0, 200.0               # narrower than NARROW: the values go under the plot
SERIES = {'a': (0., 1., 2., 3., 4.), 'b': (4., 3., 2., 1., 0.)}


def test_values_at_a_step():
    assert values(SERIES, 1) == {'a': 1., 'b': 3.}
    assert values(SERIES, 9) == {'a': None, 'b': None}
    assert values({}, 0) == {}


@pytest.mark.parametrize('width', (W, 1400.))
def test_a_press_scrubs_to_an_int_step_and_keys_follow(width):
    host = Host(draw_trace, input_value=0, series=SERIES, span=(1, 4), left=L, top=T, width=width, height=H)
    plot = width - 400. - 8. if width >= 1200. else width
    host.frame((L + plot * 2 / 3, T + 20.), True)
    changed, step = host.frame((L + plot * 2 / 3, T + 20.), False)
    assert host.arguments['input_value'] == 3 and type(host.arguments['input_value']) is int
    assert host.frame(keys=[(glfw.KEY_RIGHT, 0)]) == (True, 4)
    assert host.frame(keys=[(glfw.KEY_RIGHT, 0)]) == (False, 4)          # the span ends there
    host.close()


def test_empty_and_missing_series():
    host = Host(draw_trace, input_value=0, series=None, left=L, top=T, width=W, height=H)
    assert host.frame() == (False, 0)
    host.close()


def test_hovering_previews_the_values_without_moving_the_step():
    host = Host(draw_trace, input_value=0, series=SERIES, span=(0, 4), left=L, top=T, width=W, height=H,
                return_extras=True)
    host.frame((L + W * 3 / 4, T + 20.))
    host.frame((L + W * 3 / 4, T + 21.))
    changed, step, trace = host.frame()
    assert (changed, step) == (False, 0) and trace.probe.step == 3
    host.frame((L + W * 3 / 4, T + H + 50.))                           # away: back to the step
    assert host.frame()[2].probe.step is None
    host.close()
