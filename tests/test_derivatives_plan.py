"""Discover from live frames, write only to temporary modules."""
from pathlib import Path
from runpy import run_path
from shutil import copyfile
from textwrap import dedent
from types import SimpleNamespace

import pytest

from meltygui import Expression, Source
from meltygui.model.derivatives_model import _plan, derivatives
from meltygui.model.source_file_model import flush


def scene(path, text, **names):
    path.write_text(dedent(text))
    return run_path(str(path), init_globals=dict(derivatives=derivatives, **names))


def test_plan_reuse_across_files_and_after_write(tmp_path, monkeypatch):
    demo = Path(__file__).resolve().parents[1] / 'examples' / 'derivatives_plan.py'
    a, b = [copyfile(demo, tmp_path / name) for name in ('a.py', 'b.py')]
    app = run_path(str(a))['app']
    other = run_path(str(b))['app']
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
        assert dict(first) == {
            'scale': 200., 'gain': .5, 'some_value': 200., 'some_value_two': .5,
            'width': 50., 'right': 62.,
        }
        assert isinstance(first._fields['width'], Expression)
        assert first._fields['width'].gradient == {'scale': .25, 'gain': 200.}
        first.width = 100
        assert first.width == 100 and first.right == 112
        assert first.some_value == first.scale and first.some_value_two == first.gain
        assert second.width == 50
        assert 'width' not in app()  # Old code no longer matches the file.
    flush()
    assert run_path(str(a))['app']().width == 100
    assert b.read_text() == demo.read_text()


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
    assert dict(source) == {'côté': 20., 'value': 20., 'fraction': .5, 'scale': 10., 'gain': .5, 'width': -2.5}
    source.width = -5.
    assert source.côté == 40 and source.scale == 20
    flush()
    assert 'côté = 40.0' in (tmp_path / 'app.py').read_text()


def test_omitted_inputs_use_numeric_defaults_only(tmp_path):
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
        assert 'amount' not in calls['unknown']()
        supplied = calls['explicit']()
        supplied.amount = 4.0
        assert supplied.value == 4.0
        defaults = calls['omitted']()
        assert dict(defaults) == {'amount': 2., 'gain': -3., 'total': -6.}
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
    assert dict(data['result']) == {'gain': 2.0}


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
    assert dict(values) == {
        'some_input': 2., 'factor_one': 6.,
        'editor_window.some_input': 2., 'editor_window.factor_one': 2.,
    }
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
    assert 'width' not in app()
    doc.text = doc.text.replace('left =', 'gain =')
    with pytest.raises(ValueError):
        held.left = 0.7
    assert not app()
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
    assert 'levels["left"]' not in right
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
    assert 'gain' not in partial and partial.scale == 200 and custom.calls == 1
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
    assert 'gain' not in app()
    doc.text = before.replace('mixer(link)', 'mixer(next)')
    assert 'gain' not in app()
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
    assert 'gain' not in app()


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
    assert all('gain' not in result for result in app())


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
    assert all('gain' not in row for row in app())
    flush()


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
    assert dict(first) == {'x': 2}
    assert dict(last) == {'x': 2, 'known': 6}
    assert scene_data['calls'] == [1]
    assert not scene_data['choose'](False)
    assert not scene_data['rebind']()
