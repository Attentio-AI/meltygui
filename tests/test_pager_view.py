"""`draw_pager` (view/common/pager_view.py): step, jump by typing, and stay inside 1..total.

The app is one pager at (10, 10), 300 wide, driven through the GL test host.
"""
import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.view.common.pager_view import draw_pager

LEFT, TOP, WIDE = 10.0, 10.0, 300.0
Y = TOP + 6.0


def app(input_value=1, **arguments):
    return draw_pager(input_value, name='pager', left=LEFT, top=TOP, width=WIDE, **arguments)


@pytest.fixture
def host():
    made = Host(app, input_value=1, total=5)
    yield made
    made.close()


def test_next_and_back_step_and_stop_at_the_ends(host):
    host.click(LEFT + WIDE - 4.0, Y)
    assert host.arguments['input_value'] == 2
    for _ in range(2):
        host.click(LEFT + 4.0, Y)
    assert host.arguments['input_value'] == 1            # no page 0


def test_typing_a_page_jumps_there_and_is_clamped(host):
    host.click(LEFT + 60.0, Y)                           # open the field
    host.frame(keys=[(glfw.KEY_A, glfw.MOD_CONTROL)], text='4')
    host.frame(keys=[(glfw.KEY_ENTER, 0)])
    assert host.arguments['input_value'] == 4
    host.click(LEFT + 60.0, Y)
    host.frame(keys=[(glfw.KEY_A, glfw.MOD_CONTROL)], text='99')
    host.frame(keys=[(glfw.KEY_ENTER, 0)])
    assert host.arguments['input_value'] == 5


def test_a_shrinking_total_pulls_the_page_in(host):
    host.arguments['input_value'] = 5
    assert host.frame(total=3) == (True, 3)
    assert host.frame(total=0) == (True, 1)
