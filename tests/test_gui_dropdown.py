"""`draw_dropdown` (view/common/choice_view.py): a sequence of choices, a dict of {label: choice}, and a
dict in that dict as a submenu, opened beside its row by the pointer or the keyboard.

The app is one dropdown at (10, 10), 160 wide. The tests drive the real router through the GL test
host, frame by frame.
"""
import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.view.common.choice_view import GAP, draw_dropdown, entries, extent, options, shown, submenu
from meltygui import imgui
from meltygui.view.common.value_view import LEAD, PAD, draw_bool, draw_float, draw_int, draw_str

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


@pytest.mark.parametrize('view, value, extra', [
    (draw_dropdown, 'Small', {'choices': FLAT}), (draw_str, 'North', {}), (draw_bool, True, {}),
    (draw_int, 42, {}), (draw_float, 1.5, {})])
def test_a_wrapping_value_view_is_as_wide_as_its_content(view, value, extra):
    """width=None takes the content's width (not a 1 px line); fixed stays fixed, 1e8 is wider than wrapped."""
    def measure(**size):
        host = Host(lambda **a: view(value, name='v', left=LEFT, top=TOP, **a), **extra, **size)
        host.frame()
        try:
            body = view.__gui_definition__[0]
            (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
            return tuple(host.cache.graph.rect(node)[2:])
        finally:
            host.close()
    wrapped = measure(width=None, height=None)
    assert wrapped[0] >= 20.0 and wrapped[1] == pytest.approx(ROW, abs=1.0)
    assert measure(width=100.0, height=None) == (100.0, wrapped[1])
    assert measure(width=None, height=50.0) == (wrapped[0], 50.0)
    assert measure(width=1e8, height=None)[0] > wrapped[0]


def test_a_wrapping_text_of_several_lines_is_as_wide_as_its_caption():
    """The '(N lines)' after the first line is measured too: wrapping does not clip it."""
    def wide(value):
        host = Host(lambda **a: draw_str(value, name='v', left=LEFT, top=TOP, **a), width=None, height=None)
        host.frame()
        try:
            body = draw_str.__gui_definition__[0]
            (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
            return host.cache.graph.rect(node)[2]
        finally:
            host.close()
    assert wide('North\nSouth\nEast') > wide('North') + 40.0


@pytest.mark.parametrize('view, value', [(draw_int, 12), (draw_float, 0.5)])
def test_a_wrapping_number_grows_while_it_is_typed(view, value):
    """The box measures the digits being typed, by the next frame, and Escape brings its width back."""
    host = Host(lambda **a: view(value, name='v', left=LEFT, top=TOP, **a), width=None, height=None)
    try:
        body = view.__gui_definition__[0]
        wide = lambda: host.cache.graph.rect([n for n, r in host.cache.records.items() if r[2] is body][0])[2]
        host.frame()
        before = wide()
        host.click(LEFT + 5.0, TOP + 5.0)
        host.frame()
        host.frame(text='123456789')                    # the click opens the field on its way in
        host.frame(text='123456789')
        host.frame()
        assert wide() == imgui.core._box_text('123456789' * 2).x + 2.0 * PAD     # all of it, nothing typed since
        host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
        host.frame()
        assert wide() == before
    finally:
        host.close()


LONG = tuple(f'Item {at}' for at in range(80))     # 80 rows: more than the 600 high test window holds


def open_long(host):
    host.frame(input_value=None, choices=LONG)
    host.click(*BOX)
    host.frame()
    (found,) = lists(host)
    return found


def test_a_list_taller_than_the_window_scrolls_with_the_wheel_and_the_keyboard(host):
    found = open_long(host)
    y, tall = host.cache.position(found)[1], host.cache.graph.rect(found)[3]
    assert tall <= 600.0                                    # it is the window's size, not 80 rows
    last = (10.0, y + tall - ROW * 0.5)                     # the row at the bottom edge
    host.frame(last, wheel=-1000.0)                         # the wheel reaches the end
    host.click(*last)
    host.frame()
    assert host.arguments['input_value'] == 'Item 79'
    found = open_long(host)
    host.frame((10.0, y + 5.0), wheel=-3.0)                 # a few notches down: the top row moves on
    host.click(10.0, y + 5.0)
    host.frame()
    assert host.arguments['input_value'] in ('Item 3', 'Item 2', 'Item 4') and host.arguments['input_value'] != 'Item 0'
    found = open_long(host)
    host.frame(keys=[(glfw.KEY_UP, 0)] * 2)                 # up from the first row wraps to the last, in sight
    host.click(10.0, y + tall - ROW * 0.5)
    host.frame()
    assert host.arguments['input_value'] == 'Item 78'


def test_a_long_list_fits_below_the_surface_origin(host):
    """A surface whose content starts 30 px down (a toolbar above it) leaves that much less room."""
    host.cache.origin = (0.0, 30.0)
    host.frame(input_value=None, choices=LONG)
    host.click(BOX[0], BOX[1] + 30.0)                      # the pointer is in the host's space
    host.frame()
    (found,) = lists(host)
    y, tall = host.cache.position(found)[1], host.cache.graph.rect(found)[3]
    assert y >= 0.0 and y + tall <= 600.0 - 30.0


def test_a_short_list_keeps_its_natural_size(host):
    host.frame(input_value='Small', choices=FLAT)
    host.click(*BOX)
    host.frame()
    (found,) = lists(host)
    assert host.cache.graph.rect(found)[2:] == (WIDTH, 3 * ROW)
    host.frame(row(host, found, 1), wheel=-5.0)             # nothing to scroll
    host.click(*row(host, found, 1))
    host.frame()
    assert host.arguments['input_value'] == 'Medium'
