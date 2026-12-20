"""`draw_dropdown` (view/common/choice_view.py): a sequence of choices, a dict of {label: choice}, and a
dict in that dict as a submenu, opened beside its row by the pointer or the keyboard.

The app is one dropdown at (10, 10), 160 wide. The tests drive the real router through the GL test
host, frame by frame.
"""
import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.view.common.choice_view import GAP, draw_dropdown, entries, extent, options, shown, submenu
from meltygui.view.common.value_view import LEAD

# A value view's row at the font of the test's ImGui context (ImGui's own, 13 high): what
# value_view.row() measures there. `value_view.ROW` is the same at the UI font, 18.
ROW = 13.0 + 2.0 * LEAD

FLAT = ('Small', 'Medium', 'Large')
DEEP = {'Tiny': 0}
SIZES = {'Small': 1, 'More': {'Huge': 9, 'Deeper': DEEP}, 'Large': 3}
BOX = (20.0, 20.0)
LEFT, TOP, WIDTH = 10.0, 10.0, 160.0


def app(input_value=None, choices=SIZES):
    return draw_dropdown(input_value, name='size', choices=choices, left=LEFT, top=TOP, width=WIDTH)


@pytest.fixture
def host():
    host = Host(app, input_value=1, choices=SIZES)
    host.frame()
    yield host
    host.close()


def lists(host):
    """The open lists' nodes, outermost first."""
    body = options.__gui_definition__[0]
    found = [node for node, record in host.cache.records.items() if record[2] is body]
    return sorted(found, key=lambda node: host.cache.position(node)[0])


def row(host, node, at):
    """The surface position of row `at` of the list `node`."""
    x, y = host.cache.position(node)
    return x + 10.0, y + at * ROW + ROW * 0.5


def test_the_rows_of_a_sequence_and_of_a_dict():
    assert entries(FLAT) == [('Small', 'Small'), ('Medium', 'Medium'), ('Large', 'Large')]
    assert entries(SIZES)[0] == ('Small', 1)
    assert submenu(SIZES, SIZES['More']) and not submenu(SIZES, 1)
    assert not submenu((DEEP,), DEEP)           # a dict in a sequence is a choice
    assert not submenu({'Empty': {}}, {})       # and so is an empty one
    assert shown(SIZES, 9) == 'Huge' and shown(SIZES, 0) == 'Tiny' and shown(SIZES, 5) == '5'
    assert shown(FLAT, 'Large') == 'Large'


def test_a_sequence_picks_as_before(host):
    host.frame(input_value='Small', choices=FLAT)
    host.click(*BOX)
    host.frame()
    (found,) = lists(host)
    host.frame(row(host, found, 2))
    host.click(*row(host, found, 2))
    host.frame()
    assert host.arguments['input_value'] == 'Large' and lists(host) == []


def test_a_dict_picks_the_value_of_the_label(host):
    host.click(*BOX)
    host.frame()
    (found,) = lists(host)
    assert host.cache.position(found) == (LEFT, TOP + ROW + GAP)
    assert host.cache.states[found].index == 0              # the current choice is selected
    host.frame(row(host, found, 2))
    host.click(*row(host, found, 2))
    host.frame()
    assert host.arguments['input_value'] == 3 and lists(host) == []


def test_the_pointer_opens_a_submenu_beside_its_row_and_a_pick_there_closes_all(host):
    host.click(*BOX)
    host.frame()
    (found,) = lists(host)
    host.frame(row(host, found, 1))
    host.frame()
    first, second = lists(host)
    x, y = host.cache.position(first)
    assert host.cache.position(second) == (x + WIDTH, y + ROW)
    assert host.cache.graph.rect(second)[2:] == extent(SIZES['More'])
    host.frame(row(host, second, 0))
    host.click(*row(host, second, 0))
    host.frame()
    host.frame()
    assert host.arguments['input_value'] == 9 and lists(host) == []


def test_a_submenu_goes_when_the_selection_moves_on(host):
    host.click(*BOX)
    host.frame()
    (found,) = lists(host)
    host.frame(row(host, found, 1))
    host.frame()
    assert len(lists(host)) == 2
    host.frame(row(host, found, 2))
    host.frame()
    assert lists(host) == [found]
    host.frame(keys=[(glfw.KEY_UP, 0)])         # the list has the keyboard again
    host.frame()
    assert host.cache.states[found].index == 1


def test_submenus_nest(host):
    host.click(*BOX)
    host.frame()
    (found,) = lists(host)
    host.frame(row(host, found, 1))
    host.frame()
    second = lists(host)[1]
    host.frame(row(host, second, 1))
    host.frame()
    third = lists(host)[2]
    host.frame(row(host, third, 0))
    host.click(*row(host, third, 0))
    host.frame()
    host.frame()
    host.frame()
    assert host.arguments['input_value'] == 0 and lists(host) == []


def test_the_keyboard_opens_leaves_and_picks(host):
    host.click(*BOX)
    host.frame()
    host.frame(keys=[(glfw.KEY_DOWN, 0)])
    host.frame(keys=[(glfw.KEY_RIGHT, 0)])
    host.frame()
    assert len(lists(host)) == 2
    host.frame(keys=[(glfw.KEY_LEFT, 0)])       # back: the submenu closes, the list stays
    host.frame()
    assert len(lists(host)) == 1
    host.frame(keys=[(glfw.KEY_ENTER, 0)])      # Enter opens it too
    host.frame()
    assert len(lists(host)) == 2
    host.frame(keys=[(glfw.KEY_DOWN, 0)])
    host.frame(keys=[(glfw.KEY_ENTER, 0)])
    host.frame()
    host.frame()
    assert host.arguments['input_value'] == 9 and lists(host) == []


def test_escape_closes_the_innermost_list(host):
    host.click(*BOX)
    host.frame()
    (found,) = lists(host)
    host.frame(row(host, found, 1))
    host.frame()
    host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
    host.frame()
    assert lists(host) == [found]
    host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
    host.frame()
    assert lists(host) == [] and host.arguments['input_value'] == 1


# A long list in a short surface: the list is capped to the room and its rows scroll.
MANY = tuple(f'Item {n}' for n in range(30))
SHORT = 120.0


@pytest.fixture
def short():
    host = Host(app, input_value='Item 0', choices=MANY)
    size = host.io.display_size
    host.io.display_size = (size[0], SHORT)
    host.frame(resizing=True)
    host.frame()
    yield host
    host.io.display_size = size
    host.close()


def test_a_long_list_in_a_short_surface_is_capped_to_the_room(short):
    short.click(*BOX)
    short.frame()
    (found,) = lists(short)
    x, y = short.cache.position(found)
    high = short.cache.graph.rect(found)[3]
    assert high < len(MANY) * ROW
    assert y >= 0.0 and y + high <= SHORT


def test_the_wheel_scrolls_the_list_to_its_last_row_and_a_press_picks_it(short):
    short.click(*BOX)
    short.frame()
    (found,) = lists(short)
    x, y = short.cache.position(found)
    middle = (x + 10.0, y + 10.0)
    short.frame(middle)
    for _ in range(40):
        short.frame(middle, wheel=-1.0)
    short.frame(middle)
    high = short.cache.graph.rect(found)[3]
    last = (x + 10.0, y + high - ROW * 0.5)
    assert 0.0 <= last[1] < SHORT                # the last row is on the surface
    short.frame(last)
    short.click(*last)
    short.frame()
    assert short.arguments['input_value'] == 'Item 29' and lists(short) == []


def test_the_wheel_up_goes_back_to_the_first_row(short):
    short.click(*BOX)
    short.frame()
    (found,) = lists(short)
    x, y = short.cache.position(found)
    middle = (x + 10.0, y + 10.0)
    short.frame(middle)
    for _ in range(40):
        short.frame(middle, wheel=-1.0)
    for _ in range(40):
        short.frame(middle, wheel=1.0)
    short.frame(middle)
    short.click(x + 10.0, y + ROW * 0.5)
    short.frame()
    assert short.arguments['input_value'] == 'Item 0'


def test_the_arrows_keep_the_selected_row_in_view(short):
    short.click(*BOX)
    short.frame()
    (found,) = lists(short)
    x, y = short.cache.position(found)
    high = short.cache.graph.rect(found)[3]
    short.frame(keys=[(glfw.KEY_UP, 0)])        # from the first row, up wraps to the last
    short.frame()
    assert short.cache.states[found].index == len(MANY) - 1
    assert short.cache.states[found].shift == pytest.approx(len(MANY) * ROW - high)
    for _ in range(len(MANY) - 1):
        short.frame(keys=[(glfw.KEY_UP, 0)])
    short.frame()
    assert short.cache.states[found].index == 0 and short.cache.states[found].shift == 0.0
    short.frame(keys=[(glfw.KEY_ENTER, 0)])
    short.frame()
    assert short.arguments['input_value'] == 'Item 0'


# Type-ahead: typed characters select the first row whose label starts with them.
NUMBERS = tuple(str(n) for n in range(1, 41))


def opened(short):
    short.click(*BOX)
    short.frame()
    (found,) = lists(short)
    return found


def test_typing_selects_the_row_with_that_prefix_scrolls_it_in_view_and_enter_picks(short):
    short.frame(input_value='1', choices=NUMBERS)
    found = opened(short)
    state = short.cache.states[found]
    assert state.index == 0
    short.frame(text='4')
    short.frame()
    assert state.index == 3                                     # "4": the first row at or after the selected one
    short.frame(text='0')
    short.frame()
    assert state.index == 39 and state.shift == pytest.approx(len(NUMBERS) * ROW - short.cache.graph.rect(found)[3])
    short.frame(keys=[(glfw.KEY_ENTER, 0)])
    short.frame()
    assert short.arguments['input_value'] == '40' and lists(short) == []


def test_labels_that_share_a_start_are_found_by_what_follows_it(short):
    palettes = tuple(f'Palette {i:02}' for i in range(1, 41))
    short.frame(input_value='Palette 01', choices=palettes)
    found = opened(short)
    state = short.cache.states[found]
    short.frame(text='4')
    short.frame()
    assert state.index == 3                                     # no label starts with "4": "Palette 04" holds it
    short.frame(text='0')
    short.frame()
    assert state.index == 39
    short.frame(keys=[(glfw.KEY_ENTER, 0)])
    short.frame()
    assert short.arguments['input_value'] == 'Palette 40'


def test_a_prefix_with_no_row_restarts_from_the_new_character_and_ignores_case(short):
    short.frame(input_value='1', choices=('apple', 'Banana', 'blueberry', 'cherry'))
    found = opened(short)
    state = short.cache.states[found]
    short.frame(text='B')
    short.frame()
    assert state.index == 1                                     # case does not matter
    short.frame(text='l')
    short.frame()
    assert state.index == 2                                     # "bl"
    short.frame(text='c')                                       # "blc" matches nothing: restart with "c"
    short.frame()
    assert state.index == 3
    short.frame(text='a')                                       # "ca" matches nothing: restart with "a", from the top
    short.frame()
    assert state.index == 0


def test_the_arrows_clear_the_prefix(short):
    short.frame(input_value='1', choices=NUMBERS)
    found = opened(short)
    state = short.cache.states[found]
    short.frame(text='4')
    short.frame(keys=[(glfw.KEY_DOWN, 0)])
    short.frame()
    assert state.index == 4
    short.frame(text='0')                                       # a fresh "0" finds "10", not "40"
    short.frame()
    assert state.index == 9


def test_typing_selects_a_submenu_row_without_opening_it(host):
    host.click(*BOX)
    host.frame()
    host.frame(text='m')
    host.frame()
    assert host.cache.states[lists(host)[0]].index == 1 and len(lists(host)) == 1
