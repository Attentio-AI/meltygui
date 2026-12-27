"""Discover from live frames, write only to temporary modules."""
from pathlib import Path
from runpy import run_path
from shutil import copyfile
from textwrap import dedent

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
