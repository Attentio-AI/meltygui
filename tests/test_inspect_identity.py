"""A selected drawing keeps its item, its actual caller and its writable input."""
from runpy import run_path

import pytest
from editor_host import Host
from test_derivatives_plan import scene
from test_inspect_state import orbited_cloud
from test_origin_paths import expand, inspect, nodes, popup_fields

from meltygui import Source
from meltygui.core.runtime import dispatch
from meltygui.core.windowing import window_constants as glfw
from meltygui.model import origin_model
from meltygui.model.source_file_model import flush
from meltygui.view.common.value_view import box_row


def dismiss(host):
    host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
    host.frame()


def choose(host, row, label):
    cache = host.cache
    x, y = cache.position(row)
    box, = (n for n in nodes(cache, 'draw_dropdown') if cache.position(n)[1] == y)
    left, top = cache.position(box)
    choices = cache.invocations[box][1]['choices']
    host.click(left + 8, top + 7)
    host.frame()
    left, top = cache.position(cache.focus.stack[-1].node)
    host.click(left + 8, top + (choices.index(label) + .5) * box_row())
    host.frame()
    assert cache.invocations[box][0] == label
    return x + 15, y + 8


@pytest.mark.parametrize('checkpoints', [True, False])
def test_reorder_before_open_and_stale_calculation(tmp_path, monkeypatch, checkpoints):
    """Either a closed popup or a read-only selection is safe after removal."""
    if not checkpoints:
        origin_model._table.cache_clear()
        monkeypatch.setattr(origin_model, '_install_loops', lambda table: None)
    host, data, left, right, node, key = orbited_cloud(tmp_path)
    try:
        cache = host.cache
        x, y, _ = right.points[key]
        cache.inspect_drawing(node, (x, y))
        cache.invalidate_node(node)
        host.frame()
        right.yaw += .35
        cache.invalidate_node(node)
        host.frame()
        assert max(right.points, key=lambda k: right.points[k][2]) != key
        fields = popup_fields(host)
        assert fields.x == pytest.approx(right.points[key][0])
        angle = right.yaw
        del data[key]
        cache.invalidate(data)
        host.frame()
        assert not cache.focus.stack or not popup_fields(host)._editable('x')
        with pytest.raises(ValueError):
            fields._assign('x', x + 32, fields._inputs('x')['yaw'])
        assert (left.yaw, right.yaw) == (.32, angle)
    finally:
        host.close()
        origin_model._table.cache_clear()
    assert not origin_model._active


def test_cloud_pointer_round_trip(tmp_path):
    """Allow any dot key and any sensitivity moving the orbit past a depth swap."""
    host, data, left, right, node, key = orbited_cloud(tmp_path)
    try:
        x, y, _ = right.points[key]
        inspect(host, 'draw_cloud', x, y, 1)
        cache = host.cache
        popup = cache.focus.stack[-1].node
        origin = cache.position(popup)
        row = host.field('draw_float', 'add_circle_filled', 'x')
        hx, hy = choose(host, row, 'yaw')
        for delta in (0, 68, 0, 68):
            host.frame((hx + delta, hy), True)
            host.frame()
            px, py, _ = right.points[key]
            assert popup_fields(host).x == pytest.approx(px, abs=.01)
            assert cache.position(popup) == origin
            assert left.yaw == .32
            if delta:
                assert px > x + 15 and max(right.points, key=lambda k: right.points[k][2]) != key
            else:
                assert px == pytest.approx(x, abs=.01)
        host.frame(down=False)
        dismiss(host)
        assert inspect(host, 'draw_cloud', px, py, 1).x == pytest.approx(px)
        dismiss(host)
        old = inspect(host, 'draw_cloud', x, y, 1)
        assert old.get('x') != px
        dismiss(host)
        inspect(host, 'draw_cloud', px, py, 1)
        row = host.field('draw_float', 'add_circle_filled', 'x')
        hx, hy = cache.position(row)
        angle = right.yaw
        host.frame((hx + 10, hy + 7), True)
        del data[key]
        cache.invalidate_node(node)
        host.frame((hx + 46, hy + 7), True)
        host.frame(down=False)
        host.frame()
        assert right.yaw == angle
    finally:
        host.close()


def test_forwarding_keeps_the_written_call(tmp_path):
    """A change of renderer can change paint, but the same output still owns its gain."""
    path = tmp_path / 'bars.py'
    painted = []
    ns = scene(path, """
        from meltygui import gui, imgui, style
        from contextlib import nullcontext
        def width(gain, depth=1):
            if depth:
                return width(gain=gain, depth=depth - 1)
            return gain * 400.
        def bar(*, gain, top):
            edge = 12. + width(gain)
            painted.append(edge)
            imgui.get_window_draw_list().add_rect_filled(12., top, edge, top + 30., (.7, .2, .1))
        alias = bar
        @gui(width=700., height=480.)
        def bars(levels, styled=False):
            with style(inside={bar: style(radius=1), width: style(radius=2)}) if styled else nullcontext():
                for name, y in (('left', 20.), ('right', 90.)):
                    alias(top=y, gain=levels[name])
    """, painted=painted)
    _ = Source(path).tree
    levels = {'left': .5, 'right': .5}
    host = Host(ns['bars'], levels=levels)
    try:
        inspect(host, 'bars', 20., 100.)

        def exercise(styled=False):
            host.cache.invalidate_node(nodes(host.cache, 'bars')[0])
            host.frame(styled=styled)
            for edge, gain in ((252., .6), (212., .5)):
                fields = popup_fields(host)
                fields._assign('edge', edge, fields._inputs('edge')['gain'])
                host.frame()
                assert levels == {'left': .5, 'right': pytest.approx(gain)}
                assert painted[-2:] == pytest.approx([212., edge])
        exercise()
        exercise(True)
        exercise()
        fields = popup_fields(host)
        shared, = (ref for ref in fields._inputs('edge').values() if ref.value == 400.)
        fields._assign('edge', 252., shared)
        host.frame()
        assert painted[-2:] == pytest.approx([252., 252.])
        assert levels == {'left': .5, 'right': .5}
        dismiss(host)
        with pytest.raises(ValueError):
            fields.gain = .9
    finally:
        host.close()
        flush()


def test_style_preserves_windowless_binding(tmp_path):
    """Either direct discovery or recording can establish the owner without a popup."""
    from meltygui import style

    path = tmp_path / 'meter.py'
    ns = scene(path, """
        def bar(gain):
            edge = gain * 200.
            return derivatives()
        def caller(data):
            return bar(data['lower'])
    """)
    _ = Source(path).tree
    values = {'upper': .5, 'lower': .5}
    with style(inside={ns['bar']: style(radius=1)}):
        ns['caller'](values).gain = .6
    ns['caller'](values).gain = .75
    assert values == {'upper': .5, 'lower': .75}


@pytest.mark.parametrize('target, expression', [
    ('k', 'levels'), ('k', 'levels.keys()'), ('k, _', 'levels.items()'), ('i, k', 'enumerate(levels)'),
    ('k', 'order'), ('i, k', 'enumerate(levels.keys())'),
])
def test_pick_follows_a_dictionary_key_before_binding(tmp_path, target, expression):
    """Iteration order and variable spelling can change. Only the picked gain should move."""
    path = tmp_path / 'keys.py'
    order = [39, 40]
    app = scene(path, f"""
        from meltygui import gui, imgui
        @gui(width=620., height=430.)
        def bars(levels):
            draw = imgui.get_window_draw_list()
            for {target} in {expression}:
                top = 10. if k == 39 else 80.
                gain = levels[k]
                draw.add_rect_filled(10., top, gain * 400., top + 30., (.2, .4, .6))
    """, order=order)['bars']
    _ = Source(path).tree
    levels = {39: .5, 40: .5}
    host = Host(app, levels=levels)
    try:
        cache = host.cache
        node, = nodes(cache, 'bars')
        cache.inspect_drawing(node, (20., 20.))
        cache.invalidate_node(node)
        host.frame()
        levels[39] = levels.pop(39)
        order.reverse()
        cache.invalidate_node(node)
        host.frame()
        popup_fields(host).gain = .74
        host.frame()
        assert levels == {39: .74, 40: .5}
    finally:
        host.close()


def test_later_store_cannot_steal_a_pick(tmp_path):
    """A repeated store can cancel the edit or preserve a provably distinct original."""
    batches = [1]
    path = tmp_path / 'batches.py'
    app = scene(path, """
        from meltygui import gui, imgui
        @gui(width=620., height=430.)
        def bars(levels, points: dict):
            draw = imgui.get_window_draw_list()
            for batch in batches:
                for name in levels[batch]:
                    gain = levels[batch][name]
                    points[name] = gain * 400., 10. + batch * 50.
                for edge, top in sorted(points.values()):
                    draw.add_rect_filled(10., top, edge, top + 30., (.2, .4, .6))
    """, batches=batches)['bars']
    _ = Source(path).tree
    levels = [{'right': .48}, {'right': .61}]
    host = Host(app, levels=levels)
    try:
        fields = inspect(host, 'bars', 30., 70.)
        assert fields.gain == .61
        batches.insert(0, 0)
        host.cache.invalidate(levels)
        host.frame()
        if host.cache.focus.stack and popup_fields(host)._editable('gain'):
            popup_fields(host).gain = .82
            host.frame()
            assert levels[1]['right'] == .82
        assert levels[0]['right'] == .48
    finally:
        host.close()


def test_replacing_the_owner_of_an_open_row_stops_its_drag(tmp_path):
    """A blocked edit can lock or cancel. A fresh gesture can edit the new owner."""
    runs = []
    path = tmp_path / 'settings.py'
    app = scene(path, """
        from meltygui import gui, imgui
        @gui(width=760., height=555.)
        def bars(settings):
            runs.append(1)
            edge = settings['gain'] * 400.
            imgui.get_window_draw_list().add_rect_filled(10., 10., edge, 40., (.2, .4, .6))
    """, runs=runs)['bars']
    _ = Source(path).tree
    old, new = {'gain': .5}, {'gain': .5}
    host = Host(app, settings=old)
    try:
        cache = host.cache
        inspect(host, 'bars', 25, 20)
        x, y = cache.position(host.field('branch', 'add_rect_filled'))
        host.click(x + 6, y + 7)
        host.frame()
        expand(host, 'bars')
        runs.clear()
        cache.invalidate_node(cache.focus.stack[-1].node)
        host.frame()
        expand(host, 'bars', 'parameters')
        expand(host, 'bars', 'parameters', 'settings')
        assert not runs
        row = 'draw_float', 'bars', 'parameters', 'settings', 'gain'
        x, y = cache.position(host.field(*row))
        host.frame((x + 12, y + 8), True)
        host.frame((x + 27, y + 8), True)
        host.frame()
        previous = old['gain']
        assert previous > .5
        host.frame((x + 50, y + 8), True, settings=new)
        host.frame((x + 65, y + 8), True)
        host.frame(down=False)
        host.frame()
        assert (old['gain'], new['gain']) == (previous, .5)
        x, y = cache.position(host.field(*row))
        for dx in (0, 38, 0):
            host.frame((x + 12 + dx, y + 8), True)
            host.frame()
            assert old['gain'] == previous
            if dx:
                assert new['gain'] > .5
            else:
                assert new['gain'] == pytest.approx(.5)
        host.frame(down=False)
    finally:
        host.close()


def test_custom_inspector_can_write_on_first_drag(tmp_path):
    """Reading a value at press is enough. A custom renderer can use any sensitivity."""
    import meltygui
    from meltygui.rust import draw_float

    @meltygui.gui
    def custom(input_value):
        changed, gain = draw_float(input_value.gain)
        if changed:
            input_value.gain = gain

    path = tmp_path / 'direct.py'
    app = scene(path, """
        from meltygui import gui, imgui
        @gui(width=620., height=430.)
        def bars(settings):
            gain = settings['gain']
            imgui.get_window_draw_list().add_rect_filled(10., 10., gain * 400., 40., (.2, .4, .6))
    """)['bars']
    _ = Source(path).tree
    data = {'gain': .5}
    host = Host(app, settings=data)
    try:
        meltygui.inspect_gui(custom)
        inspect(host, 'bars', 25, 20)
        node, = nodes(host.cache, 'draw_float')
        x, y = host.cache.position(node)
        for dx in (0, 38, 0):
            host.frame((x + 12 + dx, y + 8), True)
            host.frame()
            if dx:
                assert data['gain'] > .5
            else:
                assert data['gain'] == pytest.approx(.5)
        host.frame(down=False)
    finally:
        meltygui.inspect_gui(None)
        host.close()


def test_late_duplicate_withholds_the_edit(tmp_path):
    """A duplicate can close the inspector or leave it unable to apply its pending edit."""
    import meltygui

    keys = ['right', 'left']
    ns = scene(tmp_path / 'dup.py', """
        from meltygui import gui, imgui
        @gui(width=600., height=400.)
        def bars(levels):
            for i, key in enumerate(keys):
                top = 10. + i * 50.
                gain = levels[key]
                imgui.get_window_draw_list().add_rect_filled(10., top, gain * 200., top + 30., (.7, .2, .1))
    """, keys=keys)
    levels = {'left': .5, 'right': .5}
    host = Host(ns['bars'], levels=levels)
    try:
        held = inspect(host, 'bars', 20, 25)
        keys.append('right')

        @meltygui.gui
        def custom(input_value):
            input_value.gain = .9

        meltygui.inspect_gui(custom)
        host.cache.invalidate_node(nodes(host.cache, 'bars')[0])
        host.frame()
        assert levels == {'left': .5, 'right': .5}
        with pytest.raises(ValueError):
            held.gain = .9
    finally:
        meltygui.inspect_gui(None)
        host.close()


@pytest.mark.parametrize('change', ['move', 'duplicate', 'redirect', 'pending'])
def test_source_call_follows_only_a_unique_revision(tmp_path, change, monkeypatch):
    """A stale calculation may be refused or left unavailable after an ambiguous edit."""
    path = tmp_path / 'move.py'
    ns = scene(path, """
        from meltygui import gui, imgui
        def bar(gain):
            edge = 12. + gain * 400.
            imgui.get_window_draw_list().add_rect_filled(12., 20., edge, 45., (.2, .1, .8))
        @gui(width=710., height=500.)
        def view(levels):
            unused = 5.
            bar(levels['right'])
    """)
    doc = Source(path).file
    _ = doc.tree
    levels = {'left': .5, 'right': .5}
    host = Host(ns['view'], levels=levels)
    try:
        held = inspect(host, 'view', 25, 30)
        popup = host.cache.focus.stack[-1].node
        shared, = (v for v in held._inputs('edge').values() if v.value == 400.)
        held._assign('edge', 218.75, shared)
        host.frame()
        assert popup_fields(host).edge == pytest.approx(218.75)
        call = "    bar(levels['right'])"
        after = doc.text.replace('    unused = 5.\n', '') + '    unused = 5.\n'
        if change == 'duplicate':
            after = after.replace(call, call + '\n' + call)
        if change == 'redirect':
            after = after.replace(call, "    bar(levels['left'])")
        doc.text = after
        flush()
        doc.tree.tree.read()
        updated = run_path(str(path))
        dispatch.recode(ns['view'].__gui_definition__[0], updated['view'].__gui_definition__[0].__code__)
        dispatch.recode(ns['bar'], updated['bar'].__code__)
        if change == 'pending':
            from meltygui.model.source_binding_model import _sites

            def pending():
                raise LookupError('Waiting for the edited source')

            with monkeypatch.context() as patch:
                patch.setattr(_sites(doc), 'refresh', pending)
                host.cache.invalidate_node(nodes(host.cache, 'view')[0])
                host.frame()
                assert not popup_fields(host)._editable('edge')
        host.cache.invalidate_node(nodes(host.cache, 'view')[0])
        host.frame()
        if change in ('move', 'pending'):
            assert host.cache.focus.stack[-1].node == popup
            current = popup_fields(host)
            current._assign('edge', 260.1, current._inputs('edge')['gain'])
            assert levels == {'left': .5, 'right': pytest.approx(.6)}
        else:
            assert not host.cache.focus.stack or not popup_fields(host)._editable('edge')
            with pytest.raises(ValueError):
                held.gain = .9
            assert levels == {'left': .5, 'right': .5}
    finally:
        host.close()


@pytest.mark.parametrize('tuple_input', [False, True])
def test_missing_held_input_cannot_change_an_equal_sibling(tmp_path, tuple_input):
    """A new gesture may edit either branch that the view currently uses."""
    path = tmp_path / 'branch.py'
    ns = scene(path, """
        from meltygui import gui, imgui
        @gui(width=720., height=510.)
        def bars(levels, flip=False):
            if tuple_input:
                gain = levels['pair'][0] if flip else levels['pair'][1]
            else:
                gain = levels['left'] if flip else levels['right']
            edge = 10. + 400. * gain
            imgui.get_window_draw_list().add_rect_filled(10., 10., edge, 40., (.7, .2, .1))
    """, tuple_input=tuple_input)
    _ = Source(path).tree
    levels = {'pair': (.5, .5)} if tuple_input else {'left': .5, 'right': .5}
    original = levels.copy()
    host = Host(ns['bars'], levels=levels)
    try:
        held = inspect(host, 'bars', 15., 20.)
        row = host.field('draw_float', 'add_rect_filled', 'edge')
        x, y = choose(host, row, 'gain')
        host.frame((x, y), True)
        host.frame((x + 28, y), True, flip=True)
        host.frame((x + 52, y), True)
        host.frame(down=False)
        assert levels == original
        with pytest.raises(ValueError):
            held._assign('edge', 252., held._inputs('edge')['gain'])
        fresh = popup_fields(host)
        fresh._assign('edge', 250., fresh._inputs('edge')['gain'])
        pair = levels['pair'] if tuple_input else (levels['left'], levels['right'])
        assert pair == pytest.approx((.6, .5))
    finally:
        host.close()


@pytest.mark.parametrize('checkpoints', [True, False])
def test_sort_through_helper_uses_tuple_key(tmp_path, monkeypatch, checkpoints):
    """Drawing order is free. The selected key must still supply both coordinates."""
    if not checkpoints:
        origin_model._table.cache_clear()
        monkeypatch.setattr(origin_model, '_install_loops', lambda table: None)
    path = tmp_path / 'sort.py'
    ns = scene(path, """
        from meltygui import gui, imgui
        def dot(x, y, depth):
            imgui.get_window_draw_list().add_circle_filled(x, y, 7., (.4, .6, depth))
        @gui(width=620., height=380.)
        def cloud(data, points: dict):
            for name, (u, v, z) in data.items():
                points[name] = 10.*u, 10.*v, 1.*z
            for a, b, c in sorted(points.values(), key=lambda p: p[2]):
                dot(a, b, c)
    """)
    _ = Source(path).tree
    key = ('set', 2)
    data = {('set', '2'): (5., 5., .1), key: (9., 5., .8)}
    host = Host(ns['cloud'], data=data)
    try:
        assert inspect(host, 'cloud', 90., 50.).x == 90.
        for x, depth in [(11., .02), (9., .8)]:
            data[key] = x, 5., depth
            host.cache.invalidate(data)
            host.frame()
            assert popup_fields(host).x == 10.*x
    finally:
        host.close()
        origin_model._table.cache_clear()


def test_layers_keep_separate_owners_when_the_order_inverts(tmp_path):
    """Either layer may be presented first. Each edits its original owner."""
    keys = ['back', 'front']
    ns = scene(tmp_path / 'layers.py', """
        from meltygui import gui, imgui
        @gui(width=600., height=460.)
        def bars(levels):
            for key in keys:
                gain = levels[key]
                edge = 400. * gain
                imgui.get_window_draw_list().add_rect_filled(5., 5., edge, 55., (.7, .2, .1))
    """, keys=keys)
    levels = {'front': .5, 'back': .5}
    host = Host(ns['bars'], levels=levels)
    try:
        inspect(host, 'bars', 50, 25)
        keys.reverse()
        host.cache.invalidate(levels)
        host.frame()
        fields = popup_fields(host)
        back = fields.stack['behind']['add_rect_filled']
        back._assign('edge', 240., back._inputs('edge')['gain'])
        assert levels == {'front': .5, 'back': pytest.approx(.6)}
        fields.gain = .7
        assert levels == {'front': .7, 'back': pytest.approx(.6)}
        host.frame()
        keys.remove('back')
        host.cache.invalidate(levels)
        host.frame()
        assert 'behind' not in popup_fields(host).stack
        with pytest.raises(ValueError):
            back.edge = 280.
    finally:
        host.close()


def test_replacement_binds_its_real_operands(tmp_path):
    """Any emitted shape is valid if its real calculation handles the write."""
    path = tmp_path / 'swap.py'
    ns = scene(path, """
        from meltygui import gui, imgui, style
        def transform(gain):
            return gain * 100.
        def replacement(*, gain):
            return gain * 400.
        @gui(width=650., height=450.)
        def app(levels):
            with style(inside={transform: style(view=replacement)}):
                edge = 12. + transform(gain=levels['right'])
                imgui.get_window_draw_list().add_rect_filled(12., 20., edge, 40., (.7, .2, .1))
    """)
    _ = Source(path).tree
    levels = {'left': .5, 'right': .5}
    host = Host(ns['app'], levels=levels)
    try:
        fields = inspect(host, 'app', 20, 30)
        assert fields.edge == 212.
        gain, = (item for item in fields._inputs('edge').values() if item.value == .5)
        fields._assign('edge', 252., gain)
        assert levels == {'left': .5, 'right': pytest.approx(.6)}
    finally:
        host.close()


def test_pick_after_text_gets_ahead_of_python(tmp_path):
    """The live values can remain visible or the pick can end. No error window or stale literal edit."""
    path = tmp_path / 'shorter.py'
    ns = scene(path, """
        from meltygui import gui, imgui
        @gui(width=580., height=400.)
        def panel():
            ink = imgui.get_window_draw_list()
            ink.add_rect_filled(0., 0., 120., 30., (.2, .3, .4))
    """)
    doc = Source(path).file
    _ = doc.tree
    host = Host(ns['panel'])
    try:
        doc.text = doc.text[:doc.text.index('    ink')] + '    pass\n'
        doc.tree.tree.read()
        cache = host.cache
        node, = nodes(cache, 'panel')
        cache.inspect_drawing(node, (32., 15.))
        cache.invalidate_node(node)
        for _ in range(2):
            host.frame()
            assert not nodes(cache, 'draw_error')
        if cache.focus.stack:
            fields = popup_fields(host)
            assert 'lower_right_x' not in fields or not fields._editable('lower_right_x')
    finally:
        host.close()


def test_reloaded_helper_keeps_an_unchanged_caller(tmp_path):
    """Other changes outside the caller are fine. Use the new multiplier when solving."""
    path = tmp_path / 'reload.py'
    ns = scene(path, """
        from meltygui import gui, imgui
        def bar(gain):
            x = 400. * gain
            imgui.get_window_draw_list().add_rect_filled(0., 0., x, 50., (.4, .7, .3))
        @gui(width=650., height=420.)
        def app(levels):
            bar(levels['right'])
    """)
    file = Source(path).file
    _ = file.tree
    levels = {'left': .5, 'right': .5}
    host = Host(ns['app'], levels=levels)
    try:
        inspect(host, 'app', 20., 20.)
        file.text = file.text.replace('400.', '500.')
        flush()
        file.tree.tree.read()
        dispatch.recode(ns['bar'], run_path(str(path))['bar'].__code__)
        host.cache.invalidate(levels)
        host.frame()
        current = popup_fields(host)
        assert current.x == 250.
        current._assign('x', 300., current._inputs('x')['gain'])
        assert levels == {'left': .5, 'right': pytest.approx(.6)}
    finally:
        host.close()


def test_retargeted_view_argument_stops_the_old_calculation(tmp_path):
    """A different instance can be inspected again even if the original popup closes."""
    path = tmp_path / 'outer.py'
    ns = scene(path, """
        from meltygui import gui, imgui
        @gui(width=280., height=150.)
        def meter(gain):
            edge = gain * 300.
            imgui.get_window_draw_list().add_rect_filled(10., 20., edge, 50., (.7, .2, .1))
        @gui(width=650., height=450.)
        def app(levels):
            meter(levels['right'])
    """)
    doc = Source(path).file
    _ = doc.tree
    levels = {'left': .5, 'right': .5}
    host = Host(ns['app'], levels=levels)
    try:
        held = inspect(host, 'meter', 20, 30)
        doc.text = doc.text.replace("levels['right']", "levels['left']")
        flush()
        doc.tree.tree.read()
        updated = run_path(str(path))
        dispatch.recode(ns['app'].__gui_definition__[0], updated['app'].__gui_definition__[0].__code__)
        host.cache.invalidate(levels)
        host.frame()
        assert not host.cache.focus.stack or not popup_fields(host)._editable('edge')
        with pytest.raises(ValueError):
            held.gain = .9
        assert levels == {'left': .5, 'right': .5}
    finally:
        host.close()


def test_anonymous_reorder_and_hook_lifetime(tmp_path):
    """Unkeyed objects can lose selection on reorder. They cannot inherit another object's edit."""
    path = tmp_path / 'rows.py'
    runs = []
    ns = scene(path, """
        from meltygui import gui, imgui
        @gui(width=680., height=430.)
        def bars(rows):
            runs.append(True)
            for row in rows:
                top, gain = row['top'], row['gain']
                imgui.get_window_draw_list().add_rect_filled(10., top, gain * 200., top + 30., (.7, .2, .1))
    """, runs=runs)
    _ = Source(path).tree
    rows = [{'top': 10., 'gain': .5}, {'top': 90., 'gain': .5}]
    host = Host(ns['bars'], rows=rows)
    try:
        held = inspect(host, 'bars', 30, 110)
        host.frame()
        runs.clear()
        host.frame()
        assert not runs
        rows.reverse()
        host.cache.invalidate(rows)
        host.frame()
        assert len(runs) == 1
        with pytest.raises(ValueError):
            held.gain = .8
        assert all(r['gain'] == .5 for r in rows)
    finally:
        host.close()
    assert not origin_model._active


def test_unavailable_trace_never_adopts_the_sorted_ordinal(tmp_path):
    """A closed popup or an unavailable calculation is safe without a key witness."""
    import sys

    host, _, left, right, node, key = orbited_cloud(tmp_path)
    reserved = []
    try:
        monitor = sys.monitoring
        for tool in (3, 4):
            if monitor.get_tool(tool) is None:
                monitor.use_tool_id(tool, 'identity test')
                reserved.append(tool)
        host.cache.inspect_drawing(node, right.points[key][:2])
        host.cache.invalidate_node(node)
        host.frame()
        right.yaw += .35
        host.cache.invalidate_node(node)
        host.frame()
        if host.cache.focus.stack:
            fields = popup_fields(host)
            assert 'x' not in fields or not fields._editable('x')
        assert left.yaw == .32
    finally:
        for tool in reserved:
            monitor.free_tool_id(tool)
        host.close()
    assert not origin_model._active


def test_interrupted_drawing_drops_its_pending_selection(tmp_path):
    """Either close or refuse writes after an interrupted verification pass."""
    host, _, left, right, _, key = orbited_cloud(tmp_path)
    try:
        held = inspect(host, 'draw_cloud', *right.points[key][:2], 1)
        before = right.yaw

        def interrupted():
            raise RuntimeError('drawing interrupted')

        with pytest.raises(RuntimeError, match='drawing interrupted'):
            host.top_inspection.run(interrupted)
        with pytest.raises(ValueError):
            held._assign('x', held.x + 30., held._inputs('x')['yaw'])
        assert (left.yaw, right.yaw) == (.32, before)
        assert not origin_model._active and origin_model._slot is None
    finally:
        host.close()
