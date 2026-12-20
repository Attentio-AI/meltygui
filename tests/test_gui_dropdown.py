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


# A list taller than the window it opens in: it takes the window's room and scrolls.
TALL = tuple(f'Item {at}' for at in range(12))
MANY = {**{f'Item {at}': at for at in range(10)}, 'More': {'Huge': 90, 'Deeper': DEEP}, 'Last': 11}
SHORT = 100.0


@pytest.fixture
def short(host):
    """The host's window made SHORT high: 12 rows do not fit under the dropdown."""
    was = host.io.display_size
    host.io.display_size = (300.0, SHORT)
    host.frame()
    yield host
    host.io.display_size = was


def open_list(host, choices):
    host.frame(input_value=choices[0] if isinstance(choices, tuple) else 0, choices=choices)
    host.click(*BOX)
    host.frame()
    (found,) = lists(host)
    return found


def turn(host, node, steps):
    """Turn the wheel over the list `node` by `steps` (negative: down the list)."""
    x, y = host.cache.position(node)
    host.frame((x + 10.0, y + 5.0))
    for _ in range(abs(steps)):
        host.frame((x + 10.0, y + 5.0), wheel=-1.0 if steps < 0 else 1.0)
    host.frame((x + 10.0, y + 5.0))


def test_a_list_taller_than_its_window_scrolls_by_the_wheel_to_its_last_row(short):
    found = open_list(short, TALL)
    x, y = short.cache.position(found)
    _, _, _, tall = short.cache.graph.rect(found)
    assert y + tall <= SHORT                                # it fits the room it has
    turn(short, found, -20)
    last = (x + 10.0, y + tall - ROW * 0.5)                 # the bottom row under the pointer
    short.frame(last)
    short.click(*last)
    short.frame()
    assert short.arguments['input_value'] == 'Item 11' and lists(short) == []


def test_a_window_strip_above_the_views_leaves_the_list_less_room(short):
    """An OS window's views start below its title strip (`cache.origin`): the list fits what is left."""
    was = short.cache.origin
    short.cache.origin = (0.0, 30.0)
    try:
        short.frame(input_value=TALL[0], choices=TALL)
        short.click(BOX[0], BOX[1] + 30.0)
        short.frame()
        (found,) = lists(short)
        _, y = short.cache.position(found)
        assert y + short.cache.graph.rect(found)[3] <= SHORT - 30.0
    finally:
        short.cache.origin = was


def test_the_keyboard_keeps_the_selected_row_in_view(short):
    found = open_list(short, TALL)
    _, _, _, tall = short.cache.graph.rect(found)
    for _ in range(11):
        short.frame(keys=[(glfw.KEY_DOWN, 0)])
        state = short.cache.states[found]
        assert 0.0 <= state.index * ROW - state.scroll and (state.index + 1) * ROW - state.scroll <= tall
    assert short.cache.states[found].index == 11 and short.cache.states[found].scroll > 0.0
    short.frame(keys=[(glfw.KEY_DOWN, 0)])                  # past the end wraps to the first row
    assert short.cache.states[found].index == 0 and short.cache.states[found].scroll == 0.0


def test_a_list_opens_with_its_value_in_view(short):
    short.frame(input_value=TALL[-1], choices=TALL)
    short.click(*BOX)
    short.frame()
    (found,) = lists(short)
    state, tall = short.cache.states[found], short.cache.graph.rect(found)[3]
    assert state.index == 11 and 0.0 <= 11 * ROW - state.scroll and 12 * ROW - state.scroll <= tall

def test_a_list_that_fits_does_not_scroll(short):
    found = open_list(short, FLAT)
    turn(short, found, -5)
    assert short.cache.states[found].scroll == 0.0
    assert short.cache.graph.rect(found)[3] == len(FLAT) * ROW


def test_a_submenu_of_a_scrolled_row_opens_beside_it(short):
    found = open_list(short, MANY)
    turn(short, found, -20)
    scroll = short.cache.states[found].scroll
    assert scroll > 0.0
    x, y = short.cache.position(found)
    short.frame((x + 10.0, y + 10 * ROW - scroll + ROW * 0.5))
    short.frame()
    first, second = lists(short)
    assert short.cache.position(second)[0] == x + WIDTH
    assert abs(short.cache.position(second)[1] - (y + 10 * ROW - scroll)) < 1.0
