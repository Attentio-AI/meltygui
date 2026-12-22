"""Which places `gui_links.ends` joins, against rectangles computed here from the layout and the text
(hidden window). An xfail is an answer that is wrong today: its reason says which."""
import enum
import random
import re
from dataclasses import dataclass, field

import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.core.rendering import gui_any, gui_links
from meltygui.core.rendering.gui_any import draw_any, is_default_for
from meltygui.core.rendering.gui_prototype import gui
from meltygui.editor import syntax
from meltygui.model import tree_model  # noqa: F401  (`gui_links.place` reads code only once this is imported)
from meltygui.model.editor_model import Analysis
from meltygui.model.source_model import Source
from meltygui.state.editor_state import EditorState
from meltygui.view.common import dict_view
from meltygui.view.common.dict_view import GAP
from meltygui.view.common.editor_view import BAR, FOLD, draw_editor
from meltygui.view.common.value_view import LEAD, PAD, draw_float

ROW = 13.0 + 2.0 * LEAD + 2.0 * GAP       # a collection's row at the font of the test's context
WIDE, TALL = 400., 200.                   # one collection
SPLIT = WIDE * dict_view.SPLIT            # where its values start
KNOB = 0., 400., 100., 420.               # where `aside` puts its view


def cell(row, left=0., top=0., tall=TALL):
    """The rectangle of the value in row `row` of a collection at `left`, `top`."""
    y = top + row * ROW + GAP
    return left + SPLIT, y, left + SPLIT + WIDE - SPLIT - dict_view.BAR - PAD, min(y + ROW - 2. * GAP, top + tall)


def near(rects):
    return sorted(tuple(round(side, 2) for side in rect) for rect in rects)


def links(host):
    """identity -> its rectangles, for every place shown more than once."""
    return {at: near(rects) for at, rects in gui_links.ends(host.cache).items() if len(rects) > 1}


def wake(host):
    """Have the root's body run in the next frame."""
    host.cache.invalidate_id(next(iter(host.cache.root_ids)))


class Curves:
    """A draw list that keeps the ribbons' alpha and the washed lines."""
    def __init__(self):
        self.ribbons, self.washed = [], []

    def add_bezier_cubic(self, *bezier):
        self.ribbons.append(bezier[8][3])

    def add_rect_filled(self, left, top, right, bottom, _):
        self.washed.append((left, top, right, bottom))

    add_quad_filled = add_rect = lambda self, *_: None


def painted(host):
    drawn = Curves()
    gui_links.paint(host.cache, drawn, (0., 0.))
    return drawn


def pairs(*cells):
    """The rectangles of the rows (left row, right row) of two collections side by side."""
    return [near([cell(a), cell(b, WIDE)]) for a, b in cells]


@gui(listen=())
def knob(input_value: object, width=0., height=0.):
    """A view that knows nothing of where its value came from."""


def aside(view, value, **more):
    left, top, right, bottom = KNOB
    return view(value, left=left, top=top, width=right - left, height=bottom - top, **more)


@pytest.fixture
def show():
    hosts = []

    def make(body, **arguments):
        view = gui(body)
        made = Host(view, name='host', left=0., top=0., width=800., height=600., **arguments)
        hosts.append(made)
        return made
    yield make
    for made in hosts:
        made.close()


@pytest.fixture
def two(show):
    """Two collections side by side, of one value or of two."""
    def make(first, second=None, expand=3):
        second = first if second is None else second

        def body():
            draw_any(first, name='first', expand=expand, left=0., top=0., width=WIDE, height=TALL)
            draw_any(second, name='second', expand=expand, left=WIDE, top=0., width=WIDE, height=TALL)
        return show(body)
    return make


def drag(host, x, y, by=8.):
    for moved, down in ((0., True), (by / 2., True), (by, True), (by, False)):
        host.frame((x + moved, y), down)


# 1. Two views of an ordinary dictionary

def test_each_field_of_one_dict_has_an_end_in_each_view(two):
    data = {'gain': .5, 'on': True, 'name': 'melty', 'count': 3}
    host = two(data)
    assert links(host) == {(id(data), (key,)): pairs((at, at))[0] for at, key in enumerate(data)}
    assert painted(host).ribbons == [gui_links.FAINT] * 4


def test_the_ends_stand_after_an_edit(two):
    data = {'gain': .5, 'count': 3}
    host = two(data)
    drag(host, 300., ROW * .5)
    assert data['gain'] != .5
    assert links(host) == {(id(data), (key,)): pairs((at, at))[0] for at, key in enumerate(data)}


def test_the_ends_stand_after_an_edit_in_a_tuple(two):
    data = {'gain': .5, 'margin': (1, 2)}
    host = two(data)                             # rows: gain, margin, 0, 1
    drag(host, 300., ROW * 2.5)
    assert data['margin'] == (3, 2)
    assert links(host) == dict(zip([(id(data), ('gain',)), (id(data), ('margin', 0)), (id(data), ('margin', 1))], pairs((0, 0), (2, 2), (3, 3))))


# 2. Identical values

@pytest.mark.parametrize('data', [{'a': .5, 'b': .5, 'c': .5}, {'a': 7, 'b': 7}, {'a': 'same', 'b': 'same'}, {'a': None, 'b': None}],
                         ids=['float', 'int', 'str', 'None'])
def test_identical_values_link_by_field(two, data):
    host = two(data)
    assert links(host) == {(id(data), (key,)): pairs((at, at))[0] for at, key in enumerate(data)}


# 3. Nested values

def branch_and_direct(two, inner, count):
    host = two({'inner': inner}, inner)
    assert sorted(links(host).values()) == sorted(pairs(*((at + 1, at) for at in range(count))))


@dataclass
class Look:
    gain: float = .5
    count: int = 3


@pytest.mark.parametrize('inner', [{'x': .1, 'y': 2}, [.1, .2, .1], Look(), {1: 'int', '1': 'str', (0, 1): 'tuple', 1.5: 'float'}],
                         ids=['dict', 'list', 'dataclass', 'keys'])
def test_a_branch_links_to_the_same_value_drawn_directly(two, inner):
    branch_and_direct(two, inner, len(vars(inner)) if isinstance(inner, Look) else len(inner))


def test_a_nested_value_drawn_twice_links_per_field(two):
    data = {'deep': {'deeper': {'x': 1}}, 'list': [1, 1]}
    host = two(data)                             # rows: deep, deeper, x, list, 0, 1
    assert links(host) == {(id(data['deep']['deeper']), ('x',)): pairs((2, 2))[0],
                           (id(data['list']), (0,)): pairs((4, 4))[0], (id(data['list']), (1,)): pairs((5, 5))[0]}


def test_a_tuple_s_items_are_places_of_what_holds_it(two):
    inner = (10, 20)
    data = {'inner': inner}
    assert links(two(data)) == dict(zip([(id(data), ('inner', 0)), (id(data), ('inner', 1))], pairs((1, 1), (2, 2))))
    assert links(two(data, inner)) == {}         # drawn alone it is written by its caller


@pytest.mark.xfail(strict=True, reason='a tuple drawn by itself is its own anchor: two equal constants are one object')
def test_two_equal_tuples_drawn_directly_are_two_places(two):
    first, second = (10, 20), (10, 20)
    assert first is second
    assert links(two(first, second)) == {}


def test_a_tuple_under_two_keys_is_two_places(show):
    data = {'margin': (1, 2), 'inset': (1, 2)}
    assert data['margin'] is data['inset']       # one constant of this function's code
    host = show(lambda: draw_any(data, expand=2, left=0., top=0., width=WIDE, height=TALL) and None)
    found = links(host)
    drag(host, 300., ROW * 1.5)
    assert data['margin'] != (1, 2) and data['inset'] == (1, 2)      # an edit is written under one key
    assert found == {}


class Column:
    """An item made when it is asked for, as a data frame's columns are; an edit writes through it."""
    __slots__ = 'held', *(f'more_{at}' for at in range(40))      # (a size nothing else takes: a dead one's id is the next one's)

    def __init__(self, held):
        self.held = held

    def keys(self):
        return list(self.held)

    def __len__(self):
        return len(self.held)

    def __getitem__(self, key):
        return self.held[key]

    def __setitem__(self, key, value):
        self.held[key] = value


class Frame(Column):
    __slots__ = ()

    def __getitem__(self, key):
        return Column(self.held[key])


def test_items_made_when_asked_for_are_places_of_their_own(two):
    data = Frame({'left': {'x': 1}, 'right': {'x': 2}})
    host = two(data, expand=2)                   # rows: left, x, right, x
    assert links(host) == dict(zip([(id(data), ('left', 'x')), (id(data), ('right', 'x'))], pairs((1, 1), (3, 3))))


def test_data_that_became_another_kind_after_it_was_drawn(show):
    data = {'n': {'x': {'y': 1}}}

    def body():
        draw_any(data, expand=4, left=0., top=0., width=WIDE, height=TALL)
        data['n'] = [1, 2]
    assert links(show(body)) == {}


def test_a_value_with_a_tree_property_of_its_own(two):
    @dataclass
    class Plant:
        height: float = .5

        @property
        def tree(self):
            raise RuntimeError('not grown')
    plant = Plant()
    host = two(plant)
    assert links(host) == {(id(plant), ('height',)): pairs((0, 0))[0]}


# 4. Equal values that are two objects

def test_equal_dicts_do_not_link(two):
    assert links(two({'a': .5, 'n': {'b': 1}}, {'a': .5, 'n': {'b': 1}})) == {}


# 5. A view of its own that is passed a value

def beside(show, data, read, view=knob, tall=TALL, **more):
    def body():
        draw_any(data, name='first', left=0., top=0., width=WIDE, height=tall)
        aside(view, read(), **more)
    return show(body)


def through(data, key):
    return data[key]


class Thing:
    """An object with nothing to say of itself."""


@pytest.fixture
def views():
    """The views a test registers are gone after it."""
    tables = gui_any.NAMES, gui_any.SHAPES, gui_any.TYPES
    kept = [dict(table) for table in tables]
    yield
    for table, was in zip(tables, kept):
        table.clear()
        table.update(was)
    gui_any.ROUTES.clear()


@pytest.mark.parametrize('value', [.25, 7, 'text', True, (1, 2)], ids=['float', 'int', 'str', 'bool', 'tuple'])
def test_a_view_passed_a_value_by_a_helper_is_no_end_before_an_edit(show, value):
    data = {'other': 1.75, 'gain': value}
    host = beside(show, data, lambda: through(data, 'gain'))
    assert links(host) == {} and related(host) == []


def test_a_view_passed_a_value_is_related_by_an_edit(show):
    data = {'other': 1.75, 'gain': .25}
    host = beside(show, data, lambda: through(data, 'gain'))
    drag(host, 300., ROW * 1.5)
    assert data['gain'] != .25
    assert links(host) == {} and related(host) == [near([cell(1), KNOB])]


def test_a_view_passed_a_tuple_is_related_by_an_edit_of_its_item(show):
    data = {'margin': (1, 2)}

    def body():
        draw_any(data, expand=2, left=0., top=0., width=WIDE, height=TALL)
        aside(knob, data['margin'])
    host = show(body)
    drag(host, 300., ROW * 2.5)                  # rows: margin, 0, 1
    assert data['margin'][0] == 1 != data['margin'][1] != 2
    assert related(host) == [near([cell(2), KNOB])]


def test_a_constant_equal_to_a_field_is_not_the_field(show):
    def body():
        draw_any(data, left=0., top=0., width=WIDE, height=TALL)
        aside(knob, .5)
    data = {'gain': next(value for value in body.__code__.co_consts if value == .5)}
    assert links(show(body)) == {}


def test_a_view_passed_an_object_is_an_end_at_once(show):
    data = {'other': 1.75, 'look': Thing()}
    host = beside(show, data, lambda: through(data, 'look'))
    assert links(host) == {(id(data), ('look',)): near([cell(1), KNOB])}


def test_a_view_given_the_object_in_a_keyword_is_an_end(show):
    @gui(listen=())
    def plot(input_value: object, look=None, width=0., height=0.):
        """Reads `look` beside its value."""
    data = {'look': Thing()}
    assert links(beside(show, data, lambda: 3.5, plot, look=data['look'])) == {(id(data), ('look',)): near([cell(0), KNOB])}


def test_a_view_passed_a_list_with_a_view_of_its_own_is_an_end(show, views):
    @is_default_for('curve')
    @gui(listen=())
    def curve(input_value: list, width=0., height=0.):
        """A list is a branch of rows unless its name or type has a view: then it is one row."""
    data = {'curve': [1, 2]}
    assert links(beside(show, data, lambda: data['curve'])) == {(id(data), ('curve',)): near([cell(0), KNOB])}


@pytest.mark.parametrize('tall', [TALL, ROW * 1.5], ids=['both in view', 'one out of view'])
def test_an_object_under_two_keys_is_no_end(show, tall):
    look = Thing()
    data = {'a': look, 'pad': 1, 'more': 2, 'last': 3, 'b': look}
    host = beside(show, data, lambda: data['b'], tall=tall)
    assert (('b',) in host.cache.places.values()) is (tall == TALL)
    assert links(host) == {}


@pytest.mark.parametrize('more', [0, 1], ids=['SCAN', 'above SCAN'])
def test_the_largest_container_looked_through(show, more):
    look = Thing()
    data = {'look': look, **{at: at for at in range(gui_links.SCAN - 1 + more)}}
    host = beside(show, data, lambda: look)
    assert links(host) == ({} if more else {(id(data), ('look',)): near([cell(0), KNOB])})


@pytest.mark.parametrize('tall', [TALL, pytest.param(ROW * 1.5, marks=pytest.mark.xfail(
    strict=True, reason='a second holder is looked for in the first one\'s container only: out of view it is missed'))],
    ids=['both in view', 'one out of view'])
def test_an_object_in_two_containers_is_no_end(show, tall):
    look = Thing()
    data = {'a': {'look': look}, 'b': {'look': look}}      # rows: a, look, b, look

    def body():
        draw_any(data, expand=2, left=0., top=0., width=WIDE, height=tall)
        aside(knob, data['b']['look'])
    assert links(show(body)) == {}


class Mode(enum.Enum):
    FAST = 1


@pytest.mark.xfail(strict=True, reason='an enum member, a class and a complex constant are shared by Python too, and are not in VALUES')
@pytest.mark.parametrize('value', [Mode.FAST, Thing, 1j], ids=['enum', 'class', 'complex'])
def test_an_object_everyone_shares_is_not_the_field(show, value):
    assert links(beside(show, {'mode': value}, lambda: value)) == {}


@pytest.mark.xfail(strict=True, reason='a view inside the row takes the same object: the row links to its own inside')
def test_a_row_does_not_link_to_the_views_inside_it(show, views):
    @is_default_for(Thing)
    @gui(listen=())
    def card(input_value: object, width=0., height=0.):
        knob(input_value, left=2., top=2., width=20., height=8.)
    data = {'look': Thing()}
    assert links(show(lambda: draw_any(data, left=0., top=0., width=WIDE, height=TALL) and None)) == {}


def test_a_dataclass_with_a_field_that_is_not_set(show):
    @dataclass
    class Model:
        weights: object
        cache: object = field(init=False)
    model = Model(Thing())
    assert links(beside(show, model, lambda: model.weights)) == {(id(model), ('weights',)): near([cell(0), KNOB])}


@pytest.mark.xfail(strict=True, reason="a branch's row has no place")
def test_a_view_passed_a_branch_is_an_end(show):
    data = {'inner': {'x': .1}}
    assert (id(data), ('inner',)) in links(beside(show, data, lambda: data['inner']))


# 5b. A value that is spelled where the view is called: `read` looks at the call's own code

def slot(at):
    """Where to put the view `at` of a row of them."""
    return dict(name=f'slot {at}', left=100. * at, top=400., width=90., height=20.)


def slotted(at):
    return 100. * at, 400., 100. * at + 90., 420.


def test_a_view_is_an_end_of_what_its_call_spells(show):
    data, look = {'a': .25, 'b': .5}, Look()

    def body():
        draw_any(data, left=0., top=0., width=WIDE, height=TALL)
        draw_any(look, left=WIDE, top=0., width=WIDE, height=TALL)
        knob(data['a'], **slot(0))
        kept = data['b']
        knob(kept, **slot(1))
        knob(data['a'] + data['b'], **slot(2))
        knob(look.gain, **slot(3))
        knob(3.5, **slot(4))
    host = show(body)
    found = {(id(data), ('a',)): near([cell(0), slotted(0), slotted(2)]),
             (id(data), ('b',)): near([cell(1), slotted(1), slotted(2)]),
             (id(look), ('gain',)): near([cell(0, WIDE), slotted(3)])}
    assert links(host) == found
    drag(host, 300., ROW * .5)
    assert data['a'] != .25 and links(host) == found and related(host) == []


@pytest.mark.xfail(strict=True, reason='the last assignment above the call is taken, whether it ran or not')
def test_an_assignment_that_did_not_run_is_not_the_value(show):
    data = {'use': False, 'a': .25, 'b': .5}

    def body():
        draw_any(data, left=0., top=0., width=WIDE, height=TALL)
        x = data['a']
        if data['use']:
            x = data['b']
        knob(x, **slot(0))
    assert links(show(body)) == {(id(data), ('a',)): near([cell(1), slotted(0)])}


@pytest.mark.xfail(strict=True, reason='a loop and `_, x = view(..)` name a value too: an older `x = ..` is taken')
def test_a_name_given_again_is_not_its_older_value(show):
    data = {'a': .25}

    def body():
        draw_any(data, left=0., top=0., width=WIDE, height=TALL)
        x = data['a']
        _, x = draw_float(3.5, **slot(0))
        knob(x, **slot(1))
        for x in (4.5,):
            knob(x, **slot(2))
    assert links(show(body)) == {}


@pytest.mark.xfail(strict=True, reason='an object that is spelled is joined twice, by `alone` and by `reads`')
def test_a_spelled_object_is_one_end(show):
    data = {'look': Thing()}

    def body():
        draw_any(data, left=0., top=0., width=WIDE, height=TALL)
        knob(data['look'], **slot(0))
    assert links(show(body)) == {(id(data), ('look',)): near([cell(0), slotted(0)])}


@pytest.mark.xfail(strict=True, reason='a place spelled twice in one call is an end twice')
def test_a_place_spelled_twice_is_one_end(show):
    data = {'a': .25}

    def body():
        draw_any(data, left=0., top=0., width=WIDE, height=TALL)
        knob(data['a'] * data['a'], **slot(0))
    assert links(show(body)) == {(id(data), ('a',)): near([cell(0), slotted(0)])}


@pytest.mark.parametrize('copied', [lambda first: {'gain': float('.25')}, pytest.param(dict, marks=pytest.mark.xfail(
    strict=True, reason='a call with the very same float is not read again: it stays on the container before'))],
    ids=['an equal value', 'the same object'])
def test_another_container_is_picked(show, copied):
    first = {'gain': .25}
    second, picked = copied(first), [first]

    def body():
        draw_any(first, name='first', left=0., top=0., width=WIDE, height=TALL)
        draw_any(second, name='second', left=WIDE, top=0., width=WIDE, height=TALL)
        chosen = picked[0]
        knob(chosen['gain'], **slot(0))
    host = show(body)
    assert links(host) == {(id(first), ('gain',)): near([cell(0), slotted(0)])}
    picked[0] = second
    wake(host)
    host.frame()
    assert links(host) == {(id(second), ('gain',)): near([cell(0, WIDE), slotted(0)])}


@pytest.mark.xfail(strict=True, reason='`place` reads the property at every presented frame, twice')
def test_paint_runs_no_property_of_the_app(show):
    asked = []

    @dataclass
    class Model:
        gain: float = .5

        @property
        def report(self):
            asked.append(1)
            return {'total': 1.}
    model = Model()
    host = show(lambda: knob(model.report['total'], **slot(0)) and None)
    asked.clear()
    painted(host)
    assert asked == []


@pytest.mark.xfail(strict=True, reason='`linecache` still has the text before the save: the call is read as it was')
def test_code_that_was_saved_again(show, tmp_path):
    path, data = tmp_path / 'app.py', {'a': .25, 'b': .5}
    text = "def body():\n    knob(data['a'], **slot(0))\n"

    def saved(text):
        path.write_text(text)
        exec(compile(text, str(path), 'exec'), space := {'knob': knob, 'data': data, 'slot': slot, '__name__': 'app'})
        return space['body']
    app = [saved(text)]

    def body():
        draw_any(data, left=0., top=0., width=WIDE, height=TALL)
        app[0]()
    host = show(body)
    assert links(host) == {(id(data), ('a',)): near([cell(0), slotted(0)])}
    app[0] = saved(text.replace("'a'", "'b'"))
    wake(host)
    host.frame()
    assert links(host) == {(id(data), ('b',)): near([cell(1), slotted(0)])}


# 6. Computed values

def names(host, nodes):
    cache = host.cache
    return {cache.places.get(node) or cache.records[node][2].__name__ for node in nodes if node in cache.records}


def summed(show, *others):
    """`data` beside a view of a + b. `tick`, another one every frame, runs the body."""
    data = {'a': .25, 'b': .5}

    def body(input_value=None, tick=0):
        draw_any(data, left=0., top=0., width=WIDE, height=TALL)
        aside(draw_float, data['a'] + data['b'], name='sum')
        for other in others:
            other(tick)
    host = show(body)
    host.data = data
    return host


def related(host):
    """The rectangles of each observed link."""
    owners = {}
    found = gui_links.ends(host.cache, owners=owners)
    gui_links.flows(host.cache, found, owners)
    return [near(rects) for at, rects in found.items() if at[0] == 'flow']


def test_a_computed_value_is_related_by_the_edit_only(show):
    host = summed(show)
    assert links(host) == {} and host.cache.flows == {}
    drag(host, 300., ROW * .5)
    host.frame()
    assert host.data['a'] != .25
    assert [(names(host, [origin]), names(host, found)) for origin, found in host.cache.flows.items()] == [({('a',)}, {'draw_float'})]
    assert related(host) == [near([cell(0), KNOB])] and len(painted(host).ribbons) == 1


@gui(listen=())
def clock(input_value: int, width=0., height=0.):
    """Changes every frame, for a reason of its own."""


def ticking(show):
    return summed(show, lambda tick: clock(tick, left=200., top=400., width=50., height=20.))


@pytest.mark.xfail(strict=True, reason='every change in the frames of an edit counts as its doing')
def test_a_value_that_moves_by_itself_is_not_in_the_wake_of_a_drag(show):
    host = ticking(show)
    during = []
    for at, down in enumerate((True, True, True, False)):
        host.frame((300. + 4. * at, ROW * .5), down, tick=at + 1)
        during.append([names(host, found) for found in host.cache.flows.values()])
    assert host.data['a'] != .25
    assert during[-1] == [{'draw_float'}]


def test_a_value_that_moves_by_itself_is_forgotten_after_the_drag(show):
    host = ticking(show)
    drag(host, 300., ROW * .5)
    for tick in range(1, 5):
        host.frame(tick=tick)
    assert [names(host, found) for found in host.cache.flows.values()] == [{'draw_float'}]


def test_a_view_that_follows_a_frame_after_the_edited_row_went(show):
    data, late = {'a': .25}, [1.25]

    def body(input_value=None, tick=0):
        if data['a'] == .25:
            draw_any(data, left=0., top=0., width=WIDE, height=TALL)
        aside(draw_float, late[0], name='sum')
        late[0] = data['a'] + 1.
    host = show(body)
    for at, down in enumerate((True, True, False, False)):
        host.frame((300. + 4. * at, ROW * .5), down, tick=at + 1)
    assert data['a'] != .25 and host.cache.places == {}
    assert painted(host).ribbons == [] and not set(host.cache.flows) - set(host.cache.records)


@pytest.mark.xfail(strict=True, reason='an edit that no longer moves the view does not take the relation back')
def test_a_relation_that_is_over_is_forgotten(show):
    data = {'use': True, 'a': .25, 'b': .5}

    def body():
        draw_any(data, left=0., top=0., width=WIDE, height=TALL)
        aside(draw_float, data['a'] if data['use'] else data['b'], name='chosen')
    host = show(body)
    drag(host, 300., ROW * 1.5)
    host.click(SPLIT + 10., ROW * .5)
    assert data['use'] is False
    held = data['a']
    drag(host, 300., ROW * 1.5)                  # `a` moves again, and the view does not
    assert data['a'] != held
    assert [names(host, [origin]) for origin, found in host.cache.flows.items() if found] == [{('use',)}]


def test_a_new_value_is_not_compared_when_nothing_was_edited(show):
    asked = []

    class Volume:
        """Stands for a tensor: `!=` makes another as large."""
        def __ne__(self, other):
            asked.append(1)
            return True
    host = show(lambda input_value=None, tick=0: aside(knob, Volume()))
    for tick in range(1, 4):
        host.frame(tick=tick)
    assert asked == []


# 7. Code

TEXT = '''GAIN = 0.5
ON = True
PAIR = [0.25, 0.75]

class Knobs:
    level = 7
    label = 'knob'

LAST = 11
''' + ''.join(f'LINE_{at} = {at + 100}\n' for at in range(40))
HIGH = 560.


def watched(host, source, state):
    """Keep the text of every version: the editor paints the one it last followed."""
    host.source, host.state, host.texts = source, state, {source.head: source.text}
    record = source.record

    def kept(*change, **by):
        host.texts[source.head] = source.text
        record(*change, **by)
    source.record = kept


@pytest.fixture
def code():
    syntax.tools()
    hosts = []

    def make(source=None, high=HIGH, body=None, tree=None):
        source, state = Source(TEXT) if source is None else source, EditorState()

        def both(**_):
            draw_editor(source, name='text', state=state, left=0., top=0., width=WIDE, height=high, fold_defaults=False)
            draw_any(source if tree is None else tree(source), name='tree', expand=3, left=WIDE, top=0., width=WIDE, height=HIGH)
            if body is not None:
                body(source)
        host = Host(gui(both), name='host', left=0., top=0., width=800., height=600.)
        watched(host, getattr(source, 'file', source), state)                 # (a Scope's text is its file's)
        hosts.append(host)
        settle(host)
        return host
    yield make
    for host in hosts:
        host.close()
        for model in host.source.each(host.source.models):
            if isinstance(model, Analysis):
                model.close()                    # a file's: its thread would outlive the run
        host.source.close()


def settle(host, frames=3):
    host.source.settle()
    for _ in range(frames):
        host.frame()


PLACES = {('GAIN',): r'^GAIN = (.*)$', ('ON',): r'^ON = (.*)$', ('PAIR', 0): r'^PAIR = \[(.*?),', ('PAIR', 1): r'^PAIR = \[.*?, (.*)\]$',
          ('Knobs', 'level'): r'level = (.*)$', ('Knobs', 'label'): r'label = (.*)$', ('LAST',): r'^LAST = (.*)$'}


def literal(host, path):
    """Where the literal at `path` is on screen: in the text the editor last painted (`Editor.seen`)."""
    ed = host.state.editor
    text = host.texts[ed.seen]
    low, stop = re.search(PLACES[path], text, re.M).span(1)
    line, start = text.count('\n', 0, low), text.rfind('\n', 0, low) + 1
    x, y = ed.gutter - ed.scroll_x, ed.rows.row(line) * ed.lh - ed.pane.scroll_offset[1]
    return tuple(round(at, 2) for at in (x + (low - start) * ed.cw, y, x + (stop - start) * ed.cw, y + ed.lh))


def wrong(host, paths=PLACES):
    """The places whose end in the editor is not where the literal is: path -> (is, should be)."""
    try:
        found = gui_links.ends(host.cache)
    except Exception as error:
        return repr(error)
    out = {}
    for path in paths:
        rects = [rect for rect in near(found.get((id(host.source), path), ())) if rect[0] < WIDE]
        if rects != [literal(host, path)]:
            out[path] = rects, literal(host, path)
    return out


def rowed(host, path):
    """A point in the value field of the tree's row at `path`."""
    cache = host.cache
    node = next(node for node, parts in cache.places.items() if parts == path)
    left, top, right, bottom = gui_links.box(cache, node)
    return (left + right) * .5, (top + bottom) * .5


def test_each_literal_ends_at_its_column(code):
    host = code()
    assert wrong(host) == {}
    assert all(len(rects) == 2 for (at, path), rects in gui_links.ends(host.cache).items() if path in PLACES)


def test_the_tree_passed_itself_is_the_same_source(code):
    assert wrong(code(tree=lambda source: source.tree)) == {}


def test_ends_follow_a_scroll_of_the_editor(code):
    host = code(high=200.)
    late = []
    for wheel in (0., -1., 0., 0.):
        host.frame((100., 100.), wheel=wheel)
        late.append(wrong(host, [('Knobs', 'level'), ('Knobs', 'label'), ('LAST',)]))
    assert host.state.editor.pane.scroll_offset[1] > 0
    assert late == [{}] * 4


def test_a_literal_scrolled_out_of_sight_ends_at_the_edge(code):
    host = code(high=200.)
    host.frame((100., 100.), wheel=-10.)
    host.frame()
    assert host.state.editor.pane.scroll_offset[1] > 200.
    x0, _, x1, _ = literal(host, ('GAIN',))
    assert near(gui_links.ends(host.cache)[id(host.source), ('GAIN',)])[0] == (x0, 0., x1, 0.)


def test_a_fold_ends_at_its_label(code):
    host = code()
    ed = host.state.editor
    host.click(ed.gutter - FOLD / 2, 4.5 * ed.lh)
    assert ed.rows.folded(4) == 2
    folded = gui_links.ends(host.cache)
    x, y = ed.x(4, len('class Knobs:')) + ed.cw, 4 * ed.lh
    for path in (('Knobs', 'level'), ('Knobs', 'label')):
        assert [rect for rect in near(folded[id(host.source), path]) if rect[0] < WIDE] == near([(x, y, x + len(' 2 lines ') * ed.cw, y + ed.lh)])
    assert wrong(host, [('GAIN',), ('LAST',)]) == {}


def test_a_fold_of_many_lines_ends_at_its_label(code):
    host = code(source=Source('class Many:\n' + ''.join(f'    at_{at} = {at}\n' for at in range(12)) + '\nLAST = 1\n'))
    ed = host.state.editor
    host.click(ed.gutter - FOLD / 2, .5 * ed.lh)
    x = ed.x(0, len('class Many:')) + ed.cw
    assert ed.rows.folded(0) == 12
    assert near(gui_links.ends(host.cache)[id(host.source), ('Many', 'at_5')])[0] == near([(x, 0., x + len(' 12 lines ') * ed.cw, ed.lh)])[0]


@pytest.mark.xfail(strict=True, reason='an item of a tuple in code is placed as plain data: no end in the editor')
def test_the_items_of_a_tuple_in_the_code_end_at_their_literals(code):
    host = code(source=Source('SIZE = (10, 20)\nLAST = 1\n'))
    ed, found = host.state.editor, gui_links.ends(host.cache)
    x = ed.gutter + 8 * ed.cw
    assert [near(found.get((id(host.source), ('SIZE', at)), [])) for at in (0, 1)] == [
        near([(x + 4 * at * ed.cw, 0., x + (4 * at + 2) * ed.cw, ed.lh), cell(1 + at, WIDE)]) for at in (0, 1)]


@pytest.mark.xfail(strict=True, reason='the gutter is taken off the part of the editor in view, not off the editor')
def test_an_editor_partly_out_of_its_parent(show):
    syntax.tools()
    source, state = Source(TEXT), EditorState()

    def body():
        draw_editor(source, name='text', state=state, left=-60., top=0., width=WIDE, height=HIGH, fold_defaults=False)
        draw_any(source, name='tree', left=WIDE, top=0., width=WIDE, height=HIGH)
    host = show(body)
    try:
        watched(host, source, state)
        settle(host)
        x0, y0, x1, y1 = literal(host, ('GAIN',))
        assert near(gui_links.ends(host.cache)[id(source), ('GAIN',)])[0] == (x0 - 60., y0, x1 - 60., y1)
    finally:
        source.close()


def follow(host, steps, frames=3):
    """The frames, by number, after which an end in the editor was not on its literal."""
    out = {}
    for at, step in enumerate(steps):
        host.frame(**step)
        if found := wrong(host):
            out[at] = found
    host.source.settle()
    for at in range(len(steps), len(steps) + frames):
        host.frame()
        if found := wrong(host):
            out[at] = found
    return out


passed = pytest.mark.parametrize('tree', [None, lambda source: source.tree], ids=['source', 'tree'])


@passed
def test_ends_follow_an_edit_through_the_tree_on_the_same_line(code, tree):
    host = code(tree=tree)
    x, y = rowed(host, ('PAIR', 0))
    late = follow(host, [{'position': (x + by, y), 'down': down} for by, down in ((0, True), (4, True), (12, True), (100, True), (100, False))])
    first, second = re.search(r'PAIR = \[(.*), (.*)\]', host.source.text).groups()
    assert len(first) != len('0.25') and second == '0.75'
    assert late == {}


@passed
def test_ends_follow_an_edit_through_the_tree_on_a_line_above(code, tree):
    host = code(tree=tree)
    x, y = rowed(host, ('Knobs', 'label'))
    late = follow(host, [{'position': (x, y), 'down': True}, {'down': False}, {'text': 'longer'}, {'text': ' still'}])
    assert 'longer still' in host.source.text
    assert late == {}


@passed
def test_ends_follow_typing_above_in_the_editor(code, tree):
    host = code(tree=tree)
    lh = host.state.editor.lh
    keys = [glfw.KEY_HOME, glfw.KEY_ENTER, glfw.KEY_UP]
    steps = [{'position': (100., .5 * lh), 'down': True}, {'down': False}, *({'keys': [(key, 0)]} for key in keys),
             *({'text': char} for char in 'TOP = 1'), {'keys': [(glfw.KEY_ENTER, 0)]}]
    late = follow(host, steps)
    assert host.source.text.startswith('TOP = 1\n\nGAIN')
    assert late == {}


def typed_into_the_first_of_a_pair(host):
    ed = host.state.editor
    x, y = ed.x(2, len('PAIR = [0.25')), 2.5 * ed.lh
    late = follow(host, [{'position': (x, y), 'down': True}, {'down': False}, {'text': '1'}, {'text': '2'}, {'text': '3'}])
    assert 'PAIR = [0.25123, 0.75]' in host.source.text
    return late


@passed
def test_the_other_ends_follow_typing_in_a_literal(code, tree):
    late = typed_into_the_first_of_a_pair(code(tree=tree))
    assert not {path for found in late.values() for path in found} - {('PAIR', 0)}


@pytest.mark.xfail(strict=True, reason='typing at the end of a literal: no end in the editor until it is read again')
def test_a_literal_typed_into_keeps_its_end(code):
    assert typed_into_the_first_of_a_pair(code()) == {}


def test_ends_in_the_frame_code_is_written_after_the_editor_was_drawn(code):
    writes = []

    def body(source):
        if writes:
            source.splice(0, 0, writes.pop())
    host = code(body=body)
    writes.append('# one\n# two\n')
    wake(host)
    late = follow(host, [{}, {}])
    assert host.source.text.startswith('# one\n# two\n')
    assert late == {}


@pytest.mark.parametrize('tree', [None, pytest.param(lambda source: source.tree, marks=pytest.mark.xfail(
    strict=True, reason='the reading landed, the unseen collection did not take it: one frame moved twice'))], ids=['source', 'tree'])
def test_the_editor_s_ends_follow_while_the_tree_is_scrolled_out_of_sight(show, tree):
    syntax.tools()
    source, state = Source(TEXT), EditorState()

    @gui(scroll=True)
    def panel(input_value: object, width=0., height=0.):
        draw_any(source if tree is None else tree(source), name='tree', expand=3, left=0., top=0., width=WIDE, height=300.)
        knob(1, name='foot', left=0., top=1500., width=WIDE, height=20.)

    def body():
        draw_editor(source, name='text', state=state, left=0., top=0., width=WIDE, height=HIGH, fold_defaults=False)
        panel(None, name='panel', left=WIDE, top=0., width=WIDE, height=HIGH)
    host = show(body)
    try:
        watched(host, source, state)
        settle(host)
        assert wrong(host) == {}
        host.frame((600., 450.), wheel=-20.)
        host.frame()
        lh = state.editor.lh
        late = follow(host, [{'position': (100., .5 * lh), 'down': True}, {'down': False},
                             {'keys': [(glfw.KEY_HOME, 0)]}, {'keys': [(glfw.KEY_ENTER, 0)]}])
        assert source.text == '\n' + TEXT
        assert late == {}
    finally:
        source.close()


def test_a_view_passed_a_value_of_the_code_is_an_end(code):
    host = code(body=lambda source: knob(source['GAIN'], left=0., top=570., width=100., height=20.))
    assert (0., 570., 100., 590.) in near(gui_links.ends(host.cache)[id(host.source), ('GAIN',)])


def middle_click(host, x, y):
    """A middle click as ImGui tells it, seen by `paint` (the host presents nothing: it is called here)."""
    host.io.mouse_down[2] = True
    host.frame((x, y))
    painted(host)
    host.io.mouse_down[2] = False
    for _ in range(3):
        host.frame()
    ed = host.state.editor
    return ed.doc.place(ed.doc.caret)


@pytest.mark.parametrize('path, place', [(('GAIN',), (0, 7)), (('PAIR', 1), (2, 14)), (('Knobs', 'level'), (5, 12))], ids=str)
def test_a_middle_click_on_a_row_goes_to_the_literal(code, path, place):
    host = code(high=60.)
    assert middle_click(host, *rowed(host, path)) == place
    ed = host.state.editor
    top = ed.rows.row(place[0]) * ed.lh - ed.pane.scroll_offset[1]
    assert 0. <= top <= 60. - ed.lh and ed.focused


def test_a_middle_click_opens_the_fold_over_the_literal(code):
    host = code()
    ed = host.state.editor
    host.click(ed.gutter - FOLD / 2, 4.5 * ed.lh)
    assert ed.rows.hidden(6)
    assert middle_click(host, *rowed(host, ('Knobs', 'label'))) == (6, 12) and not ed.rows.hidden(6)


def test_a_middle_click_beside_every_end_goes_nowhere(code):
    assert middle_click(code(), 450., 100.) == (0, 0)


@pytest.mark.xfail(strict=True, reason='the line is counted from the text\'s first, `Source.jump` takes a line of the file')
def test_a_middle_click_in_an_excerpt_of_a_file(show):
    syntax.tools()
    source, state = Source(TEXT), EditorState()

    def body():
        draw_editor(source, name='text', state=state, first_line=3, left=0., top=0., width=WIDE, height=HIGH, fold_defaults=False)
        draw_any(source, name='tree', expand=3, left=WIDE, top=0., width=WIDE, height=HIGH)
    host = show(body)
    try:
        watched(host, source, state)
        settle(host)
        assert middle_click(host, *rowed(host, ('Knobs', 'level'))) == (5, 12)
    finally:
        source.close()


def test_a_file_s_literals(code, tmp_path):
    path = tmp_path / 'look.py'
    path.write_text(TEXT)
    host = code(source=Source(path))
    assert wrong(host) == {}


# 8. Two revisions of a text

BEFORE = '''one = 1
two = 2

def work():
    first = 1
    second = 2
    return first

last = 9
''' + ''.join(f'line_{at} = {at}\n' for at in range(30))


def texts(*found):
    return [Source(text, 'notes.txt') for text in found]


def runs(old, new):
    return gui_links.differences(*texts(old, new))


@pytest.mark.parametrize('old, new, found', [
    ('a\nb\nc\n', 'a\nb\nc\n', []),
    ('a\nc\n', 'a\nb\nc\n', [(1, 0, 1, 1)]),
    ('a\nb\nc\n', 'a\nc\n', [(1, 1, 1, 0)]),
    ('a\nb\nc\n', 'a\nB\nc\n', [(1, 1, 1, 1)]),
    ('a\nb\n', 'a\nb\nb\n', [(2, 0, 2, 1)]),
    ('a', 'a\n', [(1, 0, 1, 1)]),
    ('', 'a\nb', [(0, 1, 0, 2)]),
    ('é = 1\n', 'è = 1\n', [(0, 1, 0, 1)]),
], ids=['nothing', 'added', 'removed', 'changed', 'repeated', 'ended', 'from nothing', 'half a character'])
def test_differences(old, new, found):
    assert runs(old, new) == found


def test_two_edits_far_apart_are_two_runs():
    lines = BEFORE.split('\n')
    lines[1], lines[30] = 'two = 22', 'other = 0'
    assert runs(BEFORE, '\n'.join(lines)) == [(1, 1, 1, 1), (30, 1, 30, 1)]


@pytest.mark.xfail(strict=True, reason='`SequenceMatcher` drops lines that repeat from 200 lines on: all between the edits is one run')
def test_two_edits_far_apart_among_lines_that_repeat():
    lines = ['    [0, 0, 0],'] * 300
    old = '\n'.join(lines)
    lines[10], lines[290] = '    [1, 0, 0],', '    [0, 0, 1],'
    assert runs(old, '\n'.join(lines)) == [(10, 1, 10, 1), (290, 1, 290, 1)]


def test_the_runs_follow_an_edit_and_its_undo():
    old, new = texts(BEFORE, BEFORE)
    assert gui_links.differences(old, new) == []
    new.splice(0, 3, 'uno')
    assert gui_links.differences(old, new) == [(0, 1, 0, 1)]
    assert gui_links.differences(old, new) is gui_links.differences(old, new)
    new.splice(0, 3, 'one')
    assert gui_links.differences(old, new) == []


def test_the_runs_rebuild_the_new_text():
    pick = random.Random(1)
    words = ['a', 'b', '', 'é', 'è', '  c', '\U0001F600', '\U0001F601', 'a']
    for _ in range(300):
        old = [pick.choice(words) for _ in range(pick.randrange(1, 9))]
        new = list(old)
        for _ in range(pick.randrange(4)):
            at = pick.randrange(len(new) + 1)
            new[at:at + pick.randrange(3)] = [pick.choice(words) for _ in range(pick.randrange(3))]
        new = new or ['']
        made, at = [], 0
        for first, gone, other, came in runs('\n'.join(old), '\n'.join(new)):
            made += old[at:first]
            assert len(made) == other and old[first:first + gone] != new[other:other + came], (old, new)
            made, at = made + new[other:other + came], first + gone
        assert made + old[at:] == new, (old, new)


@pytest.fixture
def sides():
    """Editors side by side, one for each source."""
    syntax.tools()
    hosts = []

    def make(*sources, high=HIGH):
        wide = 800. / len(sources)
        states = [EditorState() for _ in sources]

        def body():
            for at, (source, state) in enumerate(zip(sources, states)):
                draw_editor(source, name=f'text {at}', state=state, left=at * wide, top=0., width=wide, height=high, fold_defaults=False)
        host = Host(gui(body), name='host', left=0., top=0., width=800., height=600.)
        host.sources, host.editors, host.wide = sources, [state.editor for state in states], wide
        hosts.append(host)
        for _ in range(3):
            for source in sources:
                source.settle()
            host.frame()
        return host
    yield make
    for host in hosts:
        host.close()
        for source in host.sources:
            source.close()


def revised(host):
    """(kind, first line on the left, on the right) -> its two rectangles, left one first."""
    found = {}
    gui_links.revisions(host.cache, gui_links.panes(host.cache), found)
    return {(kind, first, other): [tuple(round(side, 2) for side in rect) for rect in rects]
            for (kind, _, _, first, other), rects in found.items()}


def band(host, side, row, count, high=HIGH):
    """The rectangle of `count` rows from `row` of the editor `side`."""
    ed = host.editors[side]
    top = row * ed.lh - ed.pane.scroll_offset[1]
    return tuple(round(at, 2) for at in (side * host.wide + ed.gutter, min(max(top, 0.), high),
                                         (side + 1) * host.wide - BAR, min(max(top + count * ed.lh, 0.), high)))


AFTER = BEFORE.replace('two = 2\n', 'two = 2\nthree = 3\nfour = 4\n').replace('second = 2', 'second = 3').replace('line_3 = 3\n', '')


def test_revisions_are_joined_by_what_happened(sides):
    host = sides(*texts(BEFORE, AFTER))
    assert revised(host) == {('added', 2, 2): [band(host, 0, 2, 0), band(host, 1, 2, 2)],
                             ('changed', 5, 7): [band(host, 0, 5, 1), band(host, 1, 7, 1)],
                             ('removed', 12, 14): [band(host, 0, 12, 1), band(host, 1, 14, 0)]}
    drawn = painted(host)
    assert len(drawn.ribbons) == 3 and len(drawn.washed) == 6


def test_the_left_editor_is_the_older(sides):
    old, new = texts(BEFORE, AFTER)
    assert [kind for kind, *_ in revised(sides(new, old))] == ['removed', 'changed', 'added']


def test_three_revisions_are_joined_side_to_side(sides):
    host = sides(*texts('a\n', 'a\nb\n', 'a\nb\nc\n'))
    assert revised(host) == {('added', 1, 1): [band(host, 0, 1, 0), band(host, 1, 1, 1)],
                             ('added', 2, 2): [band(host, 1, 2, 0), band(host, 2, 2, 1)]}


def test_texts_that_are_no_revisions_are_not_joined(sides):
    source = Source(BEFORE, 'notes.txt')
    assert revised(sides(source, source)) == {}
    assert revised(sides(Source(BEFORE, 'notes.txt'), Source(AFTER, 'other.txt'))) == {}
    assert revised(sides(Source(BEFORE), Source(AFTER))) == {}
    assert revised(sides(*texts(BEFORE, BEFORE))) == {}


def test_revisions_follow_a_scroll(sides):
    host = sides(*texts(BEFORE, AFTER), high=200.)
    for wheel in (-2., 0.):
        host.frame((500., 100.), wheel=wheel)
        found = revised(host)
        assert found['removed', 12, 14] == [band(host, 0, 12, 1, 200.), band(host, 1, 14, 0, 200.)]
        assert found['added', 2, 2] == [band(host, 0, 2, 0, 200.), band(host, 1, 2, 2, 200.)]
    assert host.editors[1].pane.scroll_offset[1] > 0. == host.editors[0].pane.scroll_offset[1]


def test_revisions_under_a_fold_are_on_the_line_that_stands_for_it(sides):
    host = sides(*texts(BEFORE, AFTER))
    ed = host.editors[0]
    host.click(ed.gutter - FOLD / 2, 3.5 * ed.lh)
    assert ed.rows.folded(3) == 3
    found = revised(host)
    assert found['changed', 5, 7] == [band(host, 0, 3, 1), band(host, 1, 7, 1)]
    assert found['removed', 12, 14] == [band(host, 0, 9, 1), band(host, 1, 14, 0)]


def test_revisions_follow_typing(sides):
    host = sides(*texts(BEFORE, BEFORE))
    ed = host.editors[1]
    host.click(WIDE + ed.gutter + 1., .5 * ed.lh)
    host.frame(text='x')
    host.frame(keys=[(glfw.KEY_ESCAPE, 0)])      # (the suggestions would take Enter)
    assert revised(host) == {('changed', 0, 0): [band(host, 0, 0, 1), band(host, 1, 0, 1)]}
    host.frame(keys=[(glfw.KEY_ENTER, 0)])
    assert revised(host) == {('added', 0, 0): [band(host, 0, 0, 0), band(host, 1, 0, 1)]}
    host.frame(keys=[(glfw.KEY_BACKSPACE, 0)])
    host.frame(keys=[(glfw.KEY_BACKSPACE, 0)])
    assert host.sources[1].text == BEFORE and revised(host) == {}


# 9. Cost and lifetime

def test_plain_views_cost_nothing(show, monkeypatch):
    host = show(lambda: (aside(knob, 1), None)[1])
    drag(host, 50., 410.)
    assert host.cache.places == {} and host.cache.flows == {}
    monkeypatch.setattr(gui_links, 'ends', None)
    assert gui_links.paint(host.cache, None, (0., 0.)) is None


def test_places_hold_no_retired_row(show):
    data, shown = {at: at for at in range(200)}, [True]

    def body():
        if shown[0]:
            draw_any(data, left=0., top=0., width=WIDE, height=TALL)
        aside(knob, 1)
    host = show(body)
    count = len(host.cache.places)
    for _ in range(12):
        host.frame((300., 100.), wheel=-5.)
        assert not set(host.cache.places) - set(host.cache.records)
    assert (0,) not in host.cache.places.values() and len(host.cache.places) <= count + 2, (count, len(host.cache.places))
    shown[0] = False
    wake(host)
    host.frame()
    assert host.cache.places == {} and gui_links.ends(host.cache) == {}


def test_a_row_out_of_sight_ends_at_the_edge_at_half_strength(two):
    data = {at: at for at in range(200)}
    host = two(data)
    found = links(host)
    below = [rects for rects in found.values() if rects[0][3] <= rects[0][1]]
    assert below == [near([(cell(0)[0], TALL, cell(0)[2], TALL), (cell(0, WIDE)[0], TALL, cell(0, WIDE)[2], TALL)])]
    assert sorted(painted(host).ribbons) == [gui_links.FAINT * .5] + [gui_links.FAINT] * (len(found) - 1)
