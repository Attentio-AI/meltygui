"""Inspect a drawing behind branches, loops and calls: the recorded path names the edited source."""
import shutil
import sys
from pathlib import Path
from runpy import run_path

import pytest
from editor_host import Host
from test_derivatives_plan import scene
from test_gui_context_menu import right_click

from meltygui import Source, gui
from meltygui.model import origin_model
from meltygui.model.derivatives_model import _derivatives
from meltygui.model.source_file_model import flush

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'


def nodes(cache, name):
    return [node for node, record in cache.records.items() if record[2].__name__ == name]


def inspect(host, view, dx, dy, index=0):
    """Right-click inside the `index`th `view` and return the popup's fields."""
    cache = host.cache
    x, y = cache.position(nodes(cache, view)[index])
    right_click(host, (x + dx, y + dy))
    host.frame()
    popup, = nodes(cache, 'draw_inspect')
    return cache.invocations[popup][0]


def changed(path, before):
    flush()
    return [(old.strip(), new.strip()) for old, new in zip(before.splitlines(), path.read_text().splitlines())
            if old != new]


def test_stock_float_label_edits_the_callers_literal(tmp_path):
    path = tmp_path / 'app.py'
    app = scene(path, """
        from meltygui import gui
        from meltygui.rust import draw_float

        @gui(width=480, height=300)
        def app(compact=False):
            if compact:
                size = 1.5
            else:
                size = 2.5
            draw_float(size)
    """)['app']
    before = path.read_text()
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'draw_float', 12, 9)
        cache = host.cache
        target = cache.inspection.drawing.target
        assert target[0][0] == 'add_text' and [code.co_name for code, _ in target[0][1]] == ['number', 'draw_float']
        # number(value) <- draw_float(input_value) <- app's else arm, through the @gui call.
        assert dict(fields) == {'value': 2.5, 'input_value': 2.5, 'size': 2.5}
        recording = cache.inspection.recording
        assert {code.co_name for code in recording.codes} == {'number', 'draw_float', 'app'}
        runs, events = cache.executor.runs, recording.events
        host.frame()
        assert cache.executor.runs == runs and recording.events == events
        fields.value = 3.25
        assert changed(path, before) == [('size = 2.5', 'size = 3.25')]
    finally:
        host.close()
    assert not origin_model._active and origin_model._slot is None


@pytest.mark.parametrize('guard', ['before', 'after'])
def test_cover_guard_keeps_h_and_paper(tmp_path, guard):
    # Load just the real drawing. The full studio registers styles and launches a window.
    path = tmp_path / 'cover.py'
    studio = (EXAMPLES / 'style_studio.py').read_text()
    body = studio[studio.index('@gui(height=None)\ndef cover('):].split('@gui(scroll=True)')[0]
    at = '    h = 128' if guard == 'before' else '    draw.add_rect_filled(0,'
    assert body.count(at) == 1
    module = 'from meltygui import gui, imgui\nfrom meltygui.rust import draw_bool\n'
    cover = scene(path, module + body.replace(at, '    if not album:\n        return False, album\n' + at))['cover']
    before = path.read_text()
    _ = Source(path).tree

    @gui(width=620, height=560)
    def app(albums):
        for name, album in albums.items():
            cover(album, key=name)

    album = {'Color': (.1, .4, .5), 'Title': 'Demo', 'Artist': 'Artist', 'Year': 2024, 'Favorite': False}
    host = Host(app, albums={'a': album, 'b': album.copy()})
    try:
        fields = inspect(host, 'cover', 300, 100, index=1)
        assert host.cache.inspection.drawing.target[0][0] == 'add_rect_filled'
        assert dict(fields) == {'h': 128, 'paper': (0.115, 0.14, 0.2)}
        fields.h = 96
        fields.paper = (0.5, 0.14, 0.25)
        assert changed(path, before) == [('h = 128', 'h = 96'),
                                         ('paper = (0.115, 0.14, 0.20)', 'paper = (0.5, 0.14, 0.25)')]
    finally:
        host.close()


def test_helix_circle_keeps_its_point_through_both_loops(tmp_path):
    path = shutil.copyfile(EXAMPLES / 'point_pair.py', tmp_path / 'point_pair.py')
    before = path.read_text()
    example = run_path(str(path))
    _ = Source(path).tree
    cloud = example['helix'](0)
    host = Host(example['draw_pair'], before=cloud, after=cloud, left=0., top=0., width=780., height=390.)
    try:
        host.frame()
        cache = host.cache
        left = nodes(cache, 'draw_cloud')[0]
        px, py, depth = max(cache.states[left].points.values(), key=lambda point: point[2])
        fields = inspect(host, 'draw_cloud', px, py)
        assert cache.inspection.drawing.target[0][0] == 'add_circle_filled'
        # The circle's locals come out of sorted(points.values()). They are the objects the first loop stored.
        assert (fields.x, fields.y, fields.depth) == (px, py, depth)
        assert list(fields) == ['yaw', 'pitch', 'scale', 'x', 'y', 'u', 'v', 'h', 'depth']
        inputs = {name: list(field.inputs) for name, field in fields._fields.items() if hasattr(field, 'inputs')}
        assert inputs == {'scale': ['@18:33'], 'x': ['@22:30', 'u', 'scale'], 'y': ['@22:54', 'h', 'scale'],
                          'v': ['yaw'], 'u': ['yaw'], 'depth': ['pitch', 'v'], 'h': ['pitch', 'v']}
        fields.scale = 195.
        assert changed(path, before) == [('scale = min(width, height) * .36', 'scale = min(width, height) * 0.5')]
    finally:
        host.close()


@pytest.mark.parametrize('tall', [False, True])
def test_equal_arms_and_loop_reassignment_at_the_selected_draw(tmp_path, tall):
    path = tmp_path / 'bars.py'
    app = scene(path, """
        from meltygui import gui, imgui

        def bars(rows, tall):
            draw = imgui.get_window_draw_list()
            if tall:
                h = 24
            else:
                h = 24
            y = 10.
            for i in range(rows):
                draw.add_rect_filled(10, y, 200, y + h, 0xffffffff)
                y = y + h + 6.

        @gui(width=480, height=300)
        def app(tall=False):
            bars(3, tall)
    """)['app']
    before = path.read_text()
    _ = Source(path).tree
    host = Host(app, tall=tall)
    try:
        fields = inspect(host, 'app', 60, 80)
        target = host.cache.inspection.drawing.target
        assert target[0][0] == 'add_rect_filled' and host.cache.inspection.drawing.ordinal == 2
        # The third bar: y was reassigned twice before this exact call.
        assert dict(fields) == {'rows': 3, 'h': 24, 'y': 70.}
        assert fields._fields['y'].gradient == {'y': 1., 'h': 1., '@13:20': 1.}
        fields.h = 30
        arm = ['h = 24', 'h = 24']
        arm[not tall] = 'h = 30'
        assert changed(path, before) == [('h = 24', 'h = 30')]
        assert [line.strip() for line in path.read_text().splitlines() if line.strip().startswith('h = ')] == arm
    finally:
        host.close()
    assert not origin_model._active and origin_model._slot is None


@pytest.mark.parametrize('row', [0, 2])
def test_inspect_reads_the_current_and_preceding_row(tmp_path, row):
    path = tmp_path / 'rows.py'
    app = scene(path, """
        from meltygui import gui, imgui
        @gui(width=560, height=260)
        def bars(data, values):
            draw = imgui.get_window_draw_list()
            gain = data['gain']
            previous = None
            for value in values:
                top = gain * value
                point = (top, top + 10.)
                draw.add_rect_filled(10, top, 100, top + 10., 0xffffffff)
                previous = point
    """)['bars']
    _ = Source(path).tree
    owner = {'gain': 2.}
    host = Host(app, data=owner, values=(15., 30., 45., 60.))
    try:
        first = inspect(host, 'bars', 24, 35 + row * 30)
        assert first.point == (30 + row * 30, 40 + row * 30)
        host.frame(values=(12., 33., 48., 65.))
        popup, = nodes(host.cache, 'draw_inspect')
        fields = host.cache.invocations[popup][0]
        assert fields.point == ((96., 106.) if row else (24., 34.))
        assert fields.get('previous') == ((66., 76.) if row else None)
        fields.gain = 3.
        assert owner['gain'] == 3.
    finally:
        host.close()


def test_changed_math_binding_does_not_replay_user_code(tmp_path):
    from math import sin

    path = tmp_path / 'helper.py'
    app = scene(path, """
        from meltygui import gui, imgui
        @gui(width=560, height=260)
        def bars(gain=.5):
            draw = imgui.get_window_draw_list()
            for y in (10., 40., 70.):
                end = sin(gain) * 200.
                draw.add_rect_filled(10, y, end, y + 20., 0xffffffff)
    """, sin=sin)['bars']
    _ = Source(path).tree
    calls = []

    def other(gain):
        calls.append(gain)
        return gain

    host = Host(app)
    try:
        assert inspect(host, 'bars', 25, 48).end == sin(.5) * 200.
        node, = host.cache.root_ids
        for fn in (other, sin):
            app.__gui_definition__[0].__globals__['sin'] = fn
            host.cache.invalidate_node(node)
            host.frame()
            popup, = nodes(host.cache, 'draw_inspect')
            fields = host.cache.invocations[popup][0]
            assert fields.get('end') == (sin(.5) * 200. if fn is sin else None)
        assert calls == [.5, .5, .5]
    finally:
        host.close()

def test_recording_follows_values_without_a_window(tmp_path):
    asked = {}

    def ask():
        asked['fields'] = _derivatives(sys._getframe(1))

    path = tmp_path / 'plain.py'
    names = scene(path, """
        from math import cos

        def bar(scale, gain):
            width = scale * gain * gain
            lead = min(width, 400.) * .5
            wave = 10. * cos(gain)
            total = 1.0
            points = []
            for k in range(2):
                total = total + 2.5
                points.append((k * 3.5 + width, lead + k))
            for x, y in points:
                pass
            ask()

        def app():
            some_value = 200.0
            some_value_two = 0.5
            bar(some_value, some_value_two)
    """, ask=ask)
    before = path.read_text()
    recording = origin_model.Recording()
    assert recording.arm([names['bar'].__code__, names['app'].__code__])
    try:
        names['app']()
        fields = asked['fields']
        assert dict(fields) == {
            'scale': 200., 'gain': .5, 'width': 50., 'lead': 25., 'wave': 10. * 0.8775825618903728, 'total': 6.,
            'x': 53.5, 'y': 26., 'some_value': 200., 'some_value_two': .5,
        }
        assert fields._fields['width'].gradient == {'scale': .25, 'gain': 200.}
        assert fields._fields['wave'].gradient['gain'] == pytest.approx(-4.79425538604203)
        # x is the last tuple appended: 1 * 3.5 + width, back to the caller's literal.
        fields.x = 60.
        assert changed(path, before) == [('some_value = 200.0', 'some_value = 226.0')]
    finally:
        recording.stop()
    assert not origin_model._active and origin_model._slot is None
    # Without a recording the same frame goes back to the straight-line plan.
    names['app']()
    assert 'x' not in asked['fields'] and 'total' not in asked['fields']
