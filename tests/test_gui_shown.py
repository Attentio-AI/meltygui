"""Experiment: a view about other views (core/rendering/gui_shown.py). No GL: a headless cache is
driven frame by frame as the host does (input pass, tree, flush) and each body records its runs."""
from types import SimpleNamespace

import pytest

from meltygui.core.rendering import gui_shown
from meltygui.core.rendering.gui_prototype import _window
from meltygui.core.rendering.gui_shown import part, shown
from meltygui.core.rendering.retained_gui_prototype import RetainedGui


class Stage:
    """`frame(root)` is one host frame; `runs` is the views that ran in it, in order."""

    def __init__(self):
        self.cache = RetainedGui(graphics=False)
        self.gui = self.cache.gui
        self.runs = []
        self.asked = 0
        self.cache.request_frame = self.request

    def request(self):
        self.asked += 1

    def frame(self, root):
        cache = self.cache
        del self.runs[:]
        self.asked = 0
        cache._take_later()
        cache.flush()
        with cache.frame():
            root()
        cache.flush()
        return list(self.runs)

    def settle(self, root, limit=8):
        """Frames until none is asked for: the runs of each."""
        frames = [self.frame(root)]
        while self.asked and len(frames) < limit:
            frames.append(self.frame(root))
        return frames


@pytest.fixture
def stage():
    stage = Stage()
    token = _window.set(SimpleNamespace(cache=stage.cache))
    yield stage
    _window.reset(token)
    stage.cache.close()


def pair(stage):
    """Two unrelated views of related numbers: `knobs` calls a keyed child per item, `bars` draws its own and names them."""
    @stage.gui(width=80, height=20)
    def knob(input_value):
        stage.runs.append(f'knob {input_value}')

    @stage.gui(width=100, height=100)
    def knobs(input_value: dict):
        stage.runs.append('knobs')
        for at, (name, value) in enumerate(input_value.items()):
            knob(value, key=name, left=0, top=at * 20)

    @stage.gui(width=100, height=100)
    def bars(input_value: dict, named=True):
        stage.runs.append('bars')
        for at, name in enumerate(input_value if named else ()):
            part(name, 10, at * 30, 50, 30)

    return knobs, bars


def test_a_reader_sees_what_two_views_were_given_and_where_they_drew_it(stage):
    knobs, bars = pair(stage)
    xs, ys, seen = {'a': 1.0, 'b': 2.0}, {'a': 10.0, 'b': 20.0}, {}

    @stage.gui(width=40, height=100)
    def gap(a, b):
        stage.runs.append('gap')
        a, b = shown(a), shown(b)
        seen.update(a=a, b=b, values=(a.value, b.value), rects=(a.rect, b.rect),
                    knobs={key: (item.value, tuple(item.rect)) for key, item in a.parts.items()},
                    bars={key: (item.value, tuple(item.rect)) for key, item in b.parts.items()})

    def root():
        knobs(xs, left=0, top=0)
        gap(knobs, bars, left=100, top=10)
        bars(ys, left=140, top=0)

    frames = stage.settle(root)
    assert frames[0] == ['knobs', 'knob 1.0', 'knob 2.0', 'gap', 'bars', ], 'the reader ran ahead of bars in the first frame'
    assert frames[1:] == [['gap']], 'and once more for the view that came after it'
    assert seen['a'] and seen['b'] and seen['values'] == (xs, ys) and seen['values'][0] is xs
    assert tuple(seen['rects'][0]) == (-100, -10, 100, 100), 'a view to the left of the reader, in the reader\'s coordinates'
    assert tuple(seen['rects'][1]) == (40, -10, 100, 100)
    assert seen['knobs'] == {'a': (1.0, (-100, -10, 80, 20)), 'b': (2.0, (-100, 10, 80, 20))}, 'the views it called, by key'
    assert seen['bars'] == {'a': (10.0, (50, -10, 50, 30)), 'b': (20.0, (50, 20, 50, 30))}, 'the parts it named, with the value under that key'
    assert stage.settle(root) == [[]], 'idle: no body runs and no frame is asked for'


def test_a_reader_runs_once_in_the_frame_a_view_it_read_ran_or_moved(stage):
    knobs, bars = pair(stage)
    xs, ys, place, seen = {'a': 1.0}, {'a': 10.0}, [140], []

    @stage.gui(width=40, height=100)
    def gap(a, b):
        stage.runs.append('gap')
        a, b = shown(a), shown(b)
        seen.append((a.parts['a'].value, b.parts['a'].value, b.rect.left) if a.parts and b.parts else None)

    def root():
        knobs(xs, left=0, top=0)
        bars(ys, left=place[0], top=0)
        gap(knobs, bars, left=100, top=0)

    assert stage.settle(root) == [['knobs', 'knob 1.0', 'bars', 'gap']] and seen[-1] == (1.0, 10.0, 40)
    xs['a'], ys['a'] = 2.0, 20.0
    stage.cache.invalidate(xs)
    stage.cache.invalidate(ys)
    assert stage.settle(root) == [['knobs', 'knob 2.0', 'bars', 'gap']], 'one frame, the reader last and once'
    assert seen[-1] == (2.0, 20.0, 40), 'both new values together'
    place[0] = 180
    assert stage.settle(root) == [['gap']], 'a view that only moved does not run: its reader does'
    assert seen[-1] == (2.0, 20.0, 80)
    assert stage.settle(root) == [[]]


def test_a_view_about_a_view_about_views_settles_in_the_same_frame(stage):
    knobs, bars = pair(stage)
    xs, ys, seen = {'a': 1.0}, {'a': 10.0}, {}

    @stage.gui(width=40, height=100)
    def ratio(a, b, found: dict):
        stage.runs.append('ratio')
        a, b = shown(a), shown(b)
        for key in a.parts.keys() & b.parts.keys():
            found[key] = b.parts[key].value / a.parts[key].value
            part(key, 0, 0, 40, 10, found[key])

    def level(depth):
        @stage.gui(width=40, height=100, state_id=f'level{depth}')
        def view(below, original, found: dict):
            stage.runs.append(f'level {depth}')
            below, original = shown(below), shown(original)
            for key, item in below.parts.items():
                found[key] = item.value + 1
                part(key, 0, 0, 40, 10, found[key])
            seen[depth] = dict(found), below.state.found if below else None, original.value
        return view

    levels = [level(depth) for depth in range(1, 6)]

    def root():
        knobs(xs, left=0, top=0)
        bars(ys, left=140, top=0)
        # Declared deepest first: no level is run by its place in the tree.
        below = [ratio] + levels
        for depth in reversed(range(len(levels))):
            levels[depth](below[depth], bars, left=200 + 40 * depth, top=0)
        ratio(knobs, bars, left=100, top=0)

    stage.settle(root)
    assert seen[5][0] == {'a': 15.0}, 'five views deep, each about the one before it and an original'
    xs['a'], ys['a'] = 2.0, 30.0
    stage.cache.invalidate(xs)
    stage.cache.invalidate(ys)
    assert stage.settle(root) == [['knobs', 'knob 2.0', 'bars', 'ratio', 'level 1', 'level 2', 'level 3', 'level 4', 'level 5']], \
        'one frame: each level once, after what it reads'
    assert seen[5][0] == {'a': 20.0} and seen[1][1] == {'a': 15.0} and seen[5][2] is ys, 'a reader reads the state and the value of what it reads'
    assert stage.settle(root) == [[]]


def test_two_views_about_each_other_settle(stage):
    said = {}

    @stage.gui(width=40, height=40)
    def one(count: int = 0, draw_state=None):
        stage.runs.append('one')
        other = shown(two)
        said['one'] = other.state.count if other else None
        draw_state.count = count + 1

    @stage.gui(width=40, height=40)
    def two(count: int = 0, draw_state=None):
        stage.runs.append('two')
        other = shown(one)
        said['two'] = other.state.count if other else None
        draw_state.count = count + 1

    def root():
        one(left=0, top=0)
        two(left=40, top=0)

    frames = stage.settle(root)
    assert len(frames) <= 3 and sum(len(frame) for frame in frames) <= 5, f'a loop of readers ends: {frames}'
    assert stage.settle(root) == [[]]


def test_a_view_that_is_not_there_is_empty_until_it_is(stage):
    knobs, bars = pair(stage)
    there, seen = [False], []

    @stage.gui(width=40, height=40)
    def gap(a):
        stage.runs.append('gap')
        a = shown(a)
        seen.append((bool(a), a.value, tuple(a.rect), a.parts, a.state))

    def root():
        gap(bars, left=0, top=0)
        if there[0]:
            bars({'a': 1.0}, left=40, top=0, name='late')

    assert stage.settle(root) == [['gap']] and seen[-1] == (False, None, (0, 0, 0, 0), {}, None)
    there[0] = True
    assert stage.settle(root) == [['bars', 'gap']] and seen[-1][0] and seen[-1][1] == {'a': 1.0}
    there[0] = False
    assert stage.settle(root) == [['gap']] and not seen[-1][0], 'and empty again once it is gone'
    assert stage.settle(root) == [[]]


def test_one_of_several_is_asked_for_by_key_and_stale_parts_are_forgotten(stage):
    knobs, bars = pair(stage)
    named, seen = [True], {}

    @stage.gui(width=40, height=40)
    def gap(a):
        stage.runs.append('gap')
        seen.update(first=shown(a).value, second=shown(a, 'second').value, none=bool(shown(a, 'third')),
                    parts=set(shown(a, 'second').parts), keys=set(shown(knobs).parts))

    first, second = {'a': 1.0}, {'b': 2.0}

    def root():
        bars(first, left=0, top=0)
        bars(second, left=0, top=100, key='second', named=named[0])
        knobs({'x': 1.0, 'y': 2.0}, left=100, top=0)
        gap(bars, left=200, top=0)

    stage.settle(root)
    assert seen == {'first': first, 'second': second, 'none': False, 'parts': {'b'}, 'keys': {'x', 'y'}}
    named[0] = False
    stage.settle(root)
    assert seen['parts'] == set(), 'a run that names no part leaves none'


def test_a_reader_waits_for_the_tree_and_never_runs_twice_in_a_frame(stage):
    """Ahead of the tree a reader would see one view's new value beside another's old one."""
    knobs, bars = pair(stage)
    xs, seen = {'a': 1.0}, []

    @stage.gui(width=40, height=100)
    def gap(a, b, view_events=None):
        stage.runs.append('gap')
        a, b = shown(a), shown(b)
        seen.append((a.parts['a'].value, b.parts['a'].value))

    def root():
        knobs(xs, left=0, top=0)
        bars({'a': xs['a'] * 10}, left=140, top=0)       # derived by the caller, as an app does
        gap(knobs, bars, left=100, top=0)

    stage.settle(root)
    xs['a'] = 2.0
    stage.cache.invalidate(xs)      # knobs runs in the flush ahead of the tree, bars only with the tree
    assert stage.settle(root) == [['knobs', 'knob 2.0', 'bars', 'gap']] and seen[-1] == (2.0, 20.0), 'never (2.0, 10.0)'
    xs['a'] = 3.0
    stage.cache.invalidate(xs)
    stage.cache.send(stage.cache.graph.peers(f'object:{id(gui_shown._function(gap))}')[0], 'poke')
    frames = stage.settle(root)
    # (The root passes bars a new dict on every frame, so bars runs in each.)
    assert frames == [['knobs', 'knob 3.0', 'gap', 'bars'], ['bars', 'gap']], 'its own input ran it ahead of the tree: the next frame is its'
    assert seen[-2:] == [(3.0, 20.0), (3.0, 30.0)], 'a reader its own input runs sees the frame as it is then, and the settled one next'


def test_a_view_about_views_returns_an_edit_like_any_view(stage):
    knobs, bars = pair(stage)
    xs = {'a': 1.0}

    @stage.gui(width=40, height=100)
    def double(input_value: dict, a):
        stage.runs.append('double')
        total = sum(item.value for item in shown(a).parts.values())
        if input_value.get('total') != total:
            input_value['total'] = total
            return True, input_value

    totals = {}

    def root():
        knobs(xs, left=0, top=0)
        double(totals, knobs, left=100, top=0)

    stage.settle(root)
    assert totals == {'total': 1.0}
    xs['a'] = 5.0
    stage.cache.invalidate(xs)
    # (The empty frame is the one every returned edit asks for, to hear what its caller kept.)
    assert stage.settle(root) == [['knobs', 'knob 5.0', 'double'], []] and totals == {'total': 5.0}


def test_parts_are_the_inline_views_and_one_key_under_two_functions_stays_two(stage):
    seen = {}

    @stage.gui(width=40, height=20)
    def number(input_value):
        pass

    @stage.gui(width=40, height=20)
    def text(input_value):
        pass

    @stage.gui(width=100, height=100)
    def source(input_value):
        number(7, key='k', left=0, top=0)
        text('seven', key='k', left=0, top=20)
        text('a panel', name='_error', melty_window=True, left=0, top=40)   # as a view that raised shows its error

    @stage.gui(width=40, height=40)
    def reader(a):
        seen.update({key: item.value for key, item in shown(a).parts.items()})

    def root():
        source(None, left=0, top=0)
        reader(source, left=100, top=0)

    stage.settle(root)
    assert seen == {'k': 7, ('text', 'k'): 'seven'}, 'no floating window among the parts, and neither keyed view lost'


def test_a_reader_reads_the_copy_of_a_view_in_its_own_panel(stage):
    """Two copies of one panel on one object, the same key in both: each label reads its own thermometer."""
    data, seen, shape = {'temperature': 23}, {}, {'first': True, 'shift': 0.0}

    @stage.gui
    def thermometer(input_value):
        pass

    @stage.gui
    def label(input_value, side=''):
        item = shown(thermometer, 'same')
        seen[side] = tuple(item.rect[:2]) if item else None

    @stage.gui
    def panel(input_value, side='', x=25.0):
        thermometer(input_value, key='same', left=x, top=6.0, width=72.0, height=50.0)
        label(input_value, side, name='caption', left=150.0, top=6.0, width=80.0, height=50.0)

    @stage.gui(width=500, height=300)
    def page(input_value, first=True, shift=0.0):
        if first:
            panel(data, 'top', key='A', left=0.0, top=0.0, width=300.0, height=80.0)
        panel(data, 'bottom', x=25.0 + shift, key='B', left=0.0, top=100.0, width=300.0, height=80.0)

    def root():
        page(None, left=0, top=0, **shape)

    stage.settle(root)
    assert seen == {'top': (-125.0, 0.0), 'bottom': (-125.0, 0.0)}, 'not the one 100 px above'
    shape['shift'] = 20.0
    stage.settle(root)
    assert seen == {'top': (-125.0, 0.0), 'bottom': (-105.0, 0.0)}
    shape['first'] = False
    stage.settle(root)
    assert seen['bottom'] == (-105.0, 0.0)
    shape['first'] = True
    stage.settle(root)
    assert seen == {'top': (-125.0, 0.0), 'bottom': (-105.0, 0.0)}, 'a panel that came back reads its own again'
    assert stage.settle(root) == [[]]


def test_a_reader_declared_through_paints_over_a_view_and_leaves_it_the_pointer(stage):
    pressed = []

    @stage.gui(width=100, height=40)
    def toggle(input_value, event=None):
        if event.left_mouse_down():
            pressed.append(True)

    @stage.gui(width=300, height=300, listen=(), through=True)
    def over(a):
        stage.runs.append(tuple(shown(a).rect))

    @stage.gui(width=300, height=300, listen=())
    def cover(a):
        pass

    kinds = [over]

    def root():
        toggle(False, name='toggle', left=10, top=10)
        kinds[0](toggle, name='over', left=0, top=0)

    def press():
        stage.settle(root)
        router = stage.cache.imgui_input
        io = SimpleNamespace(mouse_pos=(20.0, 20.0), mouse_down=[True, False, False, False, False], mouse_wheel=0.0,
                             mouse_wheel_horizontal=0.0, keys_down=(), key_ctrl=False, key_shift=False, key_alt=False,
                             key_super=False)
        io.mouse_down[0] = False
        router.process(io)
        io.mouse_down[0] = True
        router.process(io)
        stage.settle(root)
        return len(pressed)

    assert press() == 1 and stage.cache.through, 'the press went to the view under the reader'
    assert (10.0, 10.0, 100.0, 40.0) in stage.runs, 'which it read'
    kinds[0] = cover
    assert press() == 1, 'a view that is not declared through takes it, as ever'


def test_a_collection_key_keeps_the_keys_that_lead_to_its_item(stage):
    from meltygui.core.rendering.keyed import KeyPath
    seen = {}

    @stage.gui(width=40, height=20)
    def field(input_value):
        pass

    @stage.gui(width=100, height=100)
    def tree(input_value):
        field(12, key=KeyPath("\x1f'LEFT'\x1f'gain'", ('LEFT', 'gain')), left=0, top=0)
        field(12, key=KeyPath("\x1f'RIGHT'\x1f'gain'", ('RIGHT', 'gain')), left=0, top=20)

    @stage.gui(width=40, height=40)
    def reader(a):
        seen.update({item.key.parts: tuple(item.rect) for item in shown(a).parts.values()})

    def root():
        tree(None, left=0, top=0)
        reader(tree, left=100, top=0)

    stage.settle(root)
    assert seen == {('LEFT', 'gain'): (-100, 0, 40, 20), ('RIGHT', 'gain'): (-100, 20, 40, 20)}, 'two equal values, told apart by path'


def test_nothing_is_kept_or_asked_without_a_reader_and_a_retired_reader_is_dropped(stage):
    knobs, bars = pair(stage)
    reading = [False]

    @stage.gui(width=40, height=40)
    def gap(a):
        shown(a)

    def root():
        knobs({'a': 1.0}, left=0, top=0)
        if reading[0]:
            gap(knobs, left=100, top=0)

    stage.settle(root)
    cache = stage.cache
    assert not cache.watch and not cache.parts and cache.watched is None, 'no reader: the frame asks nothing'
    assert cache.keys == {node: 'a' for node in cache.keys}, 'only a keyed or named call is remembered'
    reading[0] = True
    stage.settle(root)
    assert len(cache.watch) == 1
    reading[0] = False
    stage.settle(root)
    assert not cache.watch
