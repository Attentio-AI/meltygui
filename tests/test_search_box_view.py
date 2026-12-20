"""`draw_search_box` (view/common/search_box_view.py): typing, Clear, a passed search, two panes.

Two boxes stacked in a 400 wide app, driven through the GL test host.
"""
import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.search_box_view import draw_search_box
from meltygui.view.common.value_view import draw_str

LEFT, TOP, GAP = 10.0, 10.0, 40.0


def app(input_value='', other='', width=400.0):
    first = draw_search_box(input_value, key='a', left=LEFT, top=TOP, width=width)
    draw_search_box(other, key='b', left=LEFT, top=TOP + GAP, width=width)
    return first


@pytest.fixture
def host():
    made = Host(app, input_value='')
    yield made
    made.close()


def rects(host, view):
    body = view.__gui_definition__[0]
    found = [host.cache.graph.rect(node) for node, record in host.cache.records.items() if record[2] is body]
    return sorted(found, key=lambda rect: rect[1])


def at(host, view, pane=0):
    """The window position of the middle of `view` in pane 0 or 1 (children are placed in their box)."""
    box = rects(host, draw_search_box)[pane]
    rect = rects(host, view)[0]
    return box[0] + rect[0] + rect[2] * 0.5, box[1] + rect[1] + rect[3] * 0.5


def test_clear_wraps_and_the_field_fills_the_rest_of_one_line(host):
    (clear, _), (field, _) = rects(host, draw_button), rects(host, draw_str)
    assert clear[1] == field[1] and clear[3] == field[3]
    assert field[0] > clear[0] + clear[2] - 1.0
    assert field[0] + field[2] == pytest.approx(400.0, abs=1.0)


def test_each_keystroke_is_returned_and_clear_wins(host):
    host.click(*at(host, draw_str))
    assert host.frame(text='t') == (True, 't')
    assert host.frame(text='i') == (True, 'ti')
    host.frame(text='d')            # typed in the frame Clear is pressed: Clear wins
    clear = at(host, draw_button)
    assert host.frame(clear, True, text='e') == (True, '')
    host.frame(clear, False)
    assert host.arguments['input_value'] == ''


def test_a_passed_search_shows_in_the_field_being_typed(host):
    host.click(*at(host, draw_str))
    host.frame(text='x')
    host.frame(input_value='saved')             # loaded from elsewhere while typing
    assert host.frame(text='!') == (True, 'saved!')


def test_escape_returns_to_the_text_typing_started_from(host):
    host.frame(input_value='tide')
    host.click(*at(host, draw_str))
    host.frame(text='s')
    assert host.frame(keys=[(glfw.KEY_ESCAPE, 0)]) == (True, 'tide')


def test_clear_on_empty_is_no_edit_and_panes_are_independent(host):
    clear = at(host, draw_button)
    host.frame(clear, True)
    assert host.result == (False, '')
    host.frame(clear, False)
    host.click(*at(host, draw_str, pane=1))
    host.frame(text='q')                         # typed in pane b: pane a's value is untouched
    assert host.result == (False, '')
