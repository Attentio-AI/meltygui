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


# --- a list taller than the room it has ---------------------------------------------------------------

LONG = tuple(f'Option {at}' for at in range(30))
SURFACE = (300.0, 150.0)                                    # a short window: the list of LONG is 30 rows high


def shorten(host):
    """Make the surface short; `host.close()` gives the shared ImGui context its size back."""
    size, close = host.io.display_size, host.close
    host.io.display_size = SURFACE

    def closing():
        host.io.display_size = size
        close()
    host.close = closing
    host.frame()
    return host


def short(choices=LONG, value='Option 0', **arguments):
    return shorten(Host(app, input_value=value, choices=choices, **arguments))


def the_list(host):
    host.click(*BOX)
    host.frame()
    (found,) = lists(host)
    return found


def bottom(host, node):
    return host.cache.position(node)[1] + host.cache.graph.rect(node)[3]


def at_end(host, node, back=0):
    """The surface position of the row `back` rows above the bottom edge of the list `node`."""
    x, y = host.cache.position(node)
    return x + 10.0, y + host.cache.graph.rect(node)[3] - (back + 0.5) * ROW


def test_a_long_list_is_limited_to_the_room_it_has():
    host = short()
    try:
        found = the_list(host)
        assert bottom(host, found) <= SURFACE[1]
        assert host.cache.graph.rect(found)[3] < len(LONG) * ROW
        assert host.cache.position(found)[1] >= 0.0
    finally:
        host.close()


def test_the_wheel_brings_the_last_row_to_the_pointer_and_a_press_picks_it():
    host = short()
    try:
        found = the_list(host)
        host.frame(row(host, found, 0))
        for _ in range(40):
            host.frame(row(host, found, 0), wheel=-1.0)
        host.frame()
        assert host.cache.states[found].scroll > 0.0
        host.frame(at_end(host, found))
        host.click(*at_end(host, found))
        host.frame()
        assert host.arguments['input_value'] == 'Option 29' and lists(host) == []
    finally:
        host.close()


def test_the_wheel_back_up_shows_the_first_row_again():
    host = short()
    try:
        found = the_list(host)
        host.frame(row(host, found, 0))
        for _ in range(40):
            host.frame(row(host, found, 0), wheel=-1.0)
        for _ in range(40):
            host.frame(row(host, found, 0), wheel=1.0)
        host.frame()
        assert host.cache.states[found].scroll == 0.0
        host.click(*row(host, found, 0))
        host.frame()
        assert host.arguments['input_value'] == 'Option 0'
    finally:
        host.close()


def test_the_pointer_selects_the_row_under_it_after_the_list_scrolled():
    host = short()
    try:
        found = the_list(host)
        host.frame(row(host, found, 0))
        host.frame(row(host, found, 0), wheel=-2.0)
        host.frame()
        scroll = host.cache.states[found].scroll
        assert scroll > 0.0
        host.frame(row(host, found, 1))
        host.frame()
        assert host.cache.states[found].index == int((scroll + ROW * 1.5) // ROW)
    finally:
        host.close()


def test_the_keyboard_keeps_the_selected_row_in_view():
    host = short()
    try:
        found = the_list(host)
        host.frame(keys=[(glfw.KEY_UP, 0)])                 # from the first row to the last
        host.frame()
        state, height = host.cache.states[found], host.cache.graph.rect(found)[3]
        assert state.index == len(LONG) - 1 and state.scroll == len(LONG) * ROW - height
        host.frame(keys=[(glfw.KEY_DOWN, 0)])               # past the last row: round to the first
        host.frame()
        assert state.index == 0 and state.scroll == 0.0
        for _ in range(int(height // ROW) + 2):
            host.frame(keys=[(glfw.KEY_DOWN, 0)])
        host.frame()
        assert state.scroll > 0.0 and state.index * ROW + ROW <= state.scroll + height
    finally:
        host.close()


def test_the_current_choice_is_in_view_when_the_list_opens():
    host = short(value='Option 29')
    try:
        found = the_list(host)
        state, height = host.cache.states[found], host.cache.graph.rect(found)[3]
        assert state.index == 29 and state.scroll == len(LONG) * ROW - height
    finally:
        host.close()


def test_a_long_submenu_is_limited_too_and_reaches_its_last_row():
    deep = {f'Deep {at}': at for at in range(30)}
    host = short(choices={'Top': 1, 'More': deep}, value=1)
    try:
        found = the_list(host)
        host.frame(row(host, found, 1))
        host.frame()
        first, second = lists(host)
        assert bottom(host, second) <= SURFACE[1]
        for _ in range(40):
            host.frame(row(host, second, 0), wheel=-1.0)
        host.frame()
        host.click(*at_end(host, second))
        host.frame()
        host.frame()
        assert host.arguments['input_value'] == 29 and lists(host) == []
    finally:
        host.close()


def test_a_short_list_does_not_scroll():
    host = short(choices=FLAT, value='Small')
    try:
        found = the_list(host)
        host.frame(row(host, found, 0), wheel=-3.0)
        host.frame()
        assert host.cache.states[found].scroll == 0.0
        assert host.cache.graph.rect(found)[3] == len(FLAT) * ROW
    finally:
        host.close()


def test_the_wheel_over_the_list_does_not_scroll_the_window_around_it():
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui

    @gui(scroll=True, width=SURFACE[0], height=SURFACE[1])
    def page(input_value, choices=LONG):
        picked, value = draw_dropdown(input_value, name='size', choices=choices, left=LEFT, top=TOP, width=WIDTH)
        imgui.dummy(10.0, 2000.0)
        return picked, value

    host = shorten(Host(page, input_value='Option 0', choices=LONG))
    try:
        host.click(*BOX)
        host.frame()
        (found,) = lists(host)
        outer = next(iter(host.cache.root_ids))
        for _ in range(10):
            host.frame(row(host, found, 0), wheel=-1.0)
        host.frame()
        assert host.cache.graph.state(outer).scroll_offset[1] == 0.0
        assert host.cache.states[found].scroll > 0.0
    finally:
        host.close()


# --- width=None wraps to the choices --------------------------------------------------------------------

def wrapped(value, choices):
    host = Host(lambda input_value, choices: draw_dropdown(input_value, name='size', choices=choices, left=LEFT, top=TOP,
                                                           width=None), input_value=value, choices=choices)
    host.frame()
    node = next(node for node, record in host.cache.records.items() if record[2] is draw_dropdown.__gui_definition__[0])
    return host, host.cache.graph.rect(node)[2]


def test_a_wrapping_dropdown_is_as_wide_as_its_longest_choice_whatever_is_picked():
    import meltygui_imgui as imgui
    choices = ('A', 'Quite a long choice', 'Mid')
    first, wide = wrapped('A', choices)
    second, other = wrapped('Quite a long choice', choices)
    try:
        longest = max(imgui.core._box_text(text).x for text in choices)
        assert wide == other and wide > longest + 20.0
    finally:
        first.close()
        second.close()


# --- idle ---------------------------------------------------------------------------------------------

CALLS = []


def counted(choice):
    CALLS.append(choice)
    return str(choice)


def test_an_open_list_and_its_box_do_not_run_while_nothing_happens():
    host = shorten(Host(lambda input_value, choices: draw_dropdown(input_value, name='size', choices=choices, label=counted,
                                                                   left=LEFT, top=TOP, width=WIDTH),
                        input_value='Option 0', choices=LONG))
    try:
        found = the_list(host)
        host.frame(row(host, found, 1))
        for _ in range(3):
            host.frame(row(host, found, 1))
        CALLS.clear()
        for _ in range(30):
            host.frame(row(host, found, 1))
        assert CALLS == []
        host.frame(row(host, found, 2))                     # the pointer moving does run it: the count counts
        assert CALLS
    finally:
        host.close()


def test_typing_in_an_open_list_selects_the_first_choice_it_starts_and_keeps_it_in_view():
    host = short(choices=LONG[:20] + ('coolwarm', 'copper', 'Cool'))
    try:
        found = the_list(host)
        state, height = host.cache.states[found], host.cache.graph.rect(found)[3]
        host.frame(text='co')                               # the first label that starts 'co', whatever the case
        host.frame()
        assert state.index == 20 and state.index * ROW + ROW <= state.scroll + height
        host.frame(text='p')                                # 'cop'
        host.frame()
        assert state.index == 21
        host.frame(text='x')                                # nothing starts 'copx' or 'x': the selection stays
        host.frame(keys=[(glfw.KEY_ENTER, 0)])
        host.frame()
        assert host.arguments['input_value'] == 'copper' and lists(host) == []
    finally:
        host.close()
