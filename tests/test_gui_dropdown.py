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


LONG = tuple(f'Row {at}' for at in range(12))
SHORT = 100.0                                   # a window with room for about four of the twelve rows


@pytest.fixture
def cramped():
    host = Host(app, input_value='Row 0', choices=LONG)
    host.io.display_size = (800, SHORT)
    host.frame()
    host.click(*BOX)
    host.frame()
    yield host
    host.io.display_size = (800, 600)
    host.close()


def seen(host, node, at):
    """The surface position of row `at` of the list `node` as it is scrolled, and whether it is in the window."""
    x, y = host.cache.position(node)
    y += at * ROW + ROW * 0.5 - host.cache.states[node].scroll_offset[1]
    return (x + 10.0, y), y < SHORT


def test_a_list_taller_than_its_window_scrolls_with_the_wheel_and_picks_the_scrolled_row(cramped):
    host = cramped
    (found,) = lists(host)
    assert not seen(host, found, 11)[1]         # the last row is out of the window
    x, y = host.cache.position(found)
    for _ in range(20):
        host.frame((x + 10.0, y + 10.0), wheel=-1.0)
    where, inside = seen(host, found, 11)
    assert inside                               # the wheel brought it in
    host.frame(where)                           # hover selects the scrolled row
    assert host.cache.states[found].index == 11
    host.click(*where)
    host.frame()
    assert host.arguments['input_value'] == 'Row 11' and lists(host) == []


def test_down_past_the_bottom_scrolls_the_selected_row_into_view(cramped):
    host = cramped
    (found,) = lists(host)
    for _ in range(11):
        host.frame(keys=[(glfw.KEY_DOWN, 0)])
    host.frame()
    assert host.cache.states[found].index == 11
    assert seen(host, found, 11)[1]


TITLE = 30.0


def low(box, tall):
    """A dropdown at (10, box) in a window `tall` high, open over the twelve rows."""
    host = Host(lambda **kw: draw_dropdown(kw['input_value'], name='size', choices=LONG, left=LEFT, top=box, width=WIDTH),
                input_value='Row 0')
    host.io.display_size = (800, tall + TITLE)        # as in an os_window: the content starts under a title bar
    host.cache.origin = (0, TITLE)
    host.frame()
    host.click(LEFT + 10.0, box + 5.0 + TITLE)
    host.frame()
    return host


@pytest.mark.parametrize('box', (28.0, 70.0, 120.0))
def test_the_list_fits_the_window_it_gets_and_the_wheel_reaches_its_last_row(box):
    tall = 150.0                                        # twelve rows are 204 high: it has to scroll
    host = low(box, tall)
    box_bottom = box + ROW
    try:
        (found,) = lists(host)
        x, y = host.cache.position(found)
        height = host.cache.graph.rect(found)[3]
        assert 0.0 <= y and y + height <= tall          # the window it gets is inside the surface
        assert y >= box_bottom or y + height <= box     # and does not cover the box
        for _ in range(40):
            host.frame((x + 10.0, y + 5.0 + TITLE), wheel=-1.0)
        last = y + 12 * ROW - host.cache.states[found].scroll_offset[1]
        assert last <= tall                             # the last row is whole and inside the surface
    finally:
        host.io.display_size = (800, 600)
        host.close()
