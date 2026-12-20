"""`draw_pager` (view/common/pager_view.py): step, jump by typing, and stay within 1..total."""
import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.pager_view import draw_pager
from meltygui.view.common.value_view import draw_int


def app(input_value=1, total=1):
    return draw_pager(input_value, total=total, name='pager', left=0.0, top=0.0)


@pytest.fixture
def host():
    made = Host(app, input_value=3, total=5)
    made.frame()
    yield made
    made.close()


def centres(host, view):
    body = view.__gui_definition__[0]
    rects = sorted(host.cache.graph.rect(node) for node, record in host.cache.records.items() if record[2] is body)
    return [(x + w * 0.5, y + h * 0.5) for x, y, w, h in rects]


def press(host, at):
    host.frame(at, True)
    host.frame(at, False)
    host.frame()


def test_the_buttons_step_and_stop_at_the_ends(host):
    back, forward = centres(host, draw_button)
    press(host, forward)
    assert host.arguments['input_value'] == 4
    press(host, forward)
    press(host, forward)
    assert host.arguments['input_value'] == 5
    for _ in range(6):
        press(host, back)
    assert host.arguments['input_value'] == 1


def test_typing_a_page_jumps_and_is_held_to_the_count(host):
    (field,) = centres(host, draw_int)
    for typed, page in (('4', 4), ('99', 5)):
        host.click(*field)
        host.frame(keys=[(glfw.KEY_A, glfw.MOD_CONTROL)])
        for char in typed:
            host.frame(keys=[(ord(char), 0)], text=char)
        host.frame(keys=[(glfw.KEY_ENTER, 0)])
        host.frame()
        assert host.arguments['input_value'] == page


def test_fewer_results_bring_the_page_back_and_none_shows_page_one(host):
    assert host.frame(total=2) == (True, 2)
    assert host.frame(total=0) == (True, 1)
    assert host.frame() == (False, 1)
