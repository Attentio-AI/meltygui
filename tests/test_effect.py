"""Effects as they are written (core/styling/effect.py): the effect, its values and their types,
the looks of a style and the shader a part is assembled into. No window: what is drawn is
tests/test_style_effect.py.

    .venv/bin/pytest tests/test_effect.py
"""
import pytest

from meltygui import effect, style

TONE = 'return vec4(level, 0.0, 0.0, 1.0);'
HALF = 'return color * 0.5;'


@pytest.mark.style_internal
def test_a_value_is_floats_by_how_it_is_written_and_a_call_keeps_the_types():
    one = effect(TONE, level=1, pair=(0.5, 0.75), reach=8)
    assert (one.values, one.reach) == ({'level': (1.0,), 'pair': (0.5, 0.75)}, 8.0)
    two = one(level=0.25, reach=2)
    assert (two.values['level'], two.values['pair'], two.reach, two.body) == ((0.25,), (0.5, 0.75), 2.0, one.body)
    assert one.values['level'] == (1.0,)                        # the one it was called on is as it was


@pytest.mark.parametrize('make, named', [
    (lambda: effect(5), '5'), (lambda: effect(TONE, level=True), 'level'),
    (lambda: effect(TONE, size=1.0), 'size'),
    (lambda: effect(TONE, reach=-1), 'reach'), (lambda: effect(TONE, level=1.0)(reach=4), 'reach'),
    (lambda: style(effect=[effect(TONE, level=1.0), 5]), '5'),
])
def test_what_is_no_effect_is_refused_by_name(make, named):
    with pytest.raises(TypeError, match=named):
        make()


def test_effect_rejects_a_nul_before_compilation():
    with pytest.raises(TypeError, match='effect'):
        effect('return color;\x00')


@pytest.mark.style_internal
def test_a_look_has_a_part_for_each_effect_under_the_shape_and_one_for_those_inside():
    from meltygui.core.styling.effect import looked
    shadow, glow = effect('return vec4(0.0);', reach=8), effect('return vec4(1.0);', reach=4)
    look = looked([HALF, shadow, effect(TONE, level=0.5), glow])
    assert [(under, [one.body for one in part]) for _, under, part in look.parts] == [
        (True, [shadow.body]), (True, [glow.body]), (False, [HALF, TONE])]
    number, parts = look.told()
    assert number == look.number and [(under, reach) for _, under, reach, _ in parts] == [(True, 8.0), (True, 4.0), (False, 0.0)]
    assert parts[2][3] == ((1, (0.5,), (0.5,), None),)          # (floats, as told, as first written, no rule)
    assert not (look.ruled or look.reaches)


@pytest.mark.style_internal
def test_the_same_effects_are_the_same_look_and_the_same_bodies_one_program():
    from meltygui.core.styling.effect import looked
    assert looked(HALF) is looked([HALF]) is looked(looked(HALF))
    first, second = looked(effect(TONE, level=0.25)), looked(effect(TONE, level=0.75))
    assert first is not second and first.parts[0][0] == second.parts[0][0]     # other values: the same program
    assert looked([]).parts == [] and looked(None) is None


@pytest.mark.style_internal
def test_a_body_is_a_function_that_is_handed_its_values_and_a_list_runs_in_its_order():
    from meltygui.core.styling import effect as effects
    source, uniforms = effects.fragment((effect(TONE, level=0.5), effect('return color + vec4(rgba.rgb, 0.0);', rgba=(1.0, 0.0, 0.0, 1.0))))
    assert uniforms == [('e0_level', 1), ('e1_rgba', 4)]
    assert 'vec4 effect0(vec2 p, vec4 color, float level)' in source and 'vec4 effect1(vec2 p, vec4 color, vec4 rgba)' in source
    assert source.index('c = effect0(p, c, e0_level);') < source.index('c = effect1(p, c, e1_rgba);')
    assert 'rgba.rgb' in source                                 # a value's name is the body's own: a swizzle stays one
