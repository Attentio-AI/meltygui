"""Drive the ordinary collection controls over a private source file."""
import pytest
from editor_host import Host
from test_derivatives_plan import scene

from meltygui import Source
from meltygui.model.source_file_model import flush


@pytest.mark.parametrize('floating', [False, True])
def test_draw_any_in_decorated_view_keeps_the_callers_inputs(tmp_path, floating):
    frames = []
    path = tmp_path / 'math_usage.py'
    app = scene(path, """
        from meltygui import gui
        from meltygui.rust import draw_any

        @gui
        def draw_basic_view(scaler_one=1.0, scaler_two=1.0):
            factor_one = 102.01 * scaler_one
            factor_two = 198.950103 * scaler_two
            deltas = derivatives()
            draw_any(deltas)
            frames.append(dict(deltas))

        @gui
        def math_usage():
            some_value = 2.7555
            some_value_two = 3.1283064288
            draw_basic_view(some_value, some_value_two, melty_window=floating,
                            initial=dict(left=4, top=4, width=400, height=210))
    """, frames=frames, floating=floating)['math_usage']
    file = Source(path).file
    before = file.text
    host = Host(app, width=480., height=280.)
    try:
        # The text and the background tree can arrive in separate frames.
        if not frames[-1]:
            file.settle()
            file.land()
            host.frame()
        first = frames[-1]
        assert first['local'].left == 4 and first['local'].top == 4
        expected = {
            'scaler_one': 2.7555, 'scaler_two': 3.1283064288,
            'factor_one': 102.01 * 2.7555, 'factor_two': 198.950103 * 3.1283064288,
            'some_value': 2.7555, 'some_value_two': 3.1283064288,
        }
        cache = host.cache
        for factor in (102.01, 198.950103):
            key = next(k for k, v in first.items() if k.startswith('@') and v == factor)
            expected[key] = factor
        assert expected.items() <= first.items()
        for key, value in expected.items():
            row = host.field('draw_float', key)
            assert cache.invocations[row][0] == value
        x, y = cache.position(host.field('draw_float', 'scaler_one'))
        host.frame((x + 40, y + 8), True)
        for dx in (20, 40):
            host.frame((x + 40 + dx, y + 8), True)
            assert expected.keys() <= frames[-1].keys()
            assert {102.01, 198.950103} <= {v for k, v in frames[-1].items() if k.startswith('@')}
            assert frames[-1]['scaler_one'] == frames[-1]['some_value']
        host.frame((x + 80, y + 8), False)
        host.frame()
        last = frames[-1]
        edited = last['some_value']
        assert edited > 2.7555
        assert last['factor_one'] == pytest.approx(102.01 * edited)
        assert last['factor_two'] == 198.950103 * 3.1283064288
        assert file.text == before.replace('some_value = 2.7555', f'some_value = {edited}')
        count = len(frames)
        host.frame()
        assert len(frames) == count
    finally:
        host.close()
        flush()


@pytest.mark.parametrize(('cached', 'floating'), [(True, False), (True, True), (False, False)])
def test_window_default_and_shadowed_names_stay_editable(tmp_path, cached, floating):
    frames = []
    path = tmp_path / 'editor.py'
    app = scene(path, """
        from meltygui import gui
        from meltygui.rust import draw_any

        @gui
        def draw_cool_graph(some_input=1.0):
            factor_one = 116.2914 * some_input
            factor_two = 358.582317868431 * some_input
            deltas = derivatives()
            draw_any(deltas)
            frames.append(dict(deltas))

        @gui(use_cache=cached)
        def editor_window(some_input=1):
            factor_one = 116.2914 * some_input
            factor_two = 358.582317868431 * some_input
            draw_cool_graph(factor_one, melty_window=floating, initial=dict(width=480, height=260))
    """, frames=frames, cached=cached, floating=floating)['editor_window']
    file = Source(path).file
    before = file.text
    _ = file.tree
    host = Host(app, width=640., height=300.)
    try:
        first = frames[-1]
        expected = {
            'some_input': 116.2914,
            'factor_one': 116.2914 * 116.2914,
            'factor_two': 358.582317868431 * 116.2914,
            'editor_window.factor_one': 116.2914,
            'editor_window.some_input': 1,
        }
        cache = host.cache
        assert expected.items() <= first.items()
        x, y = cache.position(host.field('draw_int', 'editor_window.some_input'))
        host.frame((x + 32, y + 8), True)
        host.frame((x + 52, y + 8), True)
        host.frame((x + 72, y + 8), True)
        host.frame((x + 72, y + 8), False)
        host.frame()
        last = frames[-1]
        assert expected.keys() <= last.keys()
        edited = last['editor_window.some_input']
        assert edited > 1
        assert last['some_input'] == last['editor_window.factor_one'] == 116.2914 * edited
        assert last['factor_two'] == 358.582317868431 * last['some_input']
        assert file.text == before.replace('editor_window(some_input=1)', f'editor_window(some_input={edited})')
    finally:
        host.close()
        flush()


@pytest.mark.parametrize('floating', [False, True])
def test_drag_inspected_dict_entry_and_idle(tmp_path, floating):
    path = tmp_path / 'levels.py'
    rows = []
    app = scene(path, """
        from meltygui import gui
        from meltygui.rust import draw_any

        @gui
        def bar(gain):
            width = 200 * gain
            fields = derivatives()
            draw_any(fields)
            rows.append(dict(fields))

        @gui
        def mixer():
            levels = {"left": 0.5, "right": 0.5}
            bar(levels["right"], melty_window=floating,
                initial=dict(left=4, top=4, width=400, height=190))
    """, rows=rows, floating=floating)['mixer']
    file = Source(path).file
    before = file.text
    _ = file.tree
    host = Host(app, width=480., height=260.)
    try:
        cache = host.cache
        assert rows[-1]['levels["right"]'] == rows[-1]['gain'] == 0.5
        x, y = cache.position(host.field('draw_float', 'gain'))
        for delta, down in [(0, True), (20, True), (40, True), (40, False)]:
            host.frame((x + 32 + delta, y + 8), down)
        host.frame()
        edited = rows[-1]['gain']
        assert edited > 0.5 and rows[-1]['width'] == 200 * edited
        assert file.text == before.replace('"right": 0.5', f'"right": {edited}')
        count = len(rows)
        host.frame()
        assert len(rows) == count
    finally:
        host.close()
        flush()


def test_dict_parameter_in_both_panes_and_next_frame(tmp_path):
    frames = {}
    path = tmp_path / 'channels.py'
    app = scene(path, """
        from meltygui import gui, columns
        from meltygui.rust import draw_any

        @gui
        def bar(gain, name):
            width = gain * 400
            d = derivatives()
            draw_any(d)
            frames[name] = width, dict(d)

        @gui
        def mixer(levels):
            left, right = columns(2)
            with left:
                bar(levels["left"], name="left")
            with right:
                bar(levels["right"], name="right")
    """, frames=frames)['mixer']
    file = Source(path).file
    _ = file.tree
    before = file.text
    levels = {'left': 0.5, 'right': 0.5}
    host = Host(app, levels=levels, width=720., height=200.)
    try:
        assert frames['right'][1]['levels["right"]'] == frames['left'][1]['levels["left"]'] == .5
        cache = host.cache
        x, y = cache.position(host.field('draw_float', 'levels["right"]'))
        for delta, down in [(0, True), (20, True), (40, True), (40, False)]:
            host.frame((x + 32 + delta, y + 8), down)
        host.frame()
        assert levels['right'] > .5 and frames['right'][0] == levels['right'] * 400
        assert levels['left'] == .5 and frames['left'][0] == 200
        assert file.text == before
    finally:
        host.close()
        flush()


@pytest.mark.parametrize('floating', [False, True])
def test_tuple_picker_and_point_use_normal_controls(tmp_path, floating):
    path = tmp_path / 'colors.py'
    frames = []
    app = scene(path, """
        from meltygui import gui
        from meltygui.rust import draw_any

        @gui
        def palette():
            color = (0.2, 0.7, 1.5, 0.8)
            point = (20, 30)
            fields = derivatives()
            draw_any(fields, expand=2)
            frames.append(dict(fields))

        @gui
        def app():
            palette(melty_window=floating, initial=dict(left=4, top=4, width=450, height=260))
    """, frames=frames, floating=floating)['app']
    file = Source(path).file
    _ = file.tree
    host = Host(app, width=640., height=540.)
    try:
        cache = host.cache

        assert frames[-1]['color'] == (.2, .7, 1.5, .8)
        assert cache.invocations[host.field('draw_int', 'point', 1)][0] == 30
        x, y = cache.position(host.field('draw_int', 'point', 0))
        for dx, down in [(0, True), (24, True), (24, False)]:
            host.frame((x + 30 + dx, y + 8), down)
        host.frame()
        assert frames[-1]['point'][0] > 20 and frames[-1]['point'][1] == 30
        x, y = cache.position(host.field('draw_color', 'color'))
        host.click(x + 12, y + 9)
        host.frame()
        picker, = (n for n, r in cache.records.items() if r[2].__name__ == 'draw_color_picker')
        x, y = cache.position(picker)
        host.click(x + 60, y + 85)
        host.frame()
        color = frames[-1]['color']
        assert color[:3] != (.2, .7, 1.5) and color[3] == .8
        assert f'color = {color}' in file.text
        count = len(frames)
        host.frame()
        assert len(frames) == count
    finally:
        host.close()
        flush()


@pytest.mark.parametrize(('cached', 'floating'), [(True, False), (True, True), (False, False)])
def test_framework_names_follow_their_written_defaults(tmp_path, cached, floating):
    path = tmp_path / 'defaults.py'
    frames = []
    app = scene(path, """
        from meltygui import gui

        @gui(use_cache=cached)
        def panel(tint=(0.0, 0.0, 0.0, 1.0), not_tint=(0.0, 0.0, 0.0, 1.0),
                  min_width=24.0, content_offset=(1.0, 2.0)):
            frames.append(derivatives())

        @gui
        def app():
            panel(melty_window=floating)
    """, cached=cached, floating=floating, frames=frames)['app']
    file = Source(path).file
    _ = file.tree
    before = file.text
    host = Host(app, width=460., height=260.)
    try:
        fields = frames[-1]
        assert fields.tint == fields.not_tint == (0., 0., 0., 1.)
        assert fields.min_width == 24. and fields.content_offset == (1., 2.)
        fields.tint = (-.2, .4, 1.5, .75)
        assert fields.not_tint == (0., 0., 0., 1.)
        assert file.text == before.replace('tint=(0.0, 0.0, 0.0, 1.0)', 'tint=(-0.2, 0.4, 1.5, 0.75)', 1)
    finally:
        host.close()
        flush()


@pytest.mark.parametrize('cached', [True, False])
@pytest.mark.parametrize('owner', ['caller', 'initial', 'decorator'])
def test_overridden_tint_does_not_bind_equal_default(tmp_path, cached, owner):
    path = tmp_path / 'overrides.py'
    frames = []
    options = {'tint': (0.1, 0.2, 0.3)}
    app = scene(path, """
        from meltygui import gui

        @gui(use_cache=cached, **options)
        def panel(tint=(0.1, 0.2, 0.3)):
            frames.append(dict(derivatives()))
    """, frames=frames, cached=cached, options=options if owner == 'decorator' else {})['panel']
    _ = Source(path).tree
    arguments = {'caller': options, 'initial': {'initial': options}, 'decorator': {}}[owner]
    host = Host(app, width=320., height=100., **arguments)
    try:
        fields, = frames
        assert fields['tint'] == fields['defaults'].tint == options['tint']
        assert path.read_text().count('tint=(0.1, 0.2, 0.3)') == 1
    finally:
        host.close()


@pytest.mark.parametrize('arguments', [{'gain': 1.0}, {'initial': {'gain': 1.0}}])
def test_supplied_or_saved_input_does_not_bind_an_equal_default(tmp_path, arguments):
    frames = []
    path = tmp_path / 'override.py'
    app = scene(path, """
        from meltygui import gui

        @gui
        def panel(gain=1.0):
            bias = 2.0
            total = gain + bias
            frames.append(dict(derivatives()))
    """, frames=frames)['panel']
    _ = Source(path).tree
    host = Host(app, width=320., height=100., **arguments)
    try:
        fields, = frames
        assert (fields['gain'], fields['bias'], fields['total']) == (1., 2., 3.)
        assert fields['defaults'].gain == 1.0
        if 'initial' in arguments:
            fields['local'].gain = 2.
            assert host.cache.states[next(iter(host.cache.root_ids))].gain == 2.
        assert 'def panel(gain=1.0)' in path.read_text()
    finally:
        host.close()
