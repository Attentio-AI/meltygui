"""`draw_list` (view/common/list_view.py): rows keyed by their option, a custom row that reports a press
and holds a button of its own, search, keys, and only the rows in sight declared."""
import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.core.rendering.gui_prototype import gui
from meltygui.rust import draw_button
from meltygui.view.common.list_view import draw_list
from meltygui.view.common.value_view import box_row

PEOPLE = (('Designer', 'A'), ('Engineer', 'B'), ('Designer', 'C'), ('Writer', 'D'))
MANY = tuple((f'Job {n % 50}', n) for n in range(10_000))
HEIGHT = 200.0
starred = set()
ran = []


def title(option):
    return option[0]


@gui(height=None)
def person(input_value: tuple, selected=False, width=0.0, height=0.0, canvas=None, event=None):
    ran.append(input_value)
    pressed = event.left_mouse_down()
    if canvas.height is None:
        height = min(height, 30.0)
    from meltygui import imgui
    imgui.dummy(width, height)
    if draw_button('*', name='star', left=width - 40.0, top=5.0, width=30.0, height=20.0)[0]:
        starred.symmetric_difference_update({input_value})
    return pressed, input_value


def app(input_value=None, options=PEOPLE, search_text='', item=person):
    return draw_list(input_value, name='list', options=options, label=title, search_text=search_text, item=item,
                     left=0.0, top=0.0, width=300.0, height=HEIGHT, return_extras=True)


@pytest.fixture
def host():
    starred.clear()
    ran.clear()
    hosts = []

    def make(**arguments):
        hosts.append(Host(app, **arguments))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for made in hosts:
        made.close()


def test_a_press_selects_that_option_when_titles_repeat(host):
    shown = host(input_value=None)
    shown.click(20.0, 2 * 30.0 + 15.0)
    assert shown.arguments['input_value'] is PEOPLE[2]          # the second Designer, not the first
    shown.click(20.0, 2 * 30.0 + 15.0)
    assert shown.result[0] is False                              # pressing the selection again changes nothing


def test_the_star_in_a_row_takes_its_own_press(host):
    shown = host(input_value=PEOPLE[0])
    shown.click(300.0 - 25.0, 30.0 + 15.0)
    assert starred == {PEOPLE[1]}
    assert shown.arguments['input_value'] is PEOPLE[0]


def test_search_filters_and_keeps_a_hidden_selection(host):
    shown = host(input_value=PEOPLE[3], search_text='design')
    assert {option for option in ran} == {PEOPLE[0], PEOPLE[2]}
    shown.click(20.0, 30.0 + 15.0)
    assert shown.arguments['input_value'] is PEOPLE[2]
    shown.frame(search_text='nothing matches')
    assert shown.arguments['input_value'] is PEOPLE[2]


def test_keys_move_the_selection_and_scroll_it_into_sight(host):
    shown = host(input_value=MANY[0], options=MANY)
    shown.click(20.0, 15.0)
    shown.frame(keys=[(glfw.KEY_DOWN, 0), (glfw.KEY_DOWN, 0)])
    assert shown.arguments['input_value'] is MANY[2]
    shown.frame(keys=[(glfw.KEY_END, 0)])
    shown.frame()
    assert shown.arguments['input_value'] is MANY[-1]
    assert shown.result[2].scroll_offset[1] == pytest.approx(10_000 * 30.0 - HEIGHT)
    ran.clear()
    shown.click(20.0, HEIGHT - 15.0)
    assert shown.arguments['input_value'] is MANY[-1]


def test_ten_thousand_options_run_only_the_rows_in_sight(host):
    shown = host(input_value=None, options=MANY)
    for _ in range(4):
        ran.clear()
        shown.frame((20.0, 20.0), wheel=-5.0)
        assert shown.result[2].scroll_offset[1] > 0.0
        assert len(set(ran)) <= HEIGHT // 30.0 + 2               # only the rows that came into sight


def test_the_default_row_measures_its_own_pitch(host):
    from meltygui.view.common.list_view import draw_list_item
    shown = host(input_value=None, item=draw_list_item)
    shown.click(20.0, box_row() * 1.5)
    assert shown.arguments['input_value'] is PEOPLE[1]


def test_empty_and_missing_values(host):
    assert host(input_value=None, options=()).result[:2] == (False, None)
    shown = host(input_value=None, options=PEOPLE)
    shown.frame(keys=[(glfw.KEY_DOWN, 0)])                        # no keyboard yet: nothing moves
    assert shown.result[:2] == (False, None)


def test_a_list_selects_several_and_shift_toggles(host):
    from meltygui.view.common.list_view import draw_list_item
    chosen = []
    shown = host(input_value=chosen, item=draw_list_item)
    line = box_row()
    shown.click(20.0, line * 0.5)
    assert chosen == [PEOPLE[0]] and shown.arguments['input_value'] is chosen
    shown.io.key_shift = True
    shown.click(20.0, line * 2.5)
    shown.click(20.0, line * 0.5)
    shown.io.key_shift = False
    assert chosen == [PEOPLE[2]] and shown.arguments['input_value'] is chosen
