"""An ordinary function and its Inspect controls share the same editable calculation."""
from runpy import run_path

import pytest
from editor_host import Host
from test_derivatives_plan import scene
from test_inspect_identity import choose
from test_inspect_state import orbited_cloud
from test_origin_paths import expand, inspect, nodes, popup_fields

from meltygui import Source, derivatives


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


def test_replaced_parent_with_a_shared_leaf(tmp_path):
    """The new calculation may reuse the leaf. Only the new path can change it."""
    path = tmp_path / 'settings.py'
    compute = scene(path, """
        def compute(settings):
            gain = settings['inner']['shared']['gain']
            return gain * 80.
    """)['compute']
    _ = Source(path).tree
    leaf = {'gain': .5}
    settings = {'inner': {'shared': leaf}}
    held = derivatives(compute, settings)
    settings['inner'] = settings['inner'].copy()
    with pytest.raises(ValueError):
        held.assign('return', 48., through='gain')
    assert leaf['gain'] == .5
    derivatives(compute, settings).assign('return', 48., through='gain')
    assert leaf['gain'] == pytest.approx(.6)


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
        twin = levels['pair'] = tuple(list(levels['pair']))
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
