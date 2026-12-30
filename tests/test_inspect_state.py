"""Live Inspect inputs keep the selected invocation's owner."""
import shutil
from runpy import run_path

import pytest
from editor_host import Host
from test_derivatives_plan import scene
from test_origin_paths import EXAMPLES, inspect, nodes

from meltygui import Source
from meltygui.model.source_file_model import flush


def orbited_cloud(tmp_path):
    path = shutil.copyfile(EXAMPLES / 'point_pair.py', tmp_path / 'pair.py')
    ns = run_path(str(path))
    _ = Source(path).tree
    data = ns['helix'](0)
    host = Host(ns['draw_pair'], before=data, after=data, left=0., top=0., width=780., height=390.)
    host.frame()
    cache = host.cache
    left, right = nodes(cache, 'draw_cloud')
    state = cache.states[right]
    x, y = cache.position(right)
    host.frame((x + 150, y + 140), True)
    host.frame((x + 174, y + 140), True)
    host.frame(down=False)
    key = max(state.points, key=lambda k: state.points[k][2])
    return host, data, cache.states[left], state, right, key


def test_orbited_cloud_edit_and_reset(tmp_path):
    path = tmp_path / 'pair.py'
    before = (EXAMPLES / 'point_pair.py').read_text()
    host, _, a, b, _, key = orbited_cloud(tmp_path)
    try:
        assert b.yaw != a.yaw == .32
        px, py, _ = b.points[key]
        fields = inspect(host, 'draw_cloud', px, py, 1)
        assert fields.yaw == b.yaw and fields.defaults.yaw == .32
        assert fields.points is b.points and 'nearest' in fields
        target = fields.x + 1.
        fields._assign('x', target, fields._inputs('x')['yaw'])
        assert fields.x == pytest.approx(target)
        fields.yaw = .72
        host.frame()
        assert b.yaw == .72 and a.yaw == .32
        del fields['yaw']
        host.frame()
        assert a.yaw == b.yaw == .32
        flush()
        assert path.read_text() == before
    finally:
        host.close()


@pytest.mark.parametrize('cached, floating', [(True, False), (True, True), (False, False)])
def test_local_override_and_equal_caller(tmp_path, cached, floating):
    frames = []
    path = tmp_path / 'local.py'
    root = scene(path, """
        from meltygui import gui

        @gui(use_cache=cached, no_save=('gain',))
        def meter(gain=.5, other=None, draw_state=None):
            width = gain * 400
            frames.append((draw_state, derivatives()))

        @gui(width=480, height=300)
        def root(supplied=False):
            if supplied:
                meter(gain=.6, melty_window=floating)
            else:
                meter(melty_window=floating)
    """, cached=cached, floating=floating, frames=frames)['root']
    before = path.read_text()
    _ = Source(path).tree
    host = Host(root)
    try:
        state, fields = frames[-1]
        assert fields.gain == .5 and fields.other is None
        assert fields.metadata('gain').owner == 'source'
        assert fields.metadata('gain').usage == 'unknown'
        assert fields.metadata('gain', result='width').usage == 'used'
        assert fields.metadata('other', result='width').usage == 'unused'
        fields.local.gain = .6
        host.frame()
        state, fields = frames[-1]
        assert fields.gain == .6 and fields.defaults.gain == .5
        assert fields.metadata('gain').owner == 'local'
        assert fields.defaults.metadata('gain').owner == 'source'
        assert fields.metadata('width').owner == 'calculation'
        assert 'gain' not in state.save_state()[2]
        host.frame(supplied=True)
        fields = frames[-1][1]
        assert fields.gain == fields.local.gain == .6
        fields.local.gain = .7
        assert fields.gain == .6
        host.frame(supplied=False)
        fields = frames[-1][1]
        assert fields.gain == .7
        fields.width = 320.
        host.frame()
        assert frames[-1][1].gain == pytest.approx(.8)
        del frames[-1][1]['gain']
        host.frame()
        assert frames[-1][1].gain == .5
        flush()
        assert path.read_text() == before
    finally:
        host.close()


def test_typed_state_and_draw_state_share_inputs(tmp_path):
    path = tmp_path / 'state.py'
    app = scene(path, """
        from meltygui import gui, imgui

        class Settings:
            def __init__(self):
                self.gain = 12.
                self.palette = [{'rgb': (.1, .2, .3)}]
                self.loop = self

        @gui(width=540, height=350)
        def app(settings: Settings, amount: float, draw_state=None, unused='quiet', hidden=False):
            if not hasattr(draw_state, 'offset'):
                draw_state.offset = 4.
            width = settings.gain + draw_state.offset + amount + draw_state.amount
            imgui.get_window_draw_list().add_rect_filled(0., 0., width, 50., (.2, .4, .6))
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'app', 10, 20)
        node, = nodes(host.cache, 'app')
        state = host.cache.states[node]
        assert fields.unused == 'quiet' and fields.hidden is False
        assert fields.metadata('unused').usage == fields.metadata('hidden').usage == 'unused'
        assert fields.metadata('amount').usage == fields.local.metadata('amount').usage == 'used'
        assert fields.metadata('settings').usage == fields.metadata('settings', 'gain').usage == 'used'
        assert fields.metadata('settings', 'palette').usage == 'unused'
        assert fields.metadata('settings.gain').owner == 'runtime'
        assert fields.metadata('draw_state.offset').affects == ('lower_right_x',)
        assert fields.settings is state.settings
        assert fields['draw_state.offset'] == 4.
        fields['settings.gain'] = 25.
        fields.amount = 5.
        assert state.settings.gain == 25. and fields.width == 39.
        fields['draw_state.offset'] = 7.
        assert state.offset == 7. and fields.width == 42.
        assert fields._fields['width']._order.count(fields._fields['amount']) == 1
        host.frame()
        runs = host.cache.executor.runs
        host.frame()
        assert host.cache.executor.runs == runs
    finally:
        host.close()


def test_supplied_primary_returns_edit_and_caller_wins(tmp_path):
    path = tmp_path / 'primary.py'
    app = scene(path, """
        from meltygui import gui
        @gui(width=320, height=180)
        def app(input_value: float):
            fields = derivatives()
            if input_value == 3.:
                fields.input_value = 7.
    """)['app']
    _ = Source(path).tree
    host = Host(app, input_value=3.)
    try:
        assert host.result == (True, 7.)
        host.frame()
        assert host.arguments['input_value'] == 7.
    finally:
        host.close()


def test_local_layer_after_initial_and_saved_restore(tmp_path):
    from meltygui.core.conversion.load_save_v2 import dumps, loads
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.app_session import AppSession, prune

    path = tmp_path / 'persist.py'
    session = AppSession()
    seen = []
    names = scene(path, """
        def meter(gain=.5, scratch=0., draw_state=None):
            seen.append((draw_state, derivatives()))
    """, seen=seen)
    _ = Source(path).tree
    before = path.read_text()
    cache = RetainedGui(graphics=False, state_registry=session.draw_state_registry)
    meter = cache.gui(no_save=('scratch',))(names['meter'])
    with cache.frame():
        meter(initial={'gain': .5})
    state, fields = seen[-1]
    fields.gain = .7
    fields.local.scratch = 9.
    assert state.gain == .7 and state.scratch == 9.
    cache.close()
    session = loads(dumps(session), run_on_load=False)
    prune(session)
    cache = RetainedGui(graphics=False, state_registry=session.draw_state_registry)
    meter = cache.gui(no_save=('scratch',))(names['meter'])
    try:
        with cache.frame():
            meter(initial={'gain': .3})
        state, fields = seen[-1]
        assert fields.gain == .7 and fields.scratch == 0.
        del fields['gain']
        with cache.frame():
            meter(initial={'gain': .3})
        assert seen[-1][1] is not fields and seen[-1][1].gain == .5
        flush()
        assert path.read_text() == before
    finally:
        cache.close()


def test_held_nested_rows_and_cycles(tmp_path):
    from meltygui.model.inspect_state_model import display
    from meltygui.view.common.dict_view import Rows

    frames = []
    app = scene(tmp_path / 'objects.py', """
        from meltygui import gui
        class State:
            def __init__(self):
                self.options = [{'text': 'abc', 'xy': (5., 2.)}]
                self.link = self

        @gui(width=440, height=220)
        def app(state: State, draw_state=None):
            frames.append((draw_state, derivatives()))
    """, frames=frames)['app']
    host = Host(app)
    try:
        state, fields = frames[-1]
        rows = Rows(fields, 8, [])
        assert rows.count < 80
        obj = display(fields, 'state')
        first = obj['options'][0]
        first['text'] = 'changed'
        first['xy'] = (2., 4.)
        assert state.state.options == [{'text': 'changed', 'xy': (2., 4.)}]
        host.frame()
        assert len(frames) == 2
        state.state = type(state.state)()
        with pytest.raises(ValueError):
            first['text'] = 'stale'
        assert state.state.options[0]['text'] == 'abc'
    finally:
        host.close()


def test_replacing_a_held_inspect_branch(tmp_path):
    """A new point may reuse any untouched fields. A stale handle cannot overwrite it."""
    from meltygui.model.inspect_state_model import display

    frames = []
    app = scene(tmp_path / 'records.py', """
        from collections import namedtuple
        from dataclasses import dataclass
        from meltygui import gui

        Point = namedtuple('Point', 'x y')

        @dataclass(frozen=True)
        class Camera:
            position: Point = Point(3, 4)

        @gui(width=320, height=180)
        def app(camera: Camera, draw_state=None):
            frames.append((draw_state, derivatives()))
    """, frames=frames)['app']
    host = Host(app)
    try:
        state, fields = frames[-1]
        stale = display(fields, 'camera')['position']
        point = display(fields, 'camera')['position']
        point['x'] = 8
        point['y'] = 9
        host.frame()
        assert state.camera.position == (8, 9) and len(frames) == 2
        with pytest.raises(ValueError):
            stale['y'] = 10
        assert state.camera.position == (8, 9)

        # A session leaves None for a typed value it could not save.
        state.camera = None
        host.cache.invalidate_node(next(iter(host.cache.root_ids)))
        host.frame()
        restored = frames[-1][1]
        assert restored.camera is state.camera and state.camera is not None
        display(restored, 'camera')['position']['x'] = 5
        assert state.camera.position.x == 5
    finally:
        host.close()


def test_recursive_instances_and_selected_inverse_input(tmp_path):
    frames = []
    path = tmp_path / 'recursive.py'
    app = scene(path, """
        from meltygui import gui
        @gui(width=370, height=180)
        def view(depth_left=1, gain=.5):
            if depth_left:
                view(0, key='child', initial={'gain': .75})
            frames.append(derivatives())
    """, frames=frames)['view']
    before = path.read_text()
    _ = Source(path).tree
    host = Host(app)
    try:
        inner, outer = frames
        assert inner.gain == .75 and outer.gain == .5
        inner.gain = .625
        host.frame()
        assert frames[-2].gain == .625 and frames[-1].gain == .5
        flush()
        assert path.read_text() == before
    finally:
        host.close()


def test_default_edited_from_inside_inspect_updates_unmasked_siblings(tmp_path):
    """Both shared callers follow the default, regardless of declaration order."""
    import meltygui
    from meltygui.rust import draw_inspect

    seen = {}
    path = tmp_path / 'siblings.py'
    app = scene(path, """
        from meltygui import gui, imgui
        @gui(width=140., height=140.)
        def bar(label, gain=.5):
            edge = gain * 120.
            seen[label] = edge
            imgui.get_window_draw_list().add_rect_filled(0., 0., edge, 45., (.2, .5, .8))

        @gui(width=640.,height=250.)
        def app():
            bar('first', key=1)
            bar('second', key=2, left=150.)
            bar('local', key=3, left=300., initial={'gain': .75})
            bar('caller', key=4, left=450., gain=.5)
    """, seen=seen)['app']
    _ = Source(path).tree

    @meltygui.gui
    def custom(input_value):
        if input_value.gain == .5:
            input_value.gain = .625
        return draw_inspect(input_value)

    meltygui.inspect_gui(custom)
    host = Host(app)
    try:
        inspect(host, 'bar', 23, 15)
        host.frame()
        assert seen == {'first': 75., 'second': 75., 'local': 90., 'caller': 60.}
    finally:
        host.close()
        meltygui.inspect_gui(None)
        flush()


def test_decorator_and_masked_default_have_different_destinations(tmp_path):
    frames = []
    path = tmp_path / 'layers.py'
    app = scene(path, """
        from meltygui import gui
        @gui(width=460., height=220., gain=4.)
        def app(gain=4., width=0.):
            frames.append(derivatives())
    """, frames=frames)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = frames[-1]
        assert fields.gain == fields.defaults.gain == 4.
        fields.gain = 5.
        fields.defaults.gain = 6.
        host.frame()
        assert frames[-1].gain == 5. and frames[-1].defaults.gain == 6.
        assert app.__wrapped__.__defaults__[0] == 6.
        flush()
        text = path.read_text()
        assert 'height=220., gain=5.0)' in text and 'app(gain=6.0,' in text
    finally:
        host.close()


def test_empty_and_retired_inputs(tmp_path):
    seen = []
    path = tmp_path / 'optional.py'
    root = scene(path, """
        from meltygui import gui
        @gui
        def body(amount: float | None = None):
            seen.append(derivatives())
        @gui
        def root(visible=True):
            if visible:
                body()
    """, seen=seen)['root']
    _ = Source(path).tree
    host = Host(root, width=540, height=300)
    try:
        fields = seen[-1]
        assert fields.amount is None
        fields.local.amount = 2.
        host.frame()
        assert seen[-1].amount == 2.
        host.frame(visible=False)
        with pytest.raises(ValueError):
            fields.local.amount = 4.
    finally:
        host.close()


def test_live_list_input_keeps_alias_and_invalidates(tmp_path):
    seen = []
    path = tmp_path / 'list.py'
    app = scene(path, """
        from meltygui import gui, imgui
        @gui(width=520, height=260)
        def app(items):
            total = items[1] + items[1]
            seen.append(total)
            imgui.get_window_draw_list().add_rect_filled(0., 0., total, 60., (.2, .7, .8))
    """, seen=seen)['app']
    value = [40., 40.]
    host = Host(app, items=value)
    try:
        fields = inspect(host, 'app', 21, 22)
        fields.total = 100.
        host.frame()
        assert value == [40., 50.] and seen[-1] == 100.
    finally:
        host.close()


@pytest.mark.parametrize('popup', [False, True])
def test_runtime_collection_calculation_and_event_context(tmp_path, popup):
    from meltygui.model.live_dict_model import LiveDict

    frames = []
    path = tmp_path / 'live.py'
    app = scene(path, """
        from meltygui import gui, imgui

        @gui(width=400, height=320)
        def app(model, event=None, canvas=None):
            size = model['settings']['size'] * 2.
            if_popup = derivatives()
            frames.append(if_popup)
            imgui.get_window_draw_list().add_rect_filled(0., 0., size, 60., (.2, .5, .8))
    """, frames=frames)['app']
    _ = Source(path).tree
    model = LiveDict({'settings': {'size': 30.}})
    host = Host(app, model=model)
    try:
        fields = inspect(host, 'app', 30, 20) if popup else frames[-1]
        assert fields.size == 60.
        assert fields.context.canvas.width == 400.
        assert 'x' in fields.context.event
        fields['model["settings"]["size"]'] = 42.
        assert model['settings']['size'] == 42. and fields.size == 84.
        if popup:
            assert fields.metadata('model', 'settings', 'size').usage == 'used'
            assert fields.metadata('model', 'settings').usage == 'used'
        host.frame()
        assert frames[-1].size == 84.
    finally:
        host.close()


def test_extras_from_another_view_edit_the_producer(tmp_path):
    frames = []
    path = tmp_path / 'extras.py'
    app = scene(path, """
        from meltygui import gui

        @gui(height=80)
        def producer(gain=.5):
            values.append(gain)

        @gui(height=90)
        def consumer(link):
            width = link.gain * 100.
            frames.append(derivatives())

        @gui(width=430, height=300)
        def app():
            _, _, link = producer(initial={'gain': .7}, return_extras=True)
            consumer(link)
    """, frames=frames, values=[])['app']
    before = path.read_text()
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = frames[-1]
        assert fields['link.gain'] == .7 and fields.width == 70.
        fields['link.gain'] = .9
        host.frame()
        owner = host.cache.states[nodes(host.cache, 'producer')[0]]
        assert owner.gain == .9 and fields.width == 90.
        flush()
        assert path.read_text() == before
    finally:
        host.close()


@pytest.mark.parametrize('lower', [False, True])
def test_usage_belongs_to_the_selected_call(tmp_path, lower):
    path = tmp_path / 'bars.py'
    app = scene(path, """
        from meltygui import gui, imgui

        def rect(draw, y, end):
            draw.add_rect_filled(0., y, end, y + 50., (.2, .5, .8))

        @gui(width=440, height=300)
        def app(upper=80., lower=80., show=True, limit=160., threshold=1., spare=80., metadata='test'):
            draw = imgui.get_window_draw_list()
            end = min(upper, limit)
            if show:
                rect(draw, 0., end)
            if threshold > 0.:
                rect(draw, 90., lower)
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'app', 20, 110 if lower else 20)
        assert fields['metadata'] == 'test'
        for key in ('upper', 'limit', 'show'):
            assert fields.metadata(key).usage == ('unused' if lower else 'used')
        for key in ('lower', 'threshold'):
            assert fields.metadata(key).usage == ('used' if lower else 'unused')
        assert fields.metadata('lower' if lower else 'upper').affects == ('lower_right_x',)
        assert fields.metadata('threshold' if lower else 'show').affects == ('visibility',)
        assert fields.metadata('spare').usage == 'unused'
        assert fields.metadata('spare') == fields.stack['app']['parameters'].metadata('spare')
        assert fields._editable('spare')
        fields.spare = 22.
        flush()
        assert 'spare=22.0' in path.read_text()
        with pytest.raises(KeyError):
            fields.metadata('missing')
    finally:
        host.close()


def assert_dependency(info, output):
    # A new tracing rule can resolve a previously opaque step.
    assert (info.usage, info.affects) in (('unknown', ()), ('used', (output,)))


def test_uncertain_and_confirmed_paths():
    from meltygui.model.source_binding_model import _Dependencies

    deps = _Dependencies()
    a, b, spare = object(), object(), object()
    deps.add(a, None)
    deps.add(b, None)
    deps.add(a, 'height')
    assert deps.metadata(a, 'source').usage == 'used'
    assert deps.metadata(b, 'source').usage == 'unknown'
    assert deps.metadata(spare, 'source').usage == 'unused'


def test_partial_trace_keeps_known_inputs(tmp_path):
    path = tmp_path / 'partial.py'
    app = scene(path, """
        import math
        from meltygui import gui, imgui
        @gui(width=460, height=240)
        def app(gain=10., value=20., title='other'):
            x = math.floor(value) + gain
            imgui.get_window_draw_list().add_rect_filled(0., 0., x, 60., (.1, .2, .3))
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'app', 15, 20)
        assert fields.metadata('gain').usage == 'used'
        assert_dependency(fields.metadata('value'), 'lower_right_x')
        assert fields.metadata('title').usage == 'unused'
        assert fields._editable('value')
    finally:
        host.close()


def test_unknown_is_local_to_the_opaque_path(tmp_path):
    path = tmp_path / 'mixed.py'
    app = scene(path, """
        import math
        from meltygui import gui, imgui

        @gui(width=480, height=260)
        def app(gain=1., alpha=.5, title='other', spare=.5, levels=None):
            draw = imgui.get_window_draw_list()
            draw.add_text(10., 100., (.1, .4, .6), title)
            x, y = imgui.get_cursor_screen_pos()
            unused = math.floor(spare)
            shade = math.floor(levels['color'] * 10.) / 10.
            draw.add_rect_filled(x, y, x + gain * 100., y + 60., (.2, shade, .6, alpha))
    """)['app']
    _ = Source(path).tree
    host = Host(app, levels={'color': .5, 'other': .5})
    try:
        fields = inspect(host, 'app', 13, 20)
        assert fields.metadata('gain').affects == ('lower_right_x',)
        assert fields.metadata('alpha').usage == 'used'
        assert_dependency(fields.metadata('levels', 'color'), 'col')
        assert fields.metadata('levels', 'other').usage == 'unused'
        assert fields.metadata('title').usage == fields.metadata('spare').usage == 'unused'
    finally:
        host.close()


def test_unsupported_intermediate_keeps_its_inputs(tmp_path):
    path = tmp_path / 'aggregate.py'
    app = scene(path, """
        from meltygui import gui, imgui

        @gui(width=420, height=180)
        def app(a=35., b=45., other=35.):
            x = sum([a, b])
            imgui.get_window_draw_list().add_rect_filled(0., 0., x, 60., (.1, .2, .3))
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'app', 10, 15)
        for name in ('a', 'b'):
            assert_dependency(fields.metadata(name), 'lower_right_x')
        assert fields.metadata('other').usage == 'unused'
    finally:
        host.close()


def test_used_path_wins_over_uncertain_path(tmp_path):
    path = tmp_path / 'paths.py'
    app = scene(path, """
        from math import floor
        from meltygui import gui, imgui

        @gui(width=420, height=180)
        def app(gain=70., spare=70., tie=70.):
            edge = floor(gain + tie)
            imgui.get_window_draw_list().add_rect_filled(0., 0., edge, gain, (.1, .2, .3))
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'app', 10, 15)
        assert fields.metadata('gain').usage == 'used'
        assert set(fields.metadata('gain').affects) in ({'lower_right_y'}, {'lower_right_x', 'lower_right_y'})
        assert_dependency(fields.metadata('tie'), 'lower_right_x')
        assert fields.metadata('spare').usage == 'unused'
    finally:
        host.close()


@pytest.mark.parametrize('visible', [True, False])
def test_view_background_reports_this_runs_reads(tmp_path, visible):
    path = tmp_path / 'background.py'
    app = scene(path, """
        from meltygui import gui, imgui

        def paint(draw, settings):
            draw.add_text(20., 85., (.2, .3, .4), settings['caption'])

        @gui(width=490, height=290)
        def app(settings, visible=True, gain=.5, spare=.5, empty=None):
            draw = imgui.get_window_draw_list()
            if visible:
                width = 200. * gain
                draw.add_rect_filled(0., 0., width, 50., (.2, .3, .4))
                paint(draw, settings)
    """)['app']
    _ = Source(path).tree
    host = Host(app, settings={'caption': 'A', 'other': 'A'}, visible=visible)
    try:
        fields = inspect(host, 'app', 310, 130)
        selected = 'used' if visible else 'unused'
        assert fields.metadata('visible').usage == 'used'
        assert fields.metadata('gain').usage == fields.metadata('settings').usage == selected
        assert fields.metadata('settings', 'caption').usage == selected
        assert fields.metadata('settings', 'other').usage == 'unused'
        assert fields.metadata('spare').usage == fields.metadata('empty').usage == 'unused'
        if visible:
            assert fields.metadata('width').usage == 'used'
        fields.spare = .8
        flush()
        assert 'spare=0.8' in path.read_text()
    finally:
        host.close()


def test_background_keeps_earlier_entries_and_live_state(tmp_path):
    path = tmp_path / 'loop.py'
    app = scene(path, """
        from meltygui import gui, imgui

        @gui(width=490, height=270)
        def app(ticks, draw_state=None, **options):
            draw = imgui.get_window_draw_list()
            draw_state.dy = 12.
            for x in ticks:
                draw.add_line(x, draw_state.dy, x, options['end'], (.1, .4, .9))
    """)['app']
    _ = Source(path).tree
    host = Host(app, ticks=[25., 50., 75.], end=100., other=100.)
    try:
        fields = inspect(host, 'app', 320, 130)
        assert [fields.metadata('ticks', i).usage for i in range(3)] == ['used'] * 3
        assert fields.local.metadata('dy').usage == 'used'
        assert fields.metadata('end').usage == 'used'
        assert fields.metadata('other').usage == 'unused'
    finally:
        host.close()


@pytest.mark.parametrize('control', ['draw_bool', 'draw_float'])
def test_control_fill_keeps_known_inputs(control):
    from meltygui import gui
    from meltygui.rust import draw_bool, draw_float

    @gui(width=470, height=260)
    def app():
        draw_bool(True, width=150, height=38)
        draw_float(3., width=150, height=38)

    host = Host(app)
    try:
        fields = inspect(host, control, 4, 8)
        if control == 'draw_bool':
            assert fields.metadata('input_value').usage == 'used'
        assert fields.metadata('fill').usage == 'used'
        assert fields.metadata('draw_list').usage == 'used'
    finally:
        host.close()


def test_selected_helper_result_retains_branch_and_dynamic_index(tmp_path):
    path = tmp_path / 'index.py'
    app = scene(path, """
        from meltygui import gui, imgui

        def choose(on, size):
            return size if on else 10.

        @gui(width=440, height=220)
        def app(data, on=True, channel='first', scratch=2.):
            x = choose(on, data[channel])
            imgui.get_window_draw_list().add_rect_filled(0., 0., x, 45., (.1, .2, .3))
    """)['app']
    _ = Source(path).tree
    host = Host(app, data={'first': 45., 'second': 45.})
    try:
        fields = inspect(host, 'app', 25, 15)
        assert fields.metadata('on').usage == fields.metadata('channel').usage == 'used'
        assert fields.metadata('data', 'first').usage == 'used'
        assert fields.metadata('data', 'second').usage == 'unused'
        assert fields.metadata('scratch').usage == 'unused'
    finally:
        host.close()


@pytest.mark.parametrize('helper', [False, True])
def test_selected_list_entry_in_a_draw_loop(tmp_path, helper):
    path = tmp_path / 'ticks.py'
    draw = 'rect(draw, tick)' if helper else 'draw.add_rect_filled(tick, 0., tick + 20., 60., (.1, .2, .3))'
    app = scene(path, f"""
        from meltygui import gui, imgui

        def rect(draw, tick):
            draw.add_rect_filled(tick, 0., tick + 20., 60., (.1, .2, .3))

        class Meter:
            def __init__(self):
                self.ticks = [10., 70., 120.]
                self.show_ticks = True

        @gui(width=440, height=240)
        def app(meter: Meter, gain=1.):
            draw = imgui.get_window_draw_list()
            if meter.show_ticks:
                for tick in meter.ticks:
                    {draw}
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'app', 80, 20)
        assert fields.metadata('meter', 'ticks').usage == 'used'
        assert fields.metadata('meter', 'show_ticks').usage == 'used'
        assert fields.metadata('meter', 'ticks', 1).affects == ('upper_left_x', 'lower_right_x')
        assert fields.metadata('meter', 'ticks', 0).usage == fields.metadata('gain').usage == 'unused'
    finally:
        host.close()


def test_canvas_read_and_unrelated_condition(tmp_path):
    path = tmp_path / 'canvas.py'
    app = scene(path, """
        from meltygui import gui, imgui
        @gui(width=440, height=220)
        def app(canvas=None, show=False, label='title'):
            draw = imgui.get_window_draw_list()
            if show:
                draw.add_text(0., 80., (.1, .2, .3), label)
            draw.add_rect_filled(0., 0., canvas.width, 60., (.1, .2, .3))
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'app', 80, 20)
        assert fields.context.canvas.metadata('width').usage == 'used'
        assert fields.context.canvas.metadata('height').usage == 'unused'
        assert fields.metadata('show').usage == fields.metadata('label').usage == 'unused'
    finally:
        host.close()


def test_usage_of_individual_view_kwargs(tmp_path):
    path = tmp_path / 'kwargs.py'
    app = scene(path, """
        from meltygui import gui, imgui

        @gui(width=440, height=200)
        def app(**options):
            edge = options['gain'] * 100
            imgui.get_window_draw_list().add_rect_filled(0., 0., edge, 50., (.1, .2, .3))
    """)['app']
    _ = Source(path).tree
    host = Host(app, gain=.5, unused=.5)
    try:
        fields = inspect(host, 'app', 25, 25)
        assert fields.metadata('gain').usage == 'used'
        assert fields.metadata('unused').usage == 'unused'
    finally:
        host.close()


def test_entry_inputs_survive_reassignment_and_kwargs(tmp_path):
    frames = []
    path = tmp_path / 'arguments.py'
    app = scene(path, """
        from meltygui import gui
        @gui(width=480, height=200)
        def app(gain=1., **options):
            gain = 2.
            frames.append(derivatives())
    """, frames=frames)['app']
    _ = Source(path).tree
    host = Host(app, gain=3., title='title', empty=None)
    try:
        fields = frames[-1]
        assert fields['input.gain'] == 3. and fields.gain == 2.
        assert fields.title == 'title' and fields.empty is None
    finally:
        host.close()
