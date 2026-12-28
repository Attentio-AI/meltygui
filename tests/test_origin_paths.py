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
from meltygui.model.derivatives_model import _derivatives, derivatives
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


@pytest.mark.parametrize('tint', [None, (.2, .4, .6)])
def test_scope_guide_in_a_warm_editor(tint):
    from meltygui.core.runtime.toggles import Toggles
    from meltygui.editor import syntax
    from meltygui.rust import draw_editor
    from meltygui.state.editor_state import EditorState

    syntax.tools()
    state = EditorState()
    doc = Source('def foo(x):\n    if x:\n        return x\n    return 0\n')

    @gui(width=510, height=280)
    def app():
        draw_editor(doc, state=state, fold_defaults=False, file_tint=tint)

    host = Host(app)
    try:
        ed = state.editor
        cached = ed.look
        fields = inspect(host, 'draw_editor', ed.gutter + 4 * ed.cw + 1, ed.lh * 2.5)
        assert host.cache.inspection.drawing.target[0][0] == 'add_line'
        assert ed.look is cached
        assert dict(fields) == {
            'scope_guide_alpha': Toggles.TextEditor.scope_guide_alpha,
            'scope_guide_thickness': Toggles.TextEditor.scope_guide_thickness,
        }
        assert all(ref.owner is Toggles.TextEditor for ref in fields._fields.values())
    finally:
        host.close()


@pytest.mark.parametrize('kind,expected', [
    ('definition', 'def_block_alpha'),
    ('use', 'def_symbol_alpha'),
    ('plain', None),
])
def test_inspect_editor_tint(kind, expected):
    from meltygui.core.runtime.toggles import Toggles
    from meltygui.editor import syntax
    from meltygui.editor.marks import tints
    from meltygui.rust import draw_editor
    from meltygui.state.editor_state import EditorState

    syntax.tools()
    state = EditorState()
    doc = Source('def demo():\n    return 42\n\ndemo()\n')
    marks = None if kind == 'plain' else tints([(0, 0, 0, .3, .6, .9), (3, 0, 4, .3, .6, .9)])

    @gui(width=510, height=280)
    def app():
        draw_editor(doc, state=state, tints=marks, fold_defaults=False)

    host = Host(app)
    try:
        ed = state.editor
        x, y = (ed.gutter + 5., 3 * ed.lh + 1.) if kind == 'use' else (310., ed.lh * 1.5)
        fields = inspect(host, 'draw_editor', x, y)
        assert host.cache.inspection.drawing.target[0][0] == 'add_rect_filled'
        assert set(fields) == ({expected} if expected else set())
        if expected:
            assert fields[expected] == getattr(Toggles.TextEditor, expected)
            assert fields._fields[expected].owner is Toggles.TextEditor
    finally:
        host.close()


@pytest.mark.parametrize('shared', [False, True])
def test_cached_namedtuple_only_edits_the_selected_owner(tmp_path, shared):
    names = scene(tmp_path / 'styles.py', """
        from collections import namedtuple
        from types import SimpleNamespace
        from meltygui import gui, imgui

        class Style:
            width = 2.
            other = 2.

        Pens = namedtuple('Pens', 'first last')
        cache = SimpleNamespace()

        def pens():
            return Pens(first=Style.other, last=Style.width)

        cache.pens = pens()
        unrelated = SimpleNamespace(pens=cache.pens if shared else pens())

        def paint():
            dl = imgui.get_window_draw_list()
            dl.add_line(10., 30., 200., 30., (1., 1., 1., 1.), cache.pens.last)
            dl.add_line(10., 70., 200., 70., (1., 1., 1., 1.), unrelated.pens.last)

        @gui(width=480, height=300)
        def app():
            fresh = pens()
            if fresh != cache.pens:
                cache.pens = fresh
            paint()
    """, shared=shared)
    from meltygui.core.windowing import window_constants as glfw

    host = Host(names['app'])
    try:
        assert not inspect(host, 'app', 60, 70), 'an equal record outside the assignment has no binding'
        host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
        host.frame()
        fields = inspect(host, 'app', 60, 30)
        assert dict(fields) == {'width': 2.}
        fields.width = 4.
        assert names['Style'].width == 4. and names['Style'].other == 2.
        host.frame()
        assert names['cache'].pens.last == 4.
    finally:
        host.close()
    assert not origin_model._active and origin_model._slot is None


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


def _capture(function):
    recording = origin_model.Recording()
    assert recording.arm([function.__code__])
    try:
        return function()
    finally:
        recording.stop()


@pytest.mark.parametrize('decorator', ['', '@save', '@save(to_code=True)'])
def test_class_field_persistence(tmp_path, monkeypatch, decorator):
    from test_app_save import module

    from meltygui.core.runtime import app_save

    monkeypatch.setattr(app_save, '_kept', {})
    settings, path = module(tmp_path, monkeypatch, f"""from meltygui import save
from meltygui.model.derivatives_model import derivatives

{decorator}
class Look:
    gap = 3.
    class Editor:
        gap = 3.
        tint = (.2, (.4, .6))

def bar():
    plain = Look.gap
    width = Look.Editor.gap * 2.
    color = Look.Editor.tint
    blue = Look.Editor.tint[1][-1]
    return derivatives()
""")
    before = path.read_text()
    _ = Source(path).tree
    fields = _capture(settings.bar)
    assert fields.plain == 3. and fields.width == 6. and fields.blue == .6
    assert fields._fields['width'].gradient['Look.Editor.gap'] == 2.
    fields.width = 10.
    fields.blue = .8
    assert fields.plain == 3. and settings.Look.Editor.gap == 5.
    assert fields.color == settings.Look.Editor.tint == (.2, (.4, .8))
    assert path.read_text() == before
    assert app_save.write()
    assert (tmp_path / 'Look.pkl').exists() == (decorator == '@save')
    assert (path.read_text() != before) == ('to_code' in decorator)
    app_save._kept.clear()
    again = module(tmp_path, monkeypatch, path.read_text())[0]
    assert again.Look.Editor.gap == (5. if decorator else 3.)
    assert again.Look.Editor.tint[1][-1] == (.8 if decorator else .6)


def test_class_field_owner():
    calls = []

    class Descriptor:
        def __get__(self, obj, cls):
            calls.append(cls)
            return 4.

    class Base:
        gap = 4.
        dynamic = Descriptor()

    class Look:
        class Editor(Base):
            pass

    def bar():
        size = Look.Editor.gap
        other = Look.Editor.dynamic
        assert size == other == 4.
        return derivatives()

    editor = Look.Editor
    fields = _capture(bar)
    assert 'other' not in fields and calls == [editor]
    fields.size = 5.
    assert editor.gap == 5. and Base.gap == 4.
    Look.Editor = type('Replacement', (), {'gap': 5.})
    with pytest.raises(ValueError):
        fields.size = 8.
    assert editor.gap == Look.Editor.gap == 5.


def test_class_field_changed_during_draw():
    class Look:
        gap = 3.
        point = (3., 4.)

    def bar():
        before = Look.gap
        old = Look.point[0]
        Look.gap = 8.
        Look.point = (3., 5.)
        after = Look.gap
        assert before == old == 3. and after == 8.
        return derivatives()

    fields = _capture(bar)
    assert 'before' not in fields and 'old' not in fields
    assert fields.after == 8.
    fields.after = 10.
    assert Look.gap == 10.


def test_class_field_dynamic_lookup():
    calls = []

    class Real:
        gap = 4.

    class Other:
        gap = 4.

    class Meta(type):
        def __getattribute__(cls, name):
            calls.append(name)
            return Real if name == 'Editor' else super().__getattribute__(name)

    class Look(metaclass=Meta):
        Editor = Other

    class Descriptor(metaclass=Meta):
        def __get__(self, obj, cls):
            calls.append('get')
            return 4.

    Real.dynamic = Descriptor()

    def bar():
        width = Look.Editor.gap
        value = Real.dynamic
        assert value == width == 4.
        return derivatives()

    assert not _capture(bar)
    assert calls == ['Editor', 'get']


def test_class_field_draw(tmp_path):
    from meltygui.core.runtime.toggles import Toggles

    path = tmp_path / 'bar.py'
    names = scene(path, """
        from meltygui import gui, imgui
        from meltygui.core.runtime.toggles import Toggles
        class Look:
            class Editor:
                edge = 80.
                other = 80.

        @gui(width=460, height=300)
        def bar():
            draw = imgui.get_window_draw_list()
            draw.add_rect_filled(10., 10., Look.Editor.edge * 2., 60., 0xffffffff,
                                 Toggles.TextEditor.scope_guide_thickness)
            draw.add_rect_filled(10., 90., Look.Editor.other, 140., 0xffffffff)
    """)
    before = path.read_text()
    host = Host(names['bar'])
    try:
        fields = inspect(host, 'bar', 30, 30)
        assert dict(fields) == {'edge': 80.,
                                'scope_guide_thickness': Toggles.TextEditor.scope_guide_thickness}
        fields['edge'] = 90.
        assert names['Look'].Editor.edge == 90. and names['Look'].Editor.other == 80.
        assert not changed(path, before)
    finally:
        host.close()


def test_recording_stops_after_the_selected_drawing(tmp_path):
    names = scene(tmp_path / 'after.py', """
        from meltygui import gui, imgui
        class Theme:
            width = 2.
            other = 2.

        @gui(width=460, height=300)
        def bars(rows=0, alternate=False):
            dl = imgui.get_window_draw_list()
            width = Theme.other if alternate else Theme.width
            dl.add_line(10., 30., 200., 30., (1., 1., 1., 1.), width)
            total = 0
            for i in range(rows):
                total += i
            totals.append(total)
    """, totals=[])
    host = Host(names['bars'])
    try:
        assert inspect(host, 'bars', 50, 30).width == 2.
        recording = host.cache.inspection.recording
        before = recording.events
        host.frame(rows=1000, alternate=True)
        assert names['totals'][-1] == sum(range(1000))
        popup, = nodes(host.cache, 'draw_inspect')
        fields = host.cache.invocations[popup][0]
        fields.width = 4.
        assert names['Theme'].other == 4. and names['Theme'].width == 2.
        assert recording.events - before < 1000
    finally:
        host.close()
    assert not origin_model._active and origin_model._slot is None


def test_class_field_in_draw_loop(tmp_path):
    names = scene(tmp_path / 'rows.py', """
        from meltygui import gui, imgui

        class Look:
            edge = 100.

        @gui(width=460, height=300)
        def bars():
            draw = imgui.get_window_draw_list()
            style = Look
            for y in (10., 70.) * 80:
                draw.add_rect_filled(12., y, style.edge, y + 30., 0xffffffff)
    """)
    host = Host(names['bars'])
    try:
        fields = inspect(host, 'bars', 30, 80)
        assert fields['edge'] == 100.
        if sys.version_info[:2] == (3, 12):
            recording = host.cache.inspection.recording
            before = recording.events
            host.cache.invalidate_node(host.cache.inspection.node)
            host.frame()
            assert recording.events - before < 2 * 160  # One checkpoint per row, plus the chosen arguments.
        fields['edge'] = 90.
        assert names['Look'].edge == 90.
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
