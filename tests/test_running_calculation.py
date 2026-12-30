"""An ordinary function and its Inspect controls share the same editable calculation."""
import sys
from runpy import run_path

import pytest
from editor_host import Host
from test_derivatives_plan import scene
from test_inspect_identity import choose
from test_inspect_state import orbited_cloud
from test_origin_paths import expand, inspect, nodes, popup_fields

from meltygui import Source, derivatives
from meltygui.model.source_file_model import flush


@pytest.mark.parametrize('lookup', ['direct', 'items'])
def test_edit_a_returned_calculation_once(tmp_path, lookup):
    """Any intermediate steps can be exposed. Solving must never replay the function."""
    calls = []
    path = tmp_path / 'meter.py'
    app = scene(path, """
        def amplify(value, depth):
            calls.append(depth)
            if depth:
                return amplify(value, depth - 1)
            return value * 20.

        def direct(levels, *, key):
            gain = levels[key]
            return 1. + amplify(gain, 2)

        def items(levels, *, key):
            for slot, gain in levels.items():
                if slot == key:
                    return 1. + amplify(gain, 2)
    """, calls=calls)
    _ = Source(path).tree
    other, chosen = ('track', '39'), ('track', 39)
    levels = {other: .5, chosen: .5}
    fields = derivatives(app[lookup], levels, key=chosen)
    assert fields['return'] == 11.
    for goal, gain in ((15., .7), (11., .5)):
        fields.assign('return', goal, through='gain')
        assert fields['return'] == pytest.approx(goal)
        assert levels == {other: .5, chosen: pytest.approx(gain)}
    assert calls == [2, 1, 0]


@pytest.mark.parametrize('iterator, target, read', [
    ('enumerate(levels)', '_, key', 'gain = levels[key]'),
    ('enumerate(levels.items())', '_, (key, gain)', ''),
    ('iter(levels.items())', 'key, gain', ''),
    ('enumerate(levels.items())', '_, (_, gain)', ''),
    ('zip(range(len(levels)), list(levels))', '_, key', 'gain = levels[key]'),
])
@pytest.mark.parametrize('skipped', [3., 5.])
def test_partly_consumed_iterator(tmp_path, iterator, target, read, skipped):
    """Equal or distinct values are fine. Only the entry Python actually used can change."""
    path = tmp_path / 'skip.py'
    total = scene(path, f"""
        def total(levels):
            rows = {iterator}
            next(rows)
            for {target} in rows:
                {read}
                return gain * 4
    """)['total']
    _ = Source(path).tree
    levels = {39: skipped, 40: 5.}
    fields = derivatives(total, levels)
    assert fields['return'] == 20.
    for goal in (24., 20.):
        fields.assign('return', goal, through='gain')
        assert fields['return'] == total(levels) == goal
        assert levels == {39: skipped, 40: goal / 4}


@pytest.mark.parametrize('iterator', ['enumerate(levels)', 'enumerate(levels, start=7)', 'zip(range(7, 3, -2), levels)'])
def test_partly_consumed_list(tmp_path, iterator):
    """The counter may start anywhere. The skipped equal value stays untouched."""
    path = tmp_path / 'sequence.py'
    total = scene(path, f"""
        def total(levels):
            rows = {iterator}
            next(rows)
            for index, gain in rows:
                return gain * 4
    """)['total']
    _ = Source(path).tree
    levels = [5., 5.]
    fields = derivatives(total, levels)
    for goal in (24., 20.):
        fields.assign('return', goal, through='gain')
        assert fields['return'] == total(levels) == goal
        assert levels == [5., goal / 4]


def test_saved_pair_keeps_the_value_that_python_read(tmp_path):
    """A detached pair may be read-only. Its value still comes from the saved row."""
    path = tmp_path / 'rows.py'
    total = scene(path, """
        def total(levels):
            rows = list(levels.items())
            levels[39] = 6.
            for pair in rows:
                key, gain = pair
                return gain * 4
    """)['total']
    _ = Source(path).tree
    levels = {39: 3., 40: 5.}
    fields = derivatives(total, levels)
    assert fields['return'] == 12.
    assert levels == {39: 6., 40: 5.}


@pytest.mark.parametrize('result', ['gain', 'gain * 1.'])
def test_named_input_of_a_direct_return(tmp_path, result):
    """An identity operation can disappear without changing the available edit."""
    path = tmp_path / 'direct.py'
    read = scene(path, f"""
        def read(levels):
            gain = levels['left']
            other = levels['right']
            return {result}
    """)['read']
    _ = Source(path).tree
    levels = {'left': .5, 'right': .5}
    fields = derivatives(read, levels)
    with pytest.raises((KeyError, ValueError)):
        fields.assign('return', .8, through='other')
    assert levels == {'left': .5, 'right': .5}
    for value in (.75, .5):
        fields.assign('return', value, through='gain')
        assert fields['return'] == value
        assert levels == {'left': value, 'right': .5}


def test_alias_keeps_the_path_used_in_the_calculation(tmp_path):
    """Both names can edit a shared price until their paths diverge."""
    path = tmp_path / 'order.py'
    total = scene(path, """
        def total(settings):
            a = settings['a']['price']
            b = settings['b']['price']
            return b * 4
    """)['total']
    _ = Source(path).tree
    shared = {'price': 5.}
    settings = {'a': shared, 'b': shared}
    held = derivatives(total, settings)
    with pytest.raises((KeyError, ValueError)):
        held.assign('return', 24., through='a')
    held.assign('return', 24., through='b')
    assert held.a == held.b == 6.
    held.b = 5.
    settings['b'] = settings['b'].copy()
    with pytest.raises(ValueError):
        held.b = 6.
    with pytest.raises(ValueError):
        held.assign('return', 24., through='b')
    assert settings['a']['price'] == settings['b']['price'] == 5.
    fresh = derivatives(total, settings)
    for goal in (24., 20.):
        fresh.assign('return', goal, through='b')
        assert fresh['return'] == total(settings) == goal
        assert settings['a']['price'] == 5.


def test_two_paths_to_one_price(tmp_path):
    """Either name can solve for the shared price. Both paths must still be live."""
    path = tmp_path / 'shared.py'
    total = scene(path, """
        def total(settings):
            a = settings['a']['price']
            b = settings['b']['price']
            return a + b
    """)['total']
    _ = Source(path).tree
    shared = {'price': 5.}
    settings = {'a': shared, 'b': shared}
    fields = derivatives(total, settings)
    for name, goal in (('a', 12.), ('b', 10.)):
        fields.assign('return', goal, through=name)
        assert fields['return'] == total(settings) == goal
    settings['b'] = settings['b'].copy()
    with pytest.raises(ValueError):
        fields.assign('return', 12., through='a')
    assert total(settings) == 10.
    fields.a = 6.
    assert total(settings) == 11.


@pytest.fixture
def levels():
    # Live input from outside the inspected caller. An inline dictionary can own a source edit.
    return {'left': 2., 'right': 2.}


@pytest.mark.parametrize('record', [False, True])
def test_edit_the_same_formula_from_a_scope_or_a_call(tmp_path, record, levels):
    """Any expression grouping is fine. Both routes must edit only the chosen equal input."""
    if record and not hasattr(sys, 'monitoring'):
        pytest.skip('Recording requires Python 3.12 or newer')
    path = tmp_path / 'two.py'
    result = 'answer' if record else 'derivatives()'
    total = scene(path, f"""
        def total(levels):
            gain = levels['right']
            answer = min(40., max(1., gain * gain * 4. - 1.))
            return {result}
    """)['total']
    _ = Source(path).tree
    fields = derivatives(total, levels) if record else total(levels)
    key = 'return' if record else 'answer'
    assert fields[key] == 15.
    for goal, gain in ((35., 3.), (15., 2.)):
        fields.assign(key, goal, through='gain')
        assert fields[key] == pytest.approx(goal)
        assert levels == {'left': 2., 'right': pytest.approx(gain)}


def test_current_scope_tuple_key(tmp_path):
    """Either spelling of a tuple key can address a live input."""
    path = tmp_path / 'scope.py'
    read = scene(path, """
        def read(levels):
            first = levels['lane', 39]
            second = levels[('lane', 40)]
            return derivatives()
    """)['read']
    _ = Source(path).tree
    levels = {('lane', 39): .5, ('lane', 40): .5}
    fields = read(levels)
    fields.second = .7
    assert levels == {('lane', 39): .5, ('lane', 40): .7}
    fields.first = .6
    assert levels['lane', 39] == .6


def test_tuple_owner_in_the_current_scope(tmp_path):
    """A live nested dictionary may move to a new tuple, but an old path cannot follow it."""
    path = tmp_path / 'scope.py'
    read = scene(path, """
        def read(settings):
            gain = settings['inner'][0]['gain']
            return derivatives()
    """)['read']
    _ = Source(path).tree
    leaf = {'gain': .5}
    settings = {'inner': (leaf,)}
    fields = read(settings)
    fields.gain = .6
    assert leaf['gain'] == .6
    settings['inner'] = (leaf,)
    with pytest.raises(ValueError):
        fields.gain = .7
    assert leaf['gain'] == .6


class _Channel:
    def __init__(self, shared):
        self.shared = shared

    def __call__(self):
        raise AssertionError('Inspecting the path must never call the channel')


@pytest.mark.parametrize('wrap, access', [
    (lambda leaf: {'shared': leaf}, "['shared']"),
    (lambda leaf: [leaf], '[0]'),
    (lambda leaf: (leaf,), '[0]'),
    (_Channel, '.shared'),
])
@pytest.mark.parametrize('share', [False, True])
def test_replaced_intermediate_owner(tmp_path, wrap, access, share):
    """The new parent can retain the leaf or replace it. Only a fresh path can write."""
    path = tmp_path / 'settings.py'
    compute = scene(path, f"""
        def compute(settings):
            gain = settings['inner']{access}['gain']
            return gain * 80.
    """)['compute']
    _ = Source(path).tree
    old = {'gain': .5}
    settings = {'inner': wrap(old)}
    held = derivatives(compute, settings)
    current = old if share else old.copy()
    settings['inner'] = wrap(current)
    with pytest.raises(ValueError):
        held.assign('return', 48., through='gain')
    assert old['gain'] == current['gain'] == .5
    fresh = derivatives(compute, settings)
    for goal, gain in ((48., .6), (40., .5)):
        fresh.assign('return', goal, through='gain')
        assert current['gain'] == pytest.approx(gain)
        if not share:
            assert old['gain'] == .5


@pytest.mark.parametrize('access', ['price', 'cost()'])
@pytest.mark.parametrize('override', [False, True])
def test_replaced_receiver(tmp_path, access, override):
    """A fresh edit may change a shared default or a private override. An old one can do neither."""
    path = tmp_path / 'prices.py'
    app = scene(path, f"""
        class Item:
            price = 5.

            def cost(self):
                return self.price

        def total(settings):
            item = settings['item']
            price = item.{access}
            return price * 4
    """)
    _ = Source(path).tree
    before = path.read_text()
    original, current = app['Item'](), app['Item']()
    if override:
        original.price = current.price = 5.
    settings = {'item': original}
    held = derivatives(app['total'], settings)
    settings['item'] = current
    with pytest.raises(ValueError):
        held.assign('return', 24., through='price')
    flush()
    assert original.price == current.price == app['Item'].price == 5.
    assert path.read_text() == before

    fresh = derivatives(app['total'], settings)
    for goal in (24., 20.):
        fresh.assign('return', goal, through='price')
        assert fresh['return'] == app['total'](settings) == goal
        flush()
        if override:
            assert original.price == app['Item'].price == 5.
            assert path.read_text() == before
        else:
            assert app['Item'].price == run_path(str(path))['Item'].price == goal / 4

    # Change the owner of the same value on the same receiver.
    before = path.read_text()
    if override:
        del current.price
    else:
        current.price = app['Item'].price
    with pytest.raises(ValueError):
        fresh.assign('return', 24., through='price')
    flush()
    assert current.price == app['Item'].price == 5.
    assert path.read_text() == before


@pytest.mark.parametrize('iteration, read', [
    ('key, gain in levels.items()', ''),
    ('pair in levels.items()', 'key, gain = pair'),
    ('i, key in zip(range(len(levels)), levels)', 'gain = levels[key]'),
    ('i, key in zip(range(len(levels)), list(levels))', 'gain = levels[key]'),
    ('i, key in zip(range(len(levels)), reversed(levels))', 'gain = levels[key]'),
    ('i, key in enumerate(levels)', 'gain = levels[key]'),
    ('i, key in rows', 'gain = levels[key]'),
    ('row in zip(range(len(levels)), levels.items())', 'i, (key, gain) = row'),
    ('i, pair in enumerate(levels.items())', 'key, gain = pair'),
    ('pair in pairs', 'key, gain = pair'),
    ('pair in reversed(list(pairs))', 'key, gain = pair'),
    ('key, gain in sorted(levels.items(), key=lambda row: row[0])', ''),
    ('row in enumerate(levels)', 'key, gain = row[1], levels[row[1]]'),
])
def test_drag_follows_the_entry_after_reorder(tmp_path, iteration, read):
    """Any positive drag sensitivity is fine. Key 39 owns both directions."""
    path = tmp_path / 'bars.py'
    bars = scene(path, f"""
        from meltygui import gui, imgui

        @gui(width=720., height=510.)
        def bars(levels):
            draw = imgui.get_window_draw_list()
            pairs = levels.items()
            rows = enumerate(levels)
            for {iteration}:
                {read}
                top = 10. if key == 39 else 80.
                edge = gain * 400.
                draw.add_rect_filled(10., top, edge, top + 30., (.2, .4, .6))
    """)['bars']
    _ = Source(path).tree
    levels = {39: .5, 40: .5}
    host = Host(bars, levels=levels)
    try:
        inspect(host, 'bars', 25., 20.)
        levels[39] = levels.pop(39)
        host.cache.invalidate(levels)
        host.frame()
        x, y = choose(host, host.field('draw_float', 'add_rect_filled', 'edge'), 'gain')
        for dx in (0, 38, 0):
            host.frame((x + dx, y), True)
            host.frame()
            assert levels[40] == .5
            if dx:
                assert levels[39] > .5
            else:
                assert levels[39] == pytest.approx(.5)
        host.frame(down=False)
    finally:
        host.close()


def test_tuple_drag_accepts_its_own_replacement_only(tmp_path):
    """A held edit may lock or cancel after an external replacement. A new press edits again."""
    path = tmp_path / 'channels.py'
    calls = []
    app = scene(path, """
        from meltygui import gui, imgui

        @gui(width=720., height=510.)
        def bars(levels):
            calls.append(1)
            gain = levels['pair'][1]
            edge = 400. * gain
            imgui.get_window_draw_list().add_rect_filled(10., 10., edge, 45., (.2, .5, .8))
    """, calls=calls)['bars']
    _ = Source(path).tree
    levels = {'pair': (.5, .5)}
    host = Host(app, levels=levels)
    try:
        cache = host.cache
        inspect(host, 'bars', 25., 20.)
        host.frame()
        calls.clear()
        cache.invalidate_node(cache.focus.stack[-1].node)
        host.frame()
        expand(host, 'add_rect_filled', 'edge')
        assert not calls
        runs = cache.executor.runs
        host.frame()
        assert cache.executor.runs == runs
        x, y = choose(host, host.field('draw_float', 'add_rect_filled', 'edge'), 'gain')

        def drag(dx):
            host.frame((x + dx, y), True)
            host.frame()
            assert not nodes(cache, 'draw_error')
            assert levels['pair'][0] == .5
            return levels['pair'][1]

        assert drag(0) == .5
        assert drag(26) > .5
        assert drag(0) == pytest.approx(.5)
        twin = levels['pair'] = (*levels['pair'],)
        cache.invalidate(levels)
        for dx in (38, 50, 0):
            assert drag(dx) == pytest.approx(.5)
            assert levels['pair'] is twin
        host.frame(down=False)
        host.frame()
        drag(0)
        assert drag(40) > .5
        assert drag(0) == pytest.approx(.5)
        host.frame(down=False)
    finally:
        host.close()


def test_removal_during_an_active_drag(tmp_path):
    """Either close or disable the popup. Even the removal frame must leave the camera alone."""
    host, data, _, right, node, key = orbited_cloud(tmp_path)
    try:
        px, py, _ = right.points[key]
        inspect(host, 'draw_cloud', px, py, 1)
        x, y = choose(host, host.field('draw_float', 'add_circle_filled', 'x'), 'yaw')
        host.frame((x, y), True)
        host.frame((x + 16, y), True)
        host.frame()
        assert right.points[key][0] > px
        before = right.yaw
        del data[key]
        host.cache.invalidate_node(node)
        host.frame((x + 40, y), True)
        assert right.yaw == before
        host.frame(down=False)
        host.frame()
        assert key not in right.points and right.yaw == before
    finally:
        host.close()


def test_duplicate_from_a_newly_entered_producer(tmp_path):
    """A later use of the same producer slot can close the popup or leave it read-only."""
    path = tmp_path / 'project.py'
    project = scene(path, """
        def project(points, gain):
            for key in (39,):
                points[key] = gain * 400., gain * 50.
    """)['project']
    _ = Source(path).tree
    # The same definition can run via a code object that wasn't observed at the first hit.
    again = run_path(str(path))['project']
    view = tmp_path / 'batches.py'
    app = scene(view, """
        from meltygui import gui, imgui

        @gui(width=710., height=480.)
        def cloud(levels, points: dict, count=1):
            points.clear()
            for name in ('gain',) * count:
                gain = levels[name]
                if points:
                    again(points, gain)
                else:
                    project(points, gain)
                for x, y in sorted(points.values()):
                    imgui.get_window_draw_list().add_circle_filled(x, y, 8., (.5, .3, .4))
    """, project=project, again=again)['cloud']
    _ = Source(view).tree
    levels = {'gain': .5}
    host = Host(app, levels=levels)
    try:
        fields = inspect(host, 'cloud', 200, 25)
        assert fields.gain == .5 and fields._editable('gain')
        host.frame(count=2)
        host.frame()
        assert not host.cache.focus.stack or not popup_fields(host)._editable('gain')
        with pytest.raises(ValueError):
            fields.gain = .7
        assert levels['gain'] == .5
    finally:
        host.close()
