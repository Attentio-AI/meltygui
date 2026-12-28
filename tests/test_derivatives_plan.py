"""Discover from live frames, write only to temporary modules."""
from runpy import run_path
from textwrap import dedent
from types import SimpleNamespace

import pytest

from meltygui import Expression, Source
from meltygui.model.derivatives_model import _plan, derivatives
from meltygui.model.source_file_model import flush


def scene(path, text, **names):
    path.write_text(dedent(text))
    return run_path(str(path), init_globals=dict(derivatives=derivatives, **names))


def assert_unbound(fields, **values):
    """An unresolved read may remain visible, but must not acquire another input's write target."""
    for name, value in values.items():
        if name in fields:
            assert fields[name] == value
            assert not fields._editable(name)
            with pytest.raises(ValueError):
                fields[name] = value + 1


def test_plan_reuse_across_files_and_after_write(tmp_path, monkeypatch):
    demo = """
        from meltygui.model.derivatives_model import derivatives

        def app():
            some_value = 200.0
            some_value_two = 0.5
            return bar(some_value, some_value_two)

        def bar(scale, gain):
            width = scale * gain * gain
            right = width + 12
            return derivatives()
    """
    a, b = tmp_path / 'a.py', tmp_path / 'b.py'
    app = scene(a, demo)['app']
    other = scene(b, demo)['app']
    Source({})
    _plan.cache_clear()

    def forbidden(*args, **kwargs):
        pytest.fail('Discovery or writeback compiled Python')

    with monkeypatch.context() as patch:
        patch.setattr('builtins.compile', forbidden)
        first = app()
        second = other()
        assert _plan.cache_info().misses == 2
        assert _plan.cache_info().hits == 2
        expected = {'scale': 200., 'gain': .5, 'some_value': 200., 'some_value_two': .5, 'width': 50., 'right': 62.}
        assert expected.items() <= first.items()
        assert any(k.startswith('@') and v == 12 for k, v in first.items())
        assert isinstance(first._fields['width'], Expression)
        assert first._fields['width'].gradient == {'scale': .25, 'gain': 200.}
        first.width = 100
        assert first.width == 100 and first.right == 112
        assert first.some_value == first.scale and first.some_value_two == first.gain
        assert second.width == 50
        assert app().width == 100 and other().width == 50
    flush()
    assert run_path(str(a))['app']().width == 100
    assert b.read_text() == dedent(demo)


def test_live_owners_follow_the_solver_and_preserve_cells(tmp_path, monkeypatch):
    """Any fitting input may win when several can reach a target."""
    app = scene(tmp_path / 'owners.py', """
        def make(gain):
            def bar():
                amount = gain * 100.
                return derivatives(), amount
            return bar, lambda: gain

        def draw(a=3., *, rgb=(.2, .3, .4)):
            x = .5
            y = .5
            return derivatives(), (a, rgb, x, y)

        def call():
            return draw()
    """)
    first, shared = app['make'](.5)
    other, _ = app['make'](.5)
    draw, call = app['draw'], app['call']
    fields, before = call()
    with monkeypatch.context() as patch:
        patch.setattr('builtins.compile', lambda *a, **kw: pytest.fail('Compiled Python during a live edit'))
        fields.a = 6.
        fields.rgb = (2., -.5, .4)
        fields.x = .875
        assert before == (3., (.2, .3, .4), .5, .5)
        assert call()[1] == (6., (2., -.5, .4), .875, .5)
        assert draw(3.)[1][0] == 3.
        live, _ = first()
        live.gain = .8
        assert first()[1] == 80. and shared() == .8 and other()[1] == 50.
    flush()


def test_shared_definition_and_independent_captures(tmp_path):
    """Callbacks can share code or have separate copies with the same literal."""
    app = scene(tmp_path / 'factory.py', """
        def make(gain):
            def draw():
                scale = 100.
                edge = scale * gain
                return derivatives(), edge
            return draw
    """)
    first = app['make'](.5)
    second = app['make'](.5)
    a, _ = first()
    b, _ = second()
    a.scale = 120.
    assert first()[1] == second()[1] == 60.
    b.gain = .25
    assert first()[1] == 60. and second()[1] == 30.
    flush()


def test_call_sites_keep_equal_values_separate_and_aliases_together(tmp_path):
    app = scene(tmp_path / 'sites.py', """
        def diff(left, *, right):
            total = left + right
            return derivatives()

        def app():
            x = 0.5
            y = 0.5
            one = diff(x, right=y)
            two = diff(y, right=y)
            return one, two
    """)['app']
    one, two = app()
    one.left = 2.
    assert one.x == 2 and one.y == .5 and two.total == 1.
    two.total = 4.
    assert one.y == two.left == two.right == 2.
    flush()


def test_positional_only_input_owns_edit_despite_same_named_keyword(tmp_path):
    path = tmp_path / 'positional.py'
    app = scene(path, """
        def bar(x, /, **kw):
            width = 100 * x
            return derivatives()

        def app():
            shared = 1.0
            extra = 1.0
            return bar(shared, x=extra)
    """)['app']
    before = path.read_text()
    source = app()
    source.x = 2
    flush()
    assert path.read_text() == before.replace('shared = 1.0', 'shared = 2')
    assert run_path(str(path), init_globals={'derivatives': derivatives})['app']().width == 200


def test_chain_across_files_and_keyword_order(tmp_path):
    bar = scene(tmp_path / 'bar.py', """
        def bar(scale, gain):
            width = -scale * gain ** 2
            return derivatives()
    """)['bar']
    app = scene(tmp_path / 'app.py', """
        def relay(value, fraction):
            return bar(gain=fraction, scale=value / 2)

        def app():
            côté = 20.0
            unused = 20.0
            return relay(côté, 0.5)
    """, bar=bar)['app']
    source = app()
    expected = {'côté': 20., 'value': 20., 'fraction': .5, 'scale': 10., 'gain': .5, 'width': -2.5}
    assert expected.items() <= source.items()
    if 'unused' in source:
        assert source.metadata('unused', result='width').usage == 'unused'
    assert sum(k.startswith('@') and v == 2 for k, v in source.items()) >= 2
    source.width = -5.
    assert source.côté == 40 and source.scale == 20
    flush()
    assert 'côté = 40.0' in (tmp_path / 'app.py').read_text()


def test_string_and_bool_arguments_locals_and_defaults(tmp_path):
    path = tmp_path / 'labels.py'
    app = scene(path, """
        def entry(label, active=True, *, note=''):
            copy = label
            enabled = False
            suffix = '!'
            return derivatives()

        def app():
            return entry("old"), entry('old', False, note="old")
    """)['app']
    default, explicit = app()
    assert default.active is True and default.note == ''
    explicit.copy = "it's snowing"
    explicit.active = True
    explicit.note = '雪'
    default.active = False
    default.note = 'title'
    default.enabled = True
    assert explicit.enabled is True and default.label == 'old'
    flush()
    text = path.read_text()
    assert "active=False, *, note='title'" in text
    assert 'entry("old"), entry("it\'s snowing", True, note="雪")' in text
    assert 'enabled = True' in text


def test_omitted_inputs_use_literal_defaults(tmp_path):
    path = tmp_path / 'defaults.py'
    calls = scene(path, """
        def measure(amount=2.0, /, *, gain=-3.0):
            total = amount * gain
            return derivatives()

        def omitted():
            return measure()

        def explicit():
            value = 2.0
            return measure(value, gain=-3.0)

        def unknown():
            return measure(float('2.0'), gain=-3.0)
    """)
    before = path.read_text()
    try:
        other = calls['unknown']()
        assert_unbound(other, amount=2.)
        supplied = calls['explicit']()
        supplied.amount = 4.0
        assert supplied.value == 4.0
        defaults = calls['omitted']()
        assert (defaults.amount, defaults.gain, defaults.total) == (2., -3., -6.)
        defaults.gain = -5.
        assert defaults.total == -10.
    finally:
        flush()
    assert path.read_text() == before.replace('value = 2.0', 'value = 4.0').replace('*, gain=-3.0', '*, gain=-5.0')


def test_omitted_argument_at_a_guarded_entry_point(tmp_path):
    data = scene(tmp_path / 'guard.py', """
        def inspect_gain(gain=2.0):
            return derivatives()
        if enabled:
            result = inspect_gain()
    """, enabled=True)
    assert data['result'].gain == 2.0


def test_same_named_definitions_never_edit_each_others_defaults(tmp_path):
    path = tmp_path / 'two_defs.py'
    call = scene(path, """
        def scale(gain=2.0):
            return derivatives()

        def scale(gain=2.0):
            return derivatives()

        def call():
            return scale()
    """)['call']
    before = path.read_text()
    source = call()
    source.gain = 3.
    flush()
    first, _, rest = before.rpartition('gain=2.0')
    assert path.read_text() == first + 'gain=3.0' + rest


def test_caller_collisions_use_function_names(tmp_path):
    path = tmp_path / 'names.py'
    app = scene(path, """
        def graph(some_input):
            factor_one = 3 * some_input
            return derivatives()

        def editor_window():
            some_input = 2.0
            factor_one = 1.0 * some_input
            return graph(factor_one)
    """)['editor_window']
    values = app()
    assert (values.some_input, values.factor_one) == (2., 6.)
    assert (values['editor_window.some_input'], values['editor_window.factor_one']) == (2., 2.)
    values['editor_window.some_input'] = 4.
    assert values.some_input == values['editor_window.factor_one'] == 4.
    assert values.factor_one == 12.
    flush()


def test_first_inspection_after_inserting_equal_assignments(tmp_path):
    path = tmp_path / 'move.py'
    app = scene(path, """
        def app():
            left = 0.5
            width = 200 * left
            return derivatives()
    """)['app']
    new = path.read_text().replace('left =', 'gain = 0.5\n    left =').replace('width =', 'other = 200 * left\n    width =')
    path.write_text(new)
    source = app()
    source.left = 0.75
    source.width = 180
    flush()
    assert path.read_text() == new.replace('left = 0.5', 'left = 0.75').replace('width = 200', 'width = 240.0')


def test_renamed_or_changed_calculation_cannot_write(tmp_path):
    path = tmp_path / 'changed.py'
    app = scene(path, """
        def app():
            left = 0.5
            width = 200 * left
            return derivatives()
    """)['app']
    held = app()
    doc = Source(path).file
    doc.text = doc.text.replace('200 *', '200 +')
    with pytest.raises(ValueError):
        held.width = 80
    assert_unbound(app(), width=100.)
    doc.text = doc.text.replace('left =', 'gain =')
    with pytest.raises(ValueError):
        held.left = 0.7
    assert_unbound(app(), left=.5, width=100.)
    flush()


def test_dict_leaf_through_caller_aliases_and_subscripts(tmp_path):
    path = tmp_path / 'mixer.py'
    app = scene(path, """
        def bar(gain):
            width = 200 * gain
            return derivatives()

        def mixer(levels):
            a = bar(levels["left"])
            b = bar(gain=levels["right"])
            return a, b

        def app():
            gains = {"left": 0.5, "right": 0.5}
            return mixer(gains)
    """)['app']
    before = path.read_text()
    left, right = app()
    assert right['levels["right"]'] == right.gain == 0.5
    if 'levels["left"]' in right:
        assert right.metadata('levels["left"]', result='width').usage == 'unused'
    right.gain = 0.6
    assert left.width == 100 and right.width == 120
    flush()
    assert path.read_text() == before.replace('"right": 0.5', '"right": 0.6')


def test_nested_dict_inputs_share_the_original_literal(tmp_path):
    path = tmp_path / 'nested.py'
    app = scene(path, """
        def app():
            levels = {3: {"right": 0.5}}
            link = levels
            gain = link[3]["right"]
            total = levels[3]["right"] + gain
            return derivatives()
    """)['app']
    before = path.read_text()
    source = app()
    source.total = 4
    assert source.gain == source['levels[3]["right"]'] == 2
    flush()
    assert path.read_text() == before.replace('0.5', '2.0')


def test_runtime_dict_mutates_in_place_and_opaque_read_keeps_other_arguments(tmp_path):
    path = tmp_path / 'runtime.py'
    mixer = scene(path, """
        def bar(scale, gain):
            width = scale * gain
            return derivatives()

        def mixer(levels):
            scale = 200
            return bar(scale, levels["right"])
    """)['mixer']
    before = path.read_text()
    state = SimpleNamespace(levels={'left': 0.5, 'right': 0.5})
    levels = state.levels
    result = mixer(state.levels)
    result.gain = 0.6
    assert levels == {'left': 0.5, 'right': 0.6}
    assert result.width == 120
    del levels['right']
    with pytest.raises(ValueError):
        result.gain = 1.
    assert 'right' not in levels

    class Count(dict):
        calls = 0

        def __getitem__(self, key):
            self.calls += 1
            return super().__getitem__(key)

    custom = Count(right=.5)
    partial = mixer(custom)
    assert partial.scale == 200 and custom.calls == 1
    assert_unbound(partial, gain=.5)
    assert custom.calls == 1 and custom == {'right': .5}
    flush()
    assert path.read_text() == before


def test_inspected_named_value_survives_an_unrelated_insertion(tmp_path):
    path = tmp_path / 'moving.py'
    app = scene(path, """
        def app():
            left = 0.5
            return derivatives()
    """)['app']
    source = app()
    file = Source(path).file
    new = file.text.replace('left =', 'gain = 0.5\n    left =')
    file.text = new
    source.left = .7
    flush()
    assert path.read_text() == new.replace('left = 0.5', 'left = 0.7')


def test_equal_dict_cannot_replace_an_alias_or_forwarded_parameter(tmp_path):
    path = tmp_path / 'forwarded.py'
    app = scene(path, """
        def bar(gain):
            return derivatives()

        def mixer(levels):
            return bar(levels['right'])

        def app():
            left = {'right': 0.5}
            next = {'right': 0.5}
            link = left
            return mixer(link)
    """)['app']
    doc = Source(path).file
    before = doc.text
    doc.text = before.replace('link = left', 'link = next')
    assert_unbound(app(), gain=.5)
    doc.text = before.replace('mixer(link)', 'mixer(next)')
    assert_unbound(app(), gain=.5)
    flush()


def test_nested_bar_and_module_caller_keep_the_dictionary_key(tmp_path):
    path = tmp_path / 'nested_bar.py'
    data = scene(path, """
        def app():
            def bar(gain):
                return derivatives()
            levels = {'left': .5, 'right': .5}
            return bar(levels['right'])

        def meter(gain):
            return derivatives()
        settings = {'left': .5, 'right': .5}
        top = meter(settings['left'])
    """)
    before = path.read_text()
    data['app']().gain = .8
    data['top'].gain = .6
    flush()
    expected = before.replace("'right': .5", "'right': 0.8", 1)
    assert path.read_text() == expected.replace("settings = {'left': .5", "settings = {'left': 0.6")


def test_call_after_widening_an_earlier_literal_uses_current_offsets(tmp_path):
    path = tmp_path / 'wider.py'
    app = scene(path, """
        def bar(gain):
            return derivatives()

        def app():
            a = bar(0.5)
            return a, bar(0.5)
    """)['app']
    before = path.read_text()
    first, _ = app()
    first.gain = 120.0
    _, second = app()
    second.gain = 0.6
    flush()
    assert path.read_text() == before.replace('a = bar(0.5)', 'a = bar(120.0)').replace('a, bar(0.5)', 'a, bar(0.6)')


def test_argument_with_an_equal_replacement_is_no_longer_the_same_call(tmp_path):
    path = tmp_path / 'redirect.py'
    app = scene(path, """
        def bar(gain):
            return derivatives()

        def app():
            left = 0.5
            next = 0.5
            return bar(left)
    """)['app']
    path.write_text(path.read_text().replace('bar(left)', 'bar(next)'))
    assert_unbound(app(), gain=.5)


def test_reordered_calls_keep_the_named_assignment(tmp_path):
    path = tmp_path / 'owners.py'
    app = scene(path, """
        def bar(gain):
            return derivatives()

        def app():
            left = bar(0.5)
            next = bar(0.5)
            return left, next
    """)['app']
    current = path.read_text().replace('left = bar(0.5)\n    next', 'next = bar(0.5)\n    left')
    path.write_text(current)
    left, _ = app()
    left.gain = 0.9
    flush()
    assert path.read_text() == current.replace('left = bar(0.5)', 'left = bar(0.9)')


def test_equal_inline_arguments_with_different_channels_cannot_trade_places(tmp_path):
    path = tmp_path / 'channels.py'
    app = scene(path, """
        def bar(channel, gain):
            return derivatives()

        def app():
            return bar("left", .5), bar("right", .5)
    """)['app']
    path.write_text(path.read_text().replace('"left", .5), bar("right"', '"right", .5), bar("left"'))
    for result in app():
        assert_unbound(result, gain=.5)


def test_repeated_call_cannot_adopt_an_inserted_equal_argument(tmp_path):
    path = tmp_path / 'calls.py'
    app = scene(path, """
        def bar(gain):
            return derivatives()

        def app():
            return bar(0.5), bar(0.5)
    """)['app']
    first, second = app()
    assert first.gain == second.gain == 0.5
    doc = Source(path).file
    doc.text = doc.text.replace('return bar', 'return bar(0.5), bar')
    with pytest.raises(ValueError):
        second.gain = 0.75
    for row in app():
        assert_unbound(row, gain=.5)
    flush()


def test_tuple_fields_callers_and_negative_indices(tmp_path):
    path = tmp_path / 'colors.py'
    scene_data = scene(path, """
        def paint(color):
            alpha = color[-1]
            intensity = color[1] * 2
            return derivatives()

        def app():
            palette = {"a": (0.5, 0.5, 1.5, 0.8), "b": (0.5, 0.5, 1.5, 0.8)}
            return paint(palette["b"])
    """)
    before = path.read_text()
    fields = scene_data['app']()
    assert fields.color == fields['palette["b"]'] == (.5, .5, 1.5, .8)
    assert fields.alpha == .8 and fields.intensity == 1
    fields.intensity = 4.
    assert fields.color == (.5, 2., 1.5, .8)
    fields.color = (-.1, .75, 2., .4)
    assert fields.alpha == .4 and fields.intensity == 1.5
    flush()
    assert path.read_text() == before.replace('"b": (0.5, 0.5, 1.5, 0.8)', '"b": (-0.1, 0.75, 2.0, 0.4)')


def test_calculated_tuple_and_unpacking_keep_their_origins(tmp_path):
    path = tmp_path / 'shade.py'
    app = scene(path, """
        def app():
            gain = 0.5
            color = (gain, gain * 0.5, 1.0)
            brightness = color[0] * 2
            point = (10, 20)
            x, y = point
            bounds = (point, (y, x))
            return derivatives()
    """)['app']
    before = path.read_text()
    fields = app()
    fields.gain = .8
    assert fields.color == (.8, .4, 1.) and fields.brightness == 1.6
    fields.brightness = 1.2
    assert fields.gain == .6 and fields.color == (.6, .3, 1.)
    fields.y = 35
    assert fields.point == (10, 35) and fields.bounds == ((10, 35), (35, 10))
    fields.bounds = ((12, 40), (40, 12))
    assert fields.x == 12 and fields.y == 40
    flush()
    assert path.read_text() == before.replace('gain = 0.5', 'gain = 0.6').replace('(10, 20)', '(12, 40)')


def test_tuple_projection_shared_channels_and_coupled_outputs(tmp_path):
    path = tmp_path / 'shared.py'
    app = scene(path, """
        def app():
            gain = 0.5
            gray = (gain, gain, gain)
            a = 1.0
            b = 2.0
            pair = (a + b, a - b)
            return derivatives()
    """)['app']
    fields = app()
    fields.gray = (1., 0., 0.)
    assert fields.gray == pytest.approx((1 / 3,) * 3) and fields.gain == pytest.approx(1 / 3)
    fields.pair = (7., 3.)
    assert (fields.a, fields.b) == pytest.approx((5., 2.))
    fields.pair = (3., -1.)
    assert (fields.a, fields.b) == pytest.approx((1., 2.))
    flush()
    assert 'gray = (gain, gain, gain)' in path.read_text()


def test_tuples_in_signatures_inline_arguments_and_aliases(tmp_path):
    path = tmp_path / 'position.py'
    data = scene(path, """
        def point(position=(2, 3)):
            x = position[0]
            return derivatives()

        def app():
            start = 4.0
            return point(), point((2, 3)), point(position=(start, start * 2))
    """)
    default, explicit, computed = data['app']()
    assert computed.position == (4., 8.)
    explicit.position = (8, 9)
    default.x = -1
    computed.x = 6.
    assert computed.position == (6., 12.)
    flush()
    assert 'position=(-1, 3)' in path.read_text()
    assert 'point((8, 9))' in path.read_text()


def test_live_dictionary_tuple_replaced_once_without_editing_code(tmp_path):
    path = tmp_path / 'runtime_palette.py'
    mixer = scene(path, """
        def mixer(palette):
            ink = palette["ink"]
            alpha = palette["ink"][-1]
            return derivatives()
    """)['mixer']
    before = path.read_text()
    state = SimpleNamespace(colors={'ink': (0.2, 0.7, 1.5, 0.8)})
    fields = mixer(state.colors)
    fields.ink = (.4, .3, 2., 1.)
    assert state.colors['ink'] == fields.ink == (.4, .3, 2., 1.)
    fields.alpha = .25
    assert state.colors['ink'] == fields.ink == (.4, .3, 2., .25)
    state.colors['ink'] = (1., 0., 0.)
    with pytest.raises(ValueError):
        fields.alpha = .3
    flush()
    assert path.read_text() == before


def test_nested_unpacking_and_unparenthesized_tuples(tmp_path):
    path = tmp_path / 'unpack.py'
    app = scene(path, """
        def app():
            bounds = ((1, 2), (3, 4))
            (x, y), (a, b) = bounds
            corner = x, b
            return derivatives()
    """)['app']
    before = path.read_text()
    fields = app()
    assert fields.corner == (1, 4)
    fields.corner = (5, 8)
    assert fields.bounds == ((5, 2), (3, 8))
    flush()
    assert path.read_text() == before.replace('((1, 2), (3, 4))', '((5, 2), (3, 8))')


def test_held_tuple_follows_its_name_beside_a_string_tuple(tmp_path):
    path = tmp_path / 'moving_colors.py'
    app = scene(path, """
        def app():
            ink = (.5, .5, .5)
            label = ("green", 0.5)
            empty = ()
            return derivatives()
    """)['app']
    fields = app()
    assert (fields.ink, fields.label, fields.empty) == ((.5, .5, .5), ('green', .5), ())
    doc = Source(path).file
    moved = doc.text.replace('ink =', 'sky = (.5, .5, .5)\n    ink =')
    doc.text = moved
    fields.ink = (.5, .6, .5)
    flush()
    assert path.read_text() == moved.replace('ink = (.5, .5, .5)', 'ink = (.5, 0.6, .5)')


def test_live_limits_and_powers_without_a_window(tmp_path):
    from math import log

    path = tmp_path / 'limits.py'
    app = scene(path, """
        SCALE = 2.
        def app():
            radius = 3.
            power = 2.
            capped = min(32., max(12., SCALE * radius ** power))
            return derivatives()
    """)['app']
    _ = Source(path).tree
    fields = app()
    assert fields.capped == 18.
    assert fields.SCALE == 2. and 12. in fields.values() and 32. in fields.values()
    slopes = fields._fields['capped'].gradient
    assert slopes['power'] == pytest.approx(18. * log(3.))
    assert slopes['radius'] == 12.
    fields.power = 1.
    assert fields.capped == 12.
    fields.capped = 8.
    assert fields.capped == pytest.approx(8.)
    flush()


def test_tuple_best_fit_handles_an_unreachable_component(tmp_path):
    path = tmp_path / 'nonlinear.py'
    app = scene(path, """
        def app():
            radius = 2.0
            height = 2.0
            shape = (radius ** 2, height)
            return derivatives()
    """)['app']
    source = app()
    source.shape = (-1., 4.)
    assert source.shape == pytest.approx((0., 4.), abs=1e-10)
    flush()
    assert 'radius ** 2' in path.read_text()


def test_moved_unpacking_still_tracks_the_named_tuple(tmp_path):
    path = tmp_path / 'moved.py'
    app = scene(path, """
        def app():
            point = (2, 2)
            x, y = point
            return derivatives()
    """)['app']
    changed = path.read_text().replace('point =', 'extra = (2, 2)\n    point =')
    path.write_text(changed)
    fields = app()
    fields.y = 4
    flush()
    assert path.read_text() == changed.replace('point = (2, 2)', 'point = (2, 4)')


def test_plain_class_inputs_without_a_recorder(tmp_path):
    from meltygui.core.runtime.toggles import Toggles

    path = tmp_path / 'settings.py'
    app = scene(path, """
        class Theme:
            class Editor:
                width = 2.
                other = 2.
                tint = (.5, .5, 1.2)

        def frame():
            size = Toggles.TextEditor.scope_guide_thickness
            width = Theme.Editor.width
            color = Theme.Editor.tint
            twice = Theme.Editor.width * 2.
            return derivatives()
    """, Toggles=Toggles)
    before = path.read_text()
    fields = app['frame']()
    assert fields.size == fields['Toggles.TextEditor.scope_guide_thickness'] == Toggles.TextEditor.scope_guide_thickness
    assert fields._fields['twice'].gradient['Theme.Editor.width'] == 2.
    fields['Theme.Editor.width'] = 3.
    fields.color = (-.25, .5, 2.)
    editor = app['Theme'].Editor
    assert fields.width == editor.width == 3. and fields.twice == 6.
    assert editor.other == 2. and editor.tint == (-.25, .5, 2.)
    flush()
    assert path.read_text() == before.replace('width = 2.', 'width = 3.0').replace('(.5, .5, 1.2)', '(-0.25, .5, 2.0)')
    app['Theme'].Editor = type('Other', (), {'width': 3.})
    with pytest.raises(ValueError):
        fields.width = 10.
    assert app['Theme'].Editor.width == editor.width == 3.


def test_class_replacement_cannot_own_an_earlier_read(tmp_path):
    app = scene(tmp_path / 'replace.py', """
        class Theme:
            class Editor:
                width = 4.

        class Other:
            width = 4.

        def frame():
            size = Theme.Editor.width
            Theme.Editor = Other
            return derivatives()
    """)
    assert_unbound(app['frame'](), size=4., **{'Theme.Editor.width': 4.})


@pytest.mark.parametrize('call', ['refresh()', 'refresh(*args)'])
def test_standalone_class_read_before_helper_has_no_owner(tmp_path, call):
    app = scene(tmp_path / 'refresh.py', f"""
        class Theme:
            class Editor:
                width = 4.

        class Other:
            width = 4.

        calls = []
        args = ()

        def refresh():
            calls.append(1)
            Theme.Editor = Other

        def frame():
            padding = 2.
            size = Theme.Editor.width
            twice = 2 * Theme.Editor.width
            {call}
            return derivatives()
    """)
    previous = app['Theme'].Editor
    fields = app['frame']()
    assert fields.padding == 2.
    assert_unbound(fields, size=4., twice=8., **{'Theme.Editor.width': 4.})
    fields.padding = 3.
    flush()
    assert 'padding = 3.0' in (tmp_path / 'refresh.py').read_text()
    assert app['calls'] == [1]
    assert previous.width == app['Other'].width == 4.


def test_standalone_class_read_after_helper_uses_new_owner(tmp_path):
    app = scene(tmp_path / 'reread.py', """
        class Theme:
            class Editor:
                width = 4.

        class Other:
            width = 4.

        def refresh():
            Theme.Editor = Other

        def frame():
            before = Theme.Editor.width
            refresh()
            after = Theme.Editor.width
            return derivatives()
    """)
    previous = app['Theme'].Editor
    fields = app['frame']()
    assert_unbound(fields, before=4.)
    fields.after = 7.
    assert_unbound(fields, before=4.)
    assert fields['Theme.Editor.width'] == app['Other'].width == 7.
    assert previous.width == 4.


def test_standalone_class_input_replaced_in_callee(tmp_path):
    app = scene(tmp_path / 'caller.py', """
        class Theme:
            class Editor:
                width = 4.

        class Other:
            width = 4.

        def refresh():
            Theme.Editor = Other

        def draw(size):
            refresh()
            return derivatives()

        def frame():
            return draw(Theme.Editor.width)
    """)
    assert_unbound(app['frame'](), size=4., **{'Theme.Editor.width': 4.})


def test_plain_class_inputs_leave_descriptors_alone(tmp_path):
    app = scene(tmp_path / 'descriptor.py', """
        calls = []
        class Property:
            def __get__(self, obj, cls):
                calls.append(1)
                return 2.

        class Theme:
            gap = Property()
            other = 2.

        def frame():
            gap = Theme.gap
            return derivatives()
    """)
    assert_unbound(app['frame'](), gap=2., **{'Theme.gap': 2.})
    assert app['calls'] == [1]


def test_no_replay_or_guessing(tmp_path):
    scene_data = scene(tmp_path / 'opaque.py', """
        calls = []
        def opaque():
            calls.append(1)
            return 2

        def app():
            size = opaque()
            x = 2
            unknown = size * x
            folded = 1 + 1
            first = derivatives()
            known = x * 2 + 2
            return first, derivatives()

        def choose(flag):
            if flag:
                width = 1
            else:
                width = 1
            return derivatives()

        def rebind():
            x = 2
            square = x * x
            x = -x
            return derivatives()
    """)
    first, last = scene_data['app']()
    expected = {'x': 2, 'size': 2, 'unknown': 4}
    assert expected.items() <= first.items()
    assert not first._editable('size') and first._fields['unknown'].gradient == {'size': 2, 'x': 2}
    assert (expected | {'known': 6}).items() <= last.items()
    assert sum(k.startswith('@') and v == 2 for k, v in last.items()) >= 2
    assert scene_data['calls'] == [1]
    for flag in (True, False):
        fields = scene_data['choose'](flag)
        if 'width' in fields:
            assert fields.width == 1
            if fields._editable('width'):
                fields.width = 3
                flush()
                def chosen():
                    import sys
                    return sys._getframe(1).f_locals['width']

                updated = run_path(str(tmp_path / 'opaque.py'), init_globals={'derivatives': chosen})
                assert updated['choose'](flag) == 3 and updated['choose'](not flag) == 1
                break
    result = scene_data['rebind']()
    if 'x' in result:
        assert result.x == -2
    if 'square' in result:
        assert result.square == 4
