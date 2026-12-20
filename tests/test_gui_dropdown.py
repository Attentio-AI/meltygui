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


# A short window: 40 rows do not fit above or below the box, so the list scrolls.
SHORT = 200.0
LOW = 120.0
LONG = tuple(f'Item {at}' for at in range(40))


def low(input_value=None, choices=LONG):
    return draw_dropdown(input_value, name='size', choices=choices, left=LEFT, top=LOW, width=WIDTH)


@pytest.fixture
def short():
    from meltygui_imgui import get_io
    io = get_io()
    before = io.display_size
    io.display_size = (800, SHORT)
    host = Host(low, input_value='Item 0', choices=LONG)
    host.frame()
    yield host
    host.close()
    io.display_size = before


def opened(host):
    host.click(LEFT + 10.0, LOW + 5.0)
    host.frame()
    (found,) = lists(host)
    return found


def offset(host, node):
    return getattr(host.cache.states[node], 'offset', 0.0)


def middle(host, node):
    """A point inside the list `node`, whatever its offset."""
    x, y = host.cache.position(node)
    return x + 10.0, y + host.cache.graph.rect(node)[3] * 0.5


def at_row(host, node, at):
    """The surface position of row `at` of a list scrolled to its offset."""
    x, y = host.cache.position(node)
    return x + 10.0, y + at * ROW - offset(host, node) + ROW * 0.5


def test_a_long_list_stays_in_the_window(short):
    found = opened(short)
    x, y = short.cache.position(found)
    height = short.cache.graph.rect(found)[3]
    assert y >= 0.0 and y + height <= SHORT
    assert height < len(LONG) * ROW


def test_the_wheel_scrolls_to_the_last_row_and_a_press_picks_it(short):
    found = opened(short)
    for _ in range(40):
        short.frame(middle(short, found), wheel=-1.0)
    x, y = short.cache.position(found)
    height = short.cache.graph.rect(found)[3]
    assert offset(short, found) == pytest.approx(len(LONG) * ROW - height)      # not further
    last = at_row(short, found, len(LONG) - 1)
    assert y < last[1] < min(y + height, SHORT)
    short.frame(last)
    short.click(*last)
    short.frame()
    assert short.arguments['input_value'] == 'Item 39' and lists(short) == []


def test_the_wheel_does_not_go_past_the_first_row(short):
    found = opened(short)
    short.frame(middle(short, found), wheel=1.0)
    assert offset(short, found) == 0.0


def test_the_pointer_selects_the_row_under_it_after_scrolling(short):
    found = opened(short)
    short.frame(middle(short, found), wheel=-3.0)
    assert offset(short, found) > 0.0
    short.frame(at_row(short, found, 12))
    assert short.cache.states[found].index == 12
    short.frame(at_row(short, found, 12), wheel=-1.0)        # the pointer still, the rows move
    assert short.cache.states[found].index > 12


def test_the_keyboard_keeps_the_selected_row_in_view(short):
    found = opened(short)
    short.frame(keys=[(glfw.KEY_UP, 0)])                     # the first row's neighbour above: the last row
    short.frame()
    assert short.cache.states[found].index == len(LONG) - 1
    x, y = short.cache.position(found)
    height = short.cache.graph.rect(found)[3]
    assert y < at_row(short, found, len(LONG) - 1)[1] < min(y + height, SHORT)
    for _ in range(len(LONG)):
        short.frame(keys=[(glfw.KEY_DOWN, 0)])              # wraps to the first
    short.frame()
    index = short.cache.states[found].index
    assert y < at_row(short, found, index)[1] < min(y + height, SHORT)
    short.frame(keys=[(glfw.KEY_ENTER, 0)])
    short.frame()
    assert short.arguments['input_value'] == LONG[index] and lists(short) == []


def test_a_submenu_follows_its_scrolled_row(short):
    choices = {f'Item {at}': at for at in range(30)}
    choices['More'] = {'Huge': 9, 'Deeper': 10}
    host_choices = choices
    short.frame(input_value=0, choices=host_choices)
    found = opened(short)
    for _ in range(40):
        short.frame(middle(short, found), wheel=-1.0)
    assert at_row(short, found, 30)[1] < SHORT              # the row is on the window
    short.frame(at_row(short, found, 30))
    short.frame()
    first, second = lists(short)
    _, y = short.cache.position(found)
    row_top = at_row(short, found, 30)[1] - ROW * 0.5
    down = short.cache.graph.rect(second)[3]
    assert short.cache.position(second)[1] == pytest.approx(min(row_top, SHORT - down))
    short.frame(at_row(short, second, 1))
    short.click(*at_row(short, second, 1))
    short.frame()
    short.frame()
    assert short.arguments['input_value'] == 10 and lists(short) == []


def test_a_list_with_more_room_above_opens_above():
    from meltygui_imgui import get_io
    io = get_io()
    before = io.display_size
    io.display_size = (800, SHORT)
    host = Host(low, input_value='Item 0', choices=LONG[:6])
    try:
        host.frame()
        host.click(LEFT + 10.0, LOW + 5.0)
        host.frame()
        (found,) = lists(host)
        x, y = host.cache.position(found)
        assert y + host.cache.graph.rect(found)[3] <= LOW and y >= 0.0
    finally:
        host.close()
        io.display_size = before


def test_a_list_that_fits_does_not_scroll(host):
    host.click(*BOX)
    host.frame()
    (found,) = lists(host)
    host.frame(row(host, found, 0), wheel=-3.0)
    assert offset(host, found) == 0.0


def test_a_wrapping_width_is_the_longest_choice_and_its_arrow():
    from meltygui.view.common.choice_view import ARROW
    from meltygui.view.common.value_view import PAD
    import meltygui_imgui as imgui
    host = Host(lambda input_value=None, **kw: draw_dropdown(input_value, name='size', choices=FLAT, left=LEFT, top=TOP,
                                                              width=None, **kw), input_value='Small')
    try:
        host.frame()
        body = draw_dropdown.__gui_definition__[0]
        (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
        wide = host.cache.graph.rect(node)[2]
        longest = max(imgui.calc_text_size(text).x for text in FLAT)
        assert wide == pytest.approx(3. * PAD + longest + imgui.calc_text_size(ARROW).x, abs=3.)
        host.click(LEFT + 10., TOP + 8.)
        host.frame()
        assert lists(host)                               # a press on the narrow box opens the list
    finally:
        host.close()


# Type to jump: the text typed in the open list selects the next row it starts.
NAMES = ('Fire', 'Ice', 'Moss', 'Rust linear', 'Rust diverging', 'Rust cyclic', 'Tide')


class Clock:
    """The burst's clock, driven by the test; `reads` counts how often the list looked at it."""

    def __init__(self):
        self.now, self.reads = 100.0, 0

    def __call__(self):
        self.reads += 1
        return self.now


@pytest.fixture
def clock(monkeypatch):
    from meltygui.view.common import choice_view
    found = Clock()
    monkeypatch.setattr(choice_view, 'monotonic', found, raising=False)
    return found


@pytest.fixture
def names(clock):
    host = Host(app, input_value='Fire', choices=NAMES)
    host.frame()
    host.click(*BOX)
    host.frame()
    yield host
    host.close()


def selected(host):
    (found,) = lists(host)
    return host.cache.states[found].index


def test_a_letter_selects_the_next_row_it_starts_and_the_same_letter_cycles(names, clock):
    names.frame(text='r')
    assert selected(names) == 3
    names.frame(text='R')                       # the same letter again, in the burst: the next one
    assert selected(names) == 4
    names.frame(text='r')
    names.frame(text='r')
    assert selected(names) == 3                 # around to the first, from the last


def test_a_burst_extends_the_prefix_and_keeps_the_row_that_still_matches(names, clock):
    names.frame(text='rust d')
    assert selected(names) == 4
    names.frame(text='i')                       # no row starts "rust di": the selection stays
    names.frame(text='v')
    assert selected(names) == 4


def test_a_pause_starts_a_new_burst(names, clock):
    names.frame(text='r')
    clock.now += 0.1
    names.frame(text='u')
    assert selected(names) == 3                 # "ru"
    clock.now += 5.0
    names.frame(text='u')                       # "u" alone, nothing starts it
    assert selected(names) == 3
    names.frame(text='t')                       # "ut": nothing
    clock.now += 5.0
    names.frame(text='t')                       # a new "t": Tide
    assert selected(names) == 6
    names.frame(keys=[(glfw.KEY_ENTER, 0)])
    names.frame()
    assert names.arguments['input_value'] == 'Tide' and lists(names) == []


def test_nothing_reads_the_clock_while_idle(names, clock):
    for _ in range(5):
        names.frame()
    assert clock.reads == 0


def test_typing_reveals_the_row_in_a_short_window(short, clock):
    found = opened(short)
    short.frame(text='item 39')
    assert short.cache.states[found].index == 39
    x, y = short.cache.position(found)
    assert y < at_row(short, found, 39)[1] < min(y + short.cache.graph.rect(found)[3], SHORT)
