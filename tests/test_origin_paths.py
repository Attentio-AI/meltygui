"""Inspect a drawing behind branches, loops and calls: the recorded path names the edited source."""
import shutil
import sys
from pathlib import Path
from runpy import run_path

import pytest
from editor_host import Host
from test_derivatives_plan import assert_unbound, scene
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
    return popup_fields(host)


def popup_fields(host):
    cache = host.cache
    return cache.invocations[cache.focus.stack[-1].node][0]


def expand(host, *path):
    """Follow a folded caller or calculation by its visible key."""
    node = host.field('branch', *path)
    if not host.cache.invocations[node][0]:
        x, y = host.cache.position(node)
        host.click(x + 5, y + 7)
        host.frame()


def assert_unrelated(fields, *names):
    for name in names:
        if name in fields:
            assert fields.metadata(name).usage == 'unused'


def changed(path, before):
    flush()
    return [(old.strip(), new.strip()) for old, new in zip(before.splitlines(), path.read_text().splitlines())
            if old != new]


@pytest.mark.parametrize('row, x', [(0, 28), (1, 28), (0, 190)])
def test_inspect_collection_colors(row, x):
    """The key, nested leaf and count can use any editable RGB or RGBA row."""
    from meltygui.rust import draw_any

    data = {'Details': {'Title': 'Hello', 'Project': 'local'}}

    @gui(width=440, height=320)
    def app():
        draw_any(data, expand=2)

    host = Host(app)
    try:
        node, = nodes(host.cache, 'branch')
        height = host.cache.graph.rect(node)[3]
        fields = inspect(host, 'branch', x, (row + .5) * height)
        target = host.top_inspection.drawing.target
        assert isinstance(target, tuple) and target[0][0] == 'add_text'
        name = next(k for k in fields if 'col' in fields.metadata(k).affects and fields._editable(k)
                    and isinstance(fields[k], tuple) and len(fields[k]) in (3, 4))
        # On a cold pick the child still shows "col" when the binding first resolves to "ink".
        host.frame()
        chip = host.field('draw_color', 'add_text', name)
        assert host.cache.invocations[chip][0] == fields[name]
    finally:
        host.close()


def test_editor_palette_lookup(monkeypatch):
    """Any visible position for the picked chip works, including beside the text."""
    from meltygui.editor import syntax
    from meltygui.rust import draw_editor
    from meltygui.state.editor_state import EditorState

    colors = syntax.tools().COLORS.copy()
    colors['string'] = colors['builtin'] = (.5, .5, .8, 1.)
    before = colors.copy()
    monkeypatch.setattr(syntax.tools(), 'COLORS', colors)
    state = EditorState()
    doc = Source('\ndef function():\n\n    print("hello")\n')
    original = doc.text

    @gui(width=510, height=280)
    def app():
        draw_editor(doc, state=state, fold_defaults=False)

    host = Host(app)
    cache = host.cache

    def center(node):
        x, y = cache.position(node)
        w, h = cache.graph.rect(node)[2:]
        return x + w / 2, y + h / 2

    try:
        ed = state.editor
        fields = inspect(host, 'draw_editor', ed.gutter + ed.cw * 5.5, ed.lh * 3.5)
        assert fields.piece == 'print' and fields.kind == 'builtin'
        key, = [k for k in fields if 'col' in fields.metadata(k).affects and fields[k] == colors['builtin']]
        assert fields._editable(key) and 'col' in fields.metadata('kind').affects
        chip = host.field('draw_color', 'add_text', key)
        assert cache.invocations[chip][0] == colors['builtin']
        host.click(*center(chip))
        host.frame()
        area, = nodes(cache, 'field')
        host.click(*center(area))
        host.frame()
        assert colors['builtin'] != before['builtin']
        assert colors == {**before, 'builtin': colors['builtin']} and doc.text == original
        assert fields[key] == colors['builtin']
    finally:
        host.close()


@pytest.mark.parametrize('text', [
    'def café():  # [tint=(.1, .2, .3, .75)]\n    pass\n',
    '# [tint=(.1,\n#        .2, .3, .75)]\ndef f(): pass\n',
    '@tinted(key="猫",\n        tint=(.1,\n              .2, .3, .75))\ndef f(): pass\n',
    'class Shape:\n    tint: tuple = (.1, .2, .3, .75)\n',
    'def f():\n    v = 1  # [tint=(.1, .2, .3, .75)]\n    return v\n',
    'val = 1  # [tint=(.1, .2, .3, .75)]\nprint(val)\n',
])
def test_computed_tint_keeps_its_literal(text):
    """A local, a helper or a component can expose the same underlying edit."""
    from meltygui.model.editor_model import Analysis

    doc = Source(text)
    doc.ask(now=True)
    doc.land()
    analysis = Analysis(doc)
    try:
        analysis.tint()
        mark = analysis.tints.items[0]

        def scale(values):
            return values[1] * 2.

        def example():
            green = scale(mark.color)
            return derivatives(), green

        fields, value = _capture(example)
        assert value == fields.green == .4 and fields._editable('green')
        fields.green = .875
        assert doc.text == text.replace('.2,', '0.4375,')
        doc.splice(0, 0, '# changed\n')
        with pytest.raises(ValueError):
            fields.green = .25
        assert doc.text.startswith('# changed\n') and '0.4375,' in doc.text
        doc.ask(now=True)
        doc.land()
        analysis.tint()
        mark = analysis.tints.items[0]
        _capture(example)[0].green = .25
        assert doc.text == '# changed\n' + text.replace('.2,', '0.125,')
    finally:
        analysis.close()
        doc.close()


def test_integer_spelling_of_tint_is_editable():
    """An integer spelling can stay an integer when that channel stays put."""
    from meltygui.model.editor_model import Analysis

    doc = Source('# [tint=(1, 0, 0, 1)]\ndef f(): pass\n')
    doc.ask(now=True)
    doc.land()
    analysis = Analysis(doc)
    try:
        analysis.tint()
        mark = analysis.tints.items[0]

        def collect():
            color = mark.color
            return derivatives(), color

        fields, _ = _capture(collect)
        fields.color = (1., .5, 0.)
        assert doc.text == '# [tint=(1, 0.5, 0, 1)]\ndef f(): pass\n'
    finally:
        analysis.close()
        doc.close()


def test_worker_result_keeps_the_selected_owner_after_join():
    """Either sign of the square root works. The equal sibling must keep its own source."""
    from concurrent.futures import ThreadPoolExecutor

    from meltygui import Expression
    from meltygui.model.derivatives_model import _Origins

    def square(x):
        return x * x

    with ThreadPoolExecutor(max_workers=1) as pool:
        recorded = pool.submit(origin_model.Recording().capture, square, (3.,), (origin_model.Live(3.),))
        value, segment = recorded.result()
    assert value == 9.
    source = Source('left = 3.0\nright = 3.0\n', 'independent.py')

    def twice(name):
        call = _Origins({}).connect(segment, (Source(source, name),))
        return Expression(lambda x: x + x, x=call.bind(segment.result))

    fields = Source({'left': twice('left'), 'right': twice('right')})
    fields.right = 32.
    assert fields.left == 18. and fields.right == pytest.approx(32.)
    assert abs(Source(source, 'right').value) == pytest.approx(4.)


def test_projected_inputs_with_the_same_name_and_value():
    """A pair of numeric sources can have any labels. Each has its own edit."""
    from meltygui.model.source_binding_model import _Located

    doc = Source('a = (2., 3.)\nb = (2., 3.)\n')
    a, b = [_Located((2., 3.), 'point', doc, doc.head, (row, 4, row, 12)) for row in range(2)]

    def example():
        delta = b[0] - a[0]
        return derivatives(), delta

    fields, original = _capture(example)
    assert original == 0.
    points = [k for k in fields if fields[k] == (2., 3.) and fields._editable(k)]
    assert len(points) == 2
    fields[points[0]] = (5., 7.)
    assert abs(fields.delta) == 3. and fields[points[1]] == (2., 3.)
    assert doc.text.count('5.0, 7.0') == 1


def test_lookup_through_a_view_argument(tmp_path):
    """The dictionary and chosen key feed the drawing, even if the view renames the argument."""
    app = scene(tmp_path / 'paint.py', """
        from meltygui import gui, imgui

        @gui
        def preview(palette, name='accent'):
            imgui.get_window_draw_list().add_rect_filled(0., 0., 72., 48., palette.get(name, (.2, .3, .4)))

        @gui(width=420, height=200)
        def app():
            preview(colors)
    """, colors={'accent': (.5, .3, .4), 'other': (.5, .3, .4)})['app']
    host = Host(app)
    try:
        fields = inspect(host, 'preview', 15, 18)
        assert 'col' in fields.metadata('palette').affects
        assert 'col' in fields.metadata('palette', 'accent').affects
        assert fields.metadata('palette', 'other').usage == 'unused'
    finally:
        host.close()


@pytest.mark.parametrize('kind', ['ink', 'missing'])
def test_lookup_choice(kind):
    """The key and winning value contribute, regardless of input order or aliases."""
    from meltygui import imgui

    @gui(width=420, height=200)
    def app(settings, kind=''):
        fallback = settings['plain']
        width = settings.get(kind, fallback)
        imgui.get_window_draw_list().add_rect_filled(0., 0., width, 50., (.1, .2, .3))

    settings = {'ink': 80., 'plain': 80.}
    host = Host(app, settings=settings, kind=kind)
    try:
        fields = inspect(host, 'app', 35, 20)
        assert 'lower_right_x' in fields.metadata('kind').affects
        selected = 'plain' if kind == 'missing' else 'ink'
        assert fields.metadata('settings', selected).usage == 'used'
        assert fields.metadata('fallback').usage == ('used' if kind == 'missing' else 'unused')
        fields.width = 95.
        assert settings[selected] == 95. and sum(settings.values()) == 175.
    finally:
        host.close()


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
        assert host.top_inspection.drawing.target[0][0] == 'add_line'
        assert ed.look is cached
        for name in ('scope_guide_alpha', 'scope_guide_thickness'):
            assert fields[name] == getattr(Toggles.TextEditor, name)
            assert fields._fields[name].owner is Toggles.TextEditor
        assert_unrelated(fields, 'def_block_alpha', 'def_symbol_alpha')
        # Each endpoint has an editable inline offset of its own.
        inline = {ref for key, ref in fields._fields.items() if key.startswith('@') and fields._editable(key)}
        left, right = (inline.intersection(fields._fields[end].inputs.values()) for end in ('start_x', 'end_x'))
        assert left - right and right - left
    finally:
        host.close()


@pytest.mark.parametrize('use', [False, True])
def test_inspect_definition_and_use_share_source(use):
    """Both drawings can use any label for the same editable RGB input."""
    from meltygui.editor import syntax
    from meltygui.model.editor_model import Analysis
    from meltygui.rust import draw_editor
    from meltygui.state.editor_state import EditorState

    syntax.tools()
    state = EditorState()
    red = '# [tint=(0.82, 0.273, 0.336, 1.0)]'
    doc = Source(f'{red}\ndef demo():\n    pass\n\ndemo()\n\n{red}\ndef other():\n    pass\n')
    doc.ask(now=True)
    doc.land()
    analysis = Analysis(doc)
    analysis.tint()

    @gui(width=510, height=280)
    def app():
        draw_editor(doc, state=state, tints=analysis.tints, fold_defaults=False)

    host = Host(app)
    try:
        ed = state.editor
        # Pick the exposed wash above the middle of "demo", clear of the tall d.
        if use:
            from meltygui.core.windowing import window_constants as glfw

            # An expanded letter may win here. Its wash is an earlier sibling.
            front = inspect(host, 'draw_editor', ed.gutter + 5., 4 * ed.lh + 1.)
            assert 'add_text' in front.stack
            wash = front.stack['behind']['add_rect_filled'].detail('col')
            old = doc.text
            wash['tint'] = (1.25, -.3, .4)
            assert doc.text == old.replace('0.82, 0.273, 0.336', '1.25, -0.3, 0.4', 1)
            wash['tint'] = (.82, .273, .336)
            host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
            host.frame()
        x, y = (ed.gutter + 2 * ed.cw, 4 * ed.lh + 1.) if use else (310., ed.lh * 2.5)
        fields = inspect(host, 'draw_editor', x, y)
        key = next(k for k in fields if fields[k] == (.82, .273, .336) and 'col' in fields.metadata(k).affects)
        assert fields.metadata(key).owner == 'source' and fields._editable(key)
        expand(host, 'add_rect_filled', 'col')
        assert host.field('draw_color', 'add_rect_filled', 'col', key)
        alpha = 'def_symbol_alpha' if use else 'def_block_alpha'
        assert 'col' in fields.metadata(alpha).affects
        old = doc.text
        fields[key] = (1.25, -.3, .4)
        assert doc.text == old.replace('0.82, 0.273, 0.336', '1.25, -0.3, 0.4', 1)
        fields[key] = (.82, .273, .336)
        assert doc.text == old
    finally:
        host.close()
        analysis.close()
        doc.close()


@pytest.mark.parametrize('kind,expected', [
    ('definition', 'def_block_alpha'),
    ('use', 'def_symbol_alpha'),
    ('plain', None),
])
def test_inspect_editor_tint(kind, expected, monkeypatch):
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
        if kind == 'use':
            # Exact picking still reaches the wash just above the d.
            monkeypatch.setattr(Toggles, 'inspect_min_size', 0)
        x, y = (ed.gutter + 5., 3 * ed.lh + 1.) if kind == 'use' else (310., ed.lh * 1.5)
        fields = inspect(host, 'draw_editor', x, y)
        assert host.top_inspection.drawing.target[0][0] == 'add_rect_filled'
        assert_unrelated(fields, *({'def_block_alpha', 'def_symbol_alpha'} - {expected}))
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
        unrelated = inspect(host, 'app', 60, 70)
        assert_unrelated(unrelated, 'width', 'other')
        host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
        host.frame()
        fields = inspect(host, 'app', 60, 30)
        assert fields.width == 2.
        assert_unrelated(fields, 'other')
        fields.width = 4.
        assert names['Style'].width == 4. and names['Style'].other == 2.
        host.frame()
        assert names['cache'].pens.last == 4.
    finally:
        host.close()
    assert not origin_model._active and origin_model._slot is None


def test_distinct_helper_files_keep_distinct_literal_owners(tmp_path):
    """Either operand order works. The second file owns the right input."""
    body = 'def read():\n    value = 0.5\n    return value\n'
    a, b = tmp_path / 'a.py', tmp_path / 'b.py'
    left, right = (scene(p, body)['read'] for p in (a, b))
    calc = scene(tmp_path / 'use.py', """
        def calc():
            x = left()
            y = right()
            size = x + y
            return derivatives()
    """, left=left, right=right)['calc']
    fields = _capture(calc)
    fields.y = .8
    assert left() == .5 and right() == .8 and _capture(calc).size == pytest.approx(1.3)
    flush()
    assert a.read_text() == body and b.read_text() != body


def test_live_edits_follow_an_occurrence_through_repeated_drags(tmp_path):
    """Allow any gain sensitivity and numeric spelling. Only the picked bar moves."""
    import glfw

    seen = []
    path = tmp_path / 'bars.py'
    pair = scene(path, """
        from meltygui import gui, imgui
        def bar(gain, y, color):
            edge = gain * 240.
            seen.append((edge, color))
            imgui.get_window_draw_list().add_rect_filled(0., y, edge, y + 40., color)

        @gui(width=520., height=270.)
        def pair():
            bar(.5, 10., (.2, .3, .4)), bar(.5, 100., (.2, .3, .4))
    """, seen=seen)['pair']
    _ = Source(path).tree
    host = Host(pair)
    try:
        fields = inspect(host, 'pair', 35., 20.)
        popup = host.cache.focus.stack[-1].node
        expand(host, 'add_rect_filled', 'edge')
        x, y = host.cache.position(host.field('draw_float', 'add_rect_filled', 'edge', 'gain'))
        for dx in (0, 24, 0):
            host.frame((x + 30 + dx, y + 8), True)
            host.frame()
            assert host.cache.focus.stack[-1].node == popup
            assert seen[-1][0] == 120.
            assert seen[-2][0] > 120. if dx else seen[-2][0] == pytest.approx(120.)
        host.frame(down=False)
        fields = popup_fields(host)
        fields._assign('edge', 198., fields._inputs('edge')['gain'])
        host.frame()
        assert [v[0] for v in seen[-2:]] == pytest.approx([198., 120.])
        host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
        host.frame()
        other = inspect(host, 'pair', 35., 120.)
        other.color = (2., -.5, .4)
        host.frame()
        assert [v[1] for v in seen[-2:]] == [(.2, .3, .4), (2., -.5, .4)]
        assert popup_fields(host)._editable('gain')
        runs = host.cache.executor.runs
        host.frame()
        assert host.cache.executor.runs == runs
    finally:
        host.close()
        flush()


def test_all_drawing_operands(tmp_path):
    path = tmp_path / 'shape.py'
    app = scene(path, """
        from meltygui import gui, imgui
        @gui(width=480, height=320)
        def app():
            imgui.get_window_draw_list().add_rect_filled(12., 14., 130., 45., (.2, .5, .8), 6.)
    """)['app']
    before = path.read_text()
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'app', 30, 32)
        expected = {'upper_left_x': 12., 'upper_left_y': 14., 'lower_right_x': 130.,
                    'lower_right_y': 45., 'col': (.2, .5, .8), 'rounding': 6.}
        assert expected.items() <= fields.items()
        fields.lower_right_y = 55.
        fields.col = (2., -.5, .8)
        fields.rounding = 4.
        assert changed(path, before)[0][1].endswith('55.0, (2.0, -0.5, .8), 4.0)')
    finally:
        host.close()


@pytest.mark.parametrize('floating', [False, True])
def test_integer_geometry_through_helper(tmp_path, floating):
    path = tmp_path / 'control.py'
    app = scene(path, """
        from meltygui import gui
        from meltygui.rust import draw_float

        @gui(width=520, height=320)
        def app():
            draw_float(.5, width=150, height=36, melty_window=floating)
    """, floating=floating)['app']
    before = path.read_text()
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'draw_float', 4, 8)
        assert (fields.width, fields.height) == (150, 36)
        assert fields.ROUND == 4.
        fields.height = 40
        assert changed(path, before)[0][1].endswith('height=40, melty_window=floating)')
    finally:
        host.close()


def test_helper_default_tuple_and_direct_dictionary(tmp_path):
    path = tmp_path / 'helper.py'
    app = scene(path, """
        from meltygui import gui, imgui

        def length(x, factor=2.):
            calls.append(x)
            return x * factor

        @gui(width=520, height=320)
        def app(settings, point=(40., 60.)):
            x, y = point
            end = length(x)
            imgui.get_window_draw_list().add_rect_filled(0., 0., end, y, (.1, .4, .8), settings['radius'])
    """, calls=[])['app']
    _ = Source(path).tree
    settings = {'radius': 3.}
    host = Host(app, settings=settings)
    try:
        fields = inspect(host, 'app', 20, 30)
        assert (fields.x, fields.y, fields.factor) == (40., 60., 2.)
        assert fields._fields['end'].gradient == {'x': 2., 'factor': 40.}
        fields['settings["radius"]'] = 5.
        assert settings['radius'] == 5.
        fields.factor = 3.
        assert fields.end == 120.
        fields.x = 32.
        assert fields.end == 96. and fields.point == (32., 60.)
        flush()
        assert 'factor=3.0' in path.read_text()
        assert 'point=(32.0, 60.)' in path.read_text()
    finally:
        host.close()


def test_limits_exponents_and_observed_inputs(tmp_path):
    path = tmp_path / 'curve.py'
    app = scene(path, """
        from meltygui import gui, imgui

        @gui(width=520, height=320)
        def app(power=2., gain=.5):
            measured = imgui.get_cursor_screen_pos()[0]
            edge = measured + 400. * gain ** power
            end = max(64., edge)
            imgui.get_window_draw_list().add_rect_filled(0., 0., end, 60., (.2, .5, .8), 6.)
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        from math import log
        fields = inspect(host, 'app', 20, 30)
        assert fields.measured == 0. and not fields._editable('measured')
        slopes = fields._fields['edge'].gradient
        assert slopes['measured'] == 1.
        assert slopes['power'] == pytest.approx(100. * log(.5))
        assert 400. in fields.values() and 64. in fields.values()
        fields.power = 3.
        assert fields.edge == 50. and fields.end == 64.
        fields.power = 2.
        fields.end = 40.
        assert fields.end == 40. and fields.edge <= 40.
    finally:
        host.close()
        flush()


def test_omitted_view_value_and_helper_kwargs(tmp_path):
    path = tmp_path / 'defaults.py'
    app = scene(path, """
        from meltygui import gui, imgui

        def bar(gain=.5, scale=160.):
            end = scale * gain
            imgui.get_window_draw_list().add_rect_filled(0., 0., end, 60., (.2, .5, .8), 6.)

        @gui(width=520, height=320)
        def app(amount: float):
            bar(**{'gain': amount + .5})
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'app', 20, 30)
        assert fields.amount == 0. and fields.gain == .5 and fields.scale == 160.
        fields.amount = .25
        assert fields.end == 120.
        host.frame()
        assert host.cache.states[nodes(host.cache, 'app')[0]].amount == .25
    finally:
        host.close()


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
        target = host.top_inspection.drawing.target
        assert target[0][0] == 'add_text' and [code.co_name for code, _ in target[0][1]] == ['number', 'draw_float']
        # number(value) <- draw_float(input_value) <- app's else arm, through the @gui call.
        assert fields.value == fields.input_value == fields.size == 2.5
        assert fields.PAD == 6.
        assert any('col' in fields.metadata(k).affects and fields._editable(k) and isinstance(fields[k], tuple)
                   for k in fields)
        recording = host.top_inspection.recording
        assert {'number', 'draw_float', 'app', 'high'} <= {code.co_name for code in recording.codes}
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
    studio = (Path(__file__).parents[1] / 'tools/style_studio.py').read_text()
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
        assert host.top_inspection.drawing.target[0][0] == 'add_rect_filled'
        assert fields.h == 128 and fields.paper == (0.115, 0.14, 0.2)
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
        assert host.top_inspection.drawing.target[0][0] == 'add_circle_filled'
        # The circle's locals come out of sorted(points.values()). They are the objects the first loop stored.
        assert (fields.x, fields.y, fields.depth) == (px, py, depth)
        assert {'yaw', 'pitch', 'scale', 'x', 'y', 'u', 'v', 'h', 'depth', 'radius', 'col'} <= fields.keys()
        inputs = {name: set(field.inputs) for name, field in fields._fields.items() if hasattr(field, 'inputs')}
        assert {'width', 'height', '@18:33'} <= inputs['scale']
        assert {'@22:30', 'u', 'scale'} <= inputs['x']
        assert {'@22:54', 'h', 'scale'} <= inputs['y']
        assert 'yaw' in inputs['v'] and 'yaw' in inputs['u']
        assert {'pitch', 'v'} <= inputs['depth'] and {'pitch', 'v'} <= inputs['h']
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
        target = host.top_inspection.drawing.target
        assert target[0][0] == 'add_rect_filled' and host.top_inspection.drawing.ordinal == 2
        # The third bar: y was reassigned twice before this exact call.
        assert (fields.rows, fields.h, fields.y) == (3, 24, 70.)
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
        fields = popup_fields(host)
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
            fields = popup_fields(host)
            assert fields.end == (sin(.5) * 200. if fn is sin else .5 * 200.)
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
    flush()
    expected = before.replace('        gap = 3.', '        gap = 5.0').replace('.4, .6', '.4, 0.8')
    assert path.read_text() == expected
    assert app_save.write()
    assert (tmp_path / 'Look.pkl').exists() == (decorator == '@save')
    assert path.read_text() == expected
    app_save._kept.clear()
    again = module(tmp_path, monkeypatch, expected)[0]
    assert again.Look.Editor.gap == 5.
    assert again.Look.Editor.tint[1][-1] == .8


def test_class_field_owner(tmp_path, monkeypatch):
    from test_app_save import module

    mod, path = module(tmp_path, monkeypatch, """from meltygui.model.derivatives_model import derivatives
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
""")
    editor = mod.Look.Editor
    fields = _capture(mod.bar)
    assert_unbound(fields, other=4., **{'Look.Editor.dynamic': 4.})
    assert mod.calls == [editor]
    fields.size = 5.
    flush()
    assert editor.gap == mod.Base.gap == 5. and 'gap' not in vars(editor)
    assert 'gap = 5.0' in path.read_text()
    mod.Look.Editor = type('Replacement', (), {'gap': 5.})
    with pytest.raises(ValueError):
        fields.size = 8.
    assert editor.gap == mod.Look.Editor.gap == 5.


def test_class_field_changed_during_draw(tmp_path):
    names = scene(tmp_path / 'changing.py', """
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
""")
    fields = _capture(names['bar'])
    assert_unbound(fields, before=3., old=3.)
    assert fields.after == 8.
    fields.after = 10.
    assert names['Look'].gap == 10. and names['Look'].point == (3., 5.)
    assert_unbound(fields, before=3., old=3.)
    flush()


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

    assert_unbound(_capture(bar), width=4., value=4., **{'Look.Editor.gap': 4., 'Real.dynamic': 4.})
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
        assert fields.edge == 80.
        assert_unrelated(fields, 'other')
        assert fields.scope_guide_thickness == Toggles.TextEditor.scope_guide_thickness
        assert fields.lower_right_x == 160. and fields.lower_right_y == 60.
        fields['edge'] = 90.
        assert names['Look'].Editor.edge == 90. and names['Look'].Editor.other == 80.
        assert changed(path, before) == [('edge = 80.', 'edge = 90.0')]
    finally:
        host.close()


@pytest.mark.parametrize('recorded', [False, True])
def test_module_constants_follow_imports_and_aliases(tmp_path, monkeypatch, recorded):
    from test_app_save import module

    config, path = module(tmp_path, monkeypatch, """PAD = 5.  # space
PAPER = (.2, .4, .6)
OTHER = 5.
""", name='inspect_constants')
    caller, main = module(tmp_path, monkeypatch, """import inspect_constants as cfg
from inspect_constants import PAD as inset
from meltygui.model.derivatives_model import derivatives

WIDTH = 90.
def app():
    total = WIDTH + inset
    color = cfg.PAPER
    return derivatives()
""", name='inspect_consumer')
    before = main.read_text()
    fields = _capture(caller.app) if recorded else caller.app()
    fields.inset = 7.
    fields.color = (.2, .4, 1.5)
    fields.WIDTH = 120.
    flush()
    assert caller.inset == config.PAD == 7. and caller.WIDTH == 120.
    assert fields.total == 127. and config.PAPER == (.2, .4, 1.5)
    assert path.read_text() == 'PAD = 7.0  # space\nPAPER = (.2, .4, 1.5)\nOTHER = 5.\n'
    assert main.read_text() == before.replace('WIDTH = 90.', 'WIDTH = 120.0')


@pytest.mark.parametrize('recorded', [False, True])
def test_instance_uses_class_definition_until_overridden(tmp_path, monkeypatch, recorded):
    from test_app_save import module

    mod, path = module(tmp_path, monkeypatch, """from meltygui.model.derivatives_model import derivatives
class Theme:
    pad = 3.
    other = 3.
theme = Theme()
theme.other = 3.
def app():
    size = theme.pad
    own = theme.other
    return derivatives()
""")
    before = path.read_text()
    fields = _capture(mod.app) if recorded else mod.app()
    fields.size = 5.
    fields.own = 7.
    flush()
    assert mod.theme.pad == mod.Theme.pad == 5. and 'pad' not in vars(mod.theme)
    assert mod.theme.other == 7. and mod.Theme.other == 3.
    assert path.read_text() == before.replace('pad = 3.', 'pad = 5.0')


def test_class_component_preserves_other_live_channels(tmp_path, monkeypatch):
    from test_app_save import module

    mod, path = module(tmp_path, monkeypatch, """from meltygui.model.derivatives_model import derivatives
class Ink:
    rgb = (.1, .2, .3)
def app():
    color = Ink.rgb
    green = color[1]
    return derivatives()
""")
    mod.Ink.rgb = (.4, .5, .6)
    fields = _capture(mod.app)
    fields.green = .8
    flush()
    assert mod.Ink.rgb == fields.color == (.4, .8, .6)
    assert 'rgb = (.1, 0.8, .3)' in path.read_text()


def test_two_imports_one_constant(tmp_path, monkeypatch):
    from test_app_save import module

    owner, path = module(tmp_path, monkeypatch, 'PAD = 4.\n', name='pad_source')
    mod, _ = module(tmp_path, monkeypatch, """from meltygui.model.derivatives_model import derivatives
import pad_source
from pad_source import PAD as inset
def app():
    size = inset + pad_source.PAD
    return derivatives()
""", name='pad_use')
    fields = _capture(mod.app)
    fields.size = 12.
    flush()
    assert fields.size == 12. and owner.PAD == mod.inset == 6.
    assert path.read_text() == 'PAD = 6.0\n'


@pytest.mark.parametrize('recorded', [False, True])
def test_switches_and_text_across_owners(tmp_path, monkeypatch, recorded):
    from test_app_save import module

    mod, path = module(tmp_path, monkeypatch, """from meltygui.model.derivatives_model import derivatives
MODE = "auto"
class Settings:
    class Editor:
        enabled = False
        label = ''
        other = False
def app():
    active = Settings.Editor.enabled
    caption = Settings.Editor.label
    mode = MODE
    flag = data['active']
    name = data['title']
    return derivatives()
""")
    mod.data = {'active': False, 'title': ''}
    fields = _capture(mod.app) if recorded else mod.app()
    assert fields.active is False and fields.caption == fields.name == ''
    fields.active = True
    fields.caption = '雪 "label"'
    fields.mode = 'manual'
    fields.flag = True
    fields.name = 'live'
    assert mod.data == {'active': True, 'title': 'live'}
    assert fields['Settings.Editor.enabled'] is True and mod.MODE == 'manual'
    assert mod.Settings.Editor.label == fields.caption
    flush()
    again = run_path(str(path))
    assert again['MODE'] == 'manual'
    editor = again['Settings'].Editor
    assert editor.enabled is True and editor.other is False and editor.label == '雪 "label"'
    assert 'live' not in path.read_text()


def test_switch_and_text_in_drawing_conditions_and_direct_calls(tmp_path, monkeypatch):
    from test_app_save import module

    mod, path = module(tmp_path, monkeypatch, """from meltygui import gui, imgui
class Settings:
    visible = True
    mode = 'simple'
    unused = False

@gui(width=570, height=370)
def app():
    if Settings.visible and Settings.mode == 'simple':
        imgui.get_window_draw_list().add_text(10., 10., (.9, .7, .2), 'Open')
""")
    _ = Source(path).tree
    host = Host(mod.app)
    try:
        fields = inspect(host, 'app', 15, 17)
        assert fields.visible is True and fields.mode == 'simple' and fields.text == 'Open'
        assert_unrelated(fields, 'unused')
        expand(host, 'app')
        assert nodes(host.cache, 'draw_bool') and nodes(host.cache, 'draw_str')
        fields.text = "L'été"
        fields.visible = False
        flush()
        assert mod.Settings.visible is False and '"L\'été"' in path.read_text()
        assert run_path(str(path))['Settings'].visible is False
    finally:
        host.close()


@pytest.mark.parametrize('view, argument', [('draw_button', '"Apply"'), ('draw_str', '"Apply"'), ('draw_bool', 'False')])
@pytest.mark.parametrize('floating', [False, True])
def test_switch_and_text_on_control_background(tmp_path, view, argument, floating):
    path = tmp_path / 'ui.py'
    app = scene(path, f"""
        from meltygui import gui
        from meltygui.rust import {view}
        @gui(width=550, height=320)
        def app():
            {view}({argument}, width=150, height=36, melty_window=floating)
    """, floating=floating)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, view, 4, 8)
        assert host.top_inspection.drawing.target[0][0] == 'add_rect_filled'
        assert fields.input_value == (False if view == 'draw_bool' else 'Apply')
        fields.input_value = True if view == 'draw_bool' else 'Save'
        flush()
        changed_arg = 'True' if view == 'draw_bool' else '"Save"'
        assert f'{view}({changed_arg}, width=150' in path.read_text()
    finally:
        host.close()


def test_switch_and_text_inside_formatted_label(tmp_path):
    path = tmp_path / 'status.py'
    app = scene(path, """
        from meltygui import gui, imgui
        class Options:
            name = "Gain"
            muted = False
        @gui(width=500, height=300)
        def app():
            imgui.text(f"{Options.name} {not Options.muted}")
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'app', 6, 7)
        assert fields.name == 'Gain' and fields.muted is False
        fields.name = 'Volume'
        fields.muted = True
        flush()
        text = path.read_text()
        assert 'name = "Volume"' in text and 'muted = True' in text
        assert 'f"{Options.name} {not Options.muted}"' in text
    finally:
        host.close()


def test_held_inspect_rows_use_source_when_its_first_read_lands(tmp_path, monkeypatch):
    from test_app_save import module

    from meltygui.model.source_binding_model import _sites

    mod, path = module(tmp_path, monkeypatch, """from meltygui.model.derivatives_model import derivatives
PAD = 4.
class Pen:
    thickness = 2.
def app():
    x = PAD
    y = Pen.thickness
    return derivatives()
""")
    file = Source(path).file
    sites = _sites(file)

    def loading():
        raise LookupError('Waiting for the edited source')

    with monkeypatch.context() as patch:
        patch.setattr(sites, 'refresh', loading)
        fields = _capture(mod.app)
        assert fields.x == 4. and fields.y == 2.
    fields.y = 3.
    fields.x = 6.
    flush()
    assert mod.PAD == 6. and mod.Pen.thickness == 3.
    assert 'PAD = 6.0' in path.read_text()
    assert 'thickness = 3.0' in path.read_text()


def test_inspect_toggles_writes_definition_not_drawing(tmp_path, monkeypatch):
    from test_app_save import module

    settings, path = module(tmp_path, monkeypatch, """class Toggles:
    class TextEditor:
        scope_guide_thickness = 1.0
        def_symbol_alpha = 1.0
""", name='inspect_toggles')
    view, main = module(tmp_path, monkeypatch, """from meltygui import gui, imgui
from inspect_toggles import Toggles

@gui(width=420, height=260)
def app():
    draw = imgui.get_window_draw_list()
    draw.add_line(10., 30., 200., 30., (.1, .6, .4), Toggles.TextEditor.scope_guide_thickness)
""", name='inspect_painter')
    before, drawing = path.read_text(), main.read_text()
    scope = Source(settings.Toggles.TextEditor)
    _ = scope.tree
    host = Host(view.app)
    try:
        fields = inspect(host, 'app', 60, 30)
        fields.scope_guide_thickness = 2.5
        fields.scope_guide_thickness = 3.5
        flush()
        assert settings.Toggles.TextEditor.scope_guide_thickness == 3.5
        assert scope['scope_guide_thickness'] == 3.5
        assert path.read_text() == before.replace('thickness = 1.0', 'thickness = 3.5')
        assert main.read_text() == drawing
        assert run_path(str(path))['Toggles'].TextEditor.scope_guide_thickness == 3.5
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
        recording = host.top_inspection.recording
        before = recording.events
        host.frame(rows=1000, alternate=True)
        assert names['totals'][-1] == sum(range(1000))
        fields = popup_fields(host)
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
            recording = host.top_inspection.recording
            before = recording.events
            host.cache.invalidate_node(host.top_inspection.node)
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
        expected = {
            'scale': 200., 'gain': .5, 'width': 50., 'lead': 25., 'wave': 10. * 0.8775825618903728, 'total': 6.,
            'x': 53.5, 'y': 26., 'some_value': 200., 'some_value_two': .5,
        }
        assert {key: fields[key] for key in expected} == expected
        assert 400. in fields.values()
        assert fields._fields['width'].gradient == {'scale': .25, 'gain': 200.}
        assert fields._fields['wave'].gradient['gain'] == pytest.approx(-4.79425538604203)
        # x is the last tuple appended: 1 * 3.5 + width, back to the caller's literal.
        fields.x = 60.
        assert changed(path, before) == [('some_value = 200.0', 'some_value = 226.0')]
    finally:
        recording.stop()
    assert not origin_model._active and origin_model._slot is None
    # A fresh call may recover these values, but must never return the previous recording.
    names['bar'](40., .5)
    fresh = asked['fields']
    assert fresh is not fields
    for key, expected in [('width', 10.), ('x', 13.5), ('total', 6.)]:
        if key in fresh:
            assert fresh[key] == expected
