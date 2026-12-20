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


# --- a list taller than the window ---------------------------------------------------------------
LONG = tuple(f'Item {at}' for at in range(12))
SHORT = 100.0                                   # the window's height, with BAR of it taken by a toolbar
BAR = 30.0                                      # (the cache's origin): the list has 70, 4 of LONG's 12 rows


@pytest.fixture
def squeezed():
    """The dropdown in a window that is shorter than its list, opened."""
    import meltygui_imgui as imgui
    from conftest import _ensure_gl_context
    _ensure_gl_context()                # it sets the display size: do that first
    io = imgui.get_io()
    before = tuple(io.display_size)
    io.display_size = (before[0], SHORT)
    host = Host(app, input_value='Item 0', choices=LONG)
    host.cache.origin = (0.0, BAR)
    host.frame()
    host.click(BOX[0], BOX[1] + BAR)
    host.frame()
    yield host
    host.close()
    io.display_size = before


def test_a_list_taller_than_the_window_scrolls_to_its_last_row(squeezed):
    host = squeezed
    (found,) = lists(host)
    x, y = host.cache.position(found)
    y += BAR                                                            # on the surface
    assert y >= BAR and y + host.cache.graph.rect(found)[3] <= SHORT    # the list fits under the bar
    for _ in range(20):
        host.frame((x + 10.0, y + 10.0), wheel=-1.0)
    host.frame()
    first = host.cache.states[found].first
    shown = int(host.cache.graph.rect(found)[3] // ROW)
    assert first == len(LONG) - shown                                   # the end of the list is reached
    last = (x + 10.0, y + (shown - 0.5) * ROW)                          # the bottom row in view
    host.frame(last)
    host.click(*last)
    host.frame()
    assert host.arguments['input_value'] == 'Item 11' and lists(host) == []


def test_the_row_under_the_pointer_is_selected_after_scrolling(squeezed):
    host = squeezed
    (found,) = lists(host)
    x, y = host.cache.position(found)
    y += BAR
    at = (x + 10.0, y + 2.5 * ROW)
    host.frame(at)
    assert host.cache.states[found].index == 2
    host.frame(at, wheel=-2.0)
    host.frame(at)
    assert host.cache.states[found].first == 2 and host.cache.states[found].index == 4
    host.frame(at, wheel=1.0)                                           # and back up
    host.frame(at)
    assert host.cache.states[found].first == 1 and host.cache.states[found].index == 3


def test_the_keyboard_selection_stays_in_view_in_a_short_window(squeezed):
    host = squeezed
    (found,) = lists(host)
    shown = int(host.cache.graph.rect(found)[3] // ROW)
    for _ in range(len(LONG) - 1):
        host.frame(keys=[(glfw.KEY_DOWN, 0)])
        state = host.cache.states[found]
        assert state.first <= state.index < state.first + shown
    host.frame(keys=[(glfw.KEY_DOWN, 0)])                               # wraps to the first row
    assert host.cache.states[found].index == 0 and host.cache.states[found].first == 0
    host.frame(keys=[(glfw.KEY_UP, 0)])                                 # and back to the last
    state = host.cache.states[found]
    assert state.index == len(LONG) - 1 and state.first == len(LONG) - shown
