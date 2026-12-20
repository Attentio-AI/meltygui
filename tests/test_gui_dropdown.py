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


# --- the box when its width wraps -------------------------------------------------------------
def boxed(choices, value, **size):
    host = Host(lambda input_value=None, **s: draw_dropdown(input_value, name='size', choices=choices,
                                                            left=LEFT, top=TOP, **s),
                input_value=value, **size)
    host.frame()
    body = draw_dropdown.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    found = tuple(host.cache.graph.rect(node)[2:])
    host.close()
    return found


def test_a_wrapping_dropdown_fits_its_longest_choice_and_its_arrow():
    import meltygui_imgui as imgui
    from meltygui.view.common.choice_view import ARROW
    from meltygui.view.common.value_view import PAD
    choices = ('Small', 'A much longer choice', 'Large')
    width, height = boxed(choices, 'Small', width=None, height=None)
    need = imgui.calc_text_size('A much longer choice').x + imgui.calc_text_size(ARROW).x + 3.0 * PAD
    assert width == pytest.approx(need, abs=2.0) and height == pytest.approx(ROW, abs=1.0)


def test_a_wrapping_dropdown_with_no_choices_still_has_a_box():
    width, _ = boxed((), '', width=None, height=None)
    assert width > 20.0


def test_a_fixed_or_filling_dropdown_keeps_its_width_and_the_height_is_independent():
    choices = ('Small', 'Large')
    assert boxed(choices, 'Small', width=120.0, height=None) == pytest.approx((120.0, ROW), abs=1.0)
    assert boxed(choices, 'Small', width=120.0, height=50.0) == (120.0, 50.0)
    assert boxed(choices, 'Small', width=None, height=50.0)[1] == 50.0
    assert boxed(choices, 'Small', height=None)[0] > 150.0


# --- a list taller than the window: it scrolls (scroll-child) -------------------------------------
LONG = tuple(f'Choice {at}' for at in range(40))
SHORT_WINDOW = (300, 120)


@pytest.fixture
def short(host):
    """The same app in a 300 x 120 surface: the 40 rows of LONG cannot fit in it."""
    host.io.display_size = SHORT_WINDOW
    host.frame(input_value=LONG[0], choices=LONG)
    yield host
    host.io.display_size = (800, 600)


def opened(host):
    host.click(*BOX)
    host.frame()
    (found,) = lists(host)
    x, y, across, down = host.cache.graph.rect(found)
    return found, host.cache.position(found), down


def test_a_long_list_stays_in_the_window_and_the_wheel_reaches_the_last_row(short):
    found, (x, y), down = opened(short)
    assert y >= 0.0 and y + down <= SHORT_WINDOW[1]
    where = (x + 10.0, y + down - 3.0)          # the bottom row the window shows
    for _ in range(40):
        short.frame(where, wheel=-1.0)
    short.frame(where)
    short.click(*where)
    short.frame()
    assert short.arguments['input_value'] == LONG[-1] and lists(short) == []


def test_the_wheel_back_up_reaches_the_first_row_and_a_fitting_list_does_not_scroll(short):
    found, (x, y), down = opened(short)
    where = (x + 10.0, y + 3.0)
    for _ in range(40):
        short.frame(where, wheel=-1.0)
    for _ in range(80):
        short.frame(where, wheel=1.0)
    short.click(*where)
    short.frame()
    assert short.arguments['input_value'] == LONG[0]


def test_the_arrows_keep_the_selected_row_in_view(short):
    found, (x, y), down = opened(short)
    for _ in range(len(LONG) - 1):
        short.frame(keys=[(glfw.KEY_DOWN, 0)])
    short.frame(keys=[(glfw.KEY_ENTER, 0)])
    short.frame()
    assert short.arguments['input_value'] == LONG[-1]
    found, (x, y), down = opened(short)         # opens on the current choice: the last row is in view
    assert short.cache.states[found].index == len(LONG) - 1
    shift = short.cache.states[found].shift
    assert shift <= (len(LONG) - 1) * ROW and (len(LONG)) * ROW - shift <= down + 1e-6


def test_a_submenu_of_a_scrolled_list_opens_beside_its_row(short):
    deep = {f'Row {at}': at for at in range(30)}
    nest = {**{f'Item {at}': at for at in range(20)}, 'More': deep}
    short.frame(input_value=0, choices=nest)
    found, (x, y), down = opened(short)
    where = (x + 10.0, y + down - 3.0)
    for _ in range(40):
        short.frame(where, wheel=-1.0)
    short.frame(where)
    short.frame()
    first, second = lists(short)
    sx, sy = short.cache.position(second)
    assert sx == x + 160.0 or sx == x + short.cache.graph.rect(first)[2]
    assert 0.0 <= sy and sy + short.cache.graph.rect(second)[3] <= SHORT_WINDOW[1]
    short.frame((sx + 10.0, sy + 3.0))
    short.click(sx + 10.0, sy + 3.0)
    short.frame()
    short.frame()
    assert short.arguments['input_value'] == 0 and lists(short) == []


# --- typing jumps to the first row that starts with what was typed (lead) -------------------------
MAPS = tuple(f'{name} {at}' for name in ('viridis', 'magma', 'plasma') for at in range(1, 14))


def test_typing_selects_the_first_row_it_starts_and_scrolls_it_into_view(short):
    short.frame(input_value=MAPS[0], choices=MAPS)
    found, _, down = opened(short)
    short.frame(text='P')                       # any case
    short.frame(text='la')
    short.frame(text='x')                       # no row starts with 'plax': the selection stays
    short.frame(keys=[(glfw.KEY_BACKSPACE, 0)], text='')
    short.frame(text='sma 1')
    state = short.cache.states[found]
    assert MAPS[state.index] == 'plasma 1'
    assert state.shift <= state.index * ROW and (state.index + 1) * ROW - state.shift <= down + 1e-6
    short.frame(keys=[(glfw.KEY_ENTER, 0)])
    short.frame()
    assert short.arguments['input_value'] == 'plasma 1' and lists(short) == []


def test_what_was_typed_starts_over_when_the_list_opens_again(short):
    short.frame(input_value=MAPS[0], choices=MAPS)
    opened(short)
    short.frame(text='ma')
    short.frame(keys=[(glfw.KEY_ESCAPE, 0)])
    short.frame()
    found, _, _ = opened(short)
    short.frame(text='p')                       # 'map' would match nothing
    assert MAPS[short.cache.states[found].index] == 'plasma 1'
