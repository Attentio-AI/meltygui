"""The F14 blend (meltygui/core/styling/texture_blend.py): a weight vector over five procedural
textures as the effects of a style. Trial brief: docs/GUI_STYLING_TRIALS.md, "Texture rendering".
Run on a reserved desktop:

    .venv/bin/pytest tests/test_texture_blend.py

A case paints one card on the `stage` of tests/test_style_effect.py, under the look in `look[0]`,
and reads the root's texture back as linear floats.
"""
import itertools

import numpy
import pytest

from test_relative_style import rules                # a fixture, for every case here too
from test_style_effect import DARK, GREY, point, stage
from texture_blend_shots import mixed, unit
from meltygui.core.styling import effect as effects
from meltygui.core.styling.relative_style import style
from meltygui.core.styling.texture_blend import BASE, BASIS, GLASS, METAL, blend

PAIRS = list(itertools.combinations(range(5), 2))
CARD = (12, 8, 108, 72)                              # left, top, right, bottom in the root of 120 by 80


def carded(stage, first=None, at=CARD):
    """One rounded card at `look[1]` under `look[0]` (None: as written), shown: (look, the picture)."""
    look = [first, at]

    def paint(draw_list):
        if look[0] is None:
            draw_list.add_rect_filled(*look[1], GREY, 10.0)
        else:
            with style(effect=look[0]):
                draw_list.add_rect_filled(*look[1], GREY, 10.0)
    return look, stage.show(paint)


def shown(stage, look, value):
    look[0] = value
    return stage.again()


def test_all_zero_is_the_fill_as_written(stage):
    look, plain = carded(stage)
    numpy.testing.assert_allclose(shown(stage, look, blend((0.0,) * 5)), plain, atol=0.004)


def test_no_textures_and_no_weights_is_the_fill_as_written(stage):
    look, plain = carded(stage)
    numpy.testing.assert_allclose(shown(stage, look, blend((), ())), plain, atol=0.004)

@pytest.mark.parametrize('at', range(5))
def test_one_weight_of_one_is_that_texture_alone(stage, at):
    """The clean reference of an endpoint: the stage of that texture after a base that keeps nothing."""
    look, plain = carded(stage)
    alone = shown(stage, look, [BASE(rest=0.0), BASIS[at](w=1.0)])
    assert abs(alone - plain).max() > 0.05
    numpy.testing.assert_array_equal(shown(stage, look, blend(unit(at))), alone)


@pytest.mark.parametrize('places', PAIRS + [(0, 1, 2, 3, 4)])
def test_a_mixture_is_the_weighted_sum_of_the_endpoint_pictures(stage, places):
    """Linear and premultiplied: the midpoint is the mean of the two finished pictures, pixel for
    pixel, over whatever is behind the card (GLASS is see through)."""
    look, _ = carded(stage)
    ends = [shown(stage, look, blend(unit(at))).copy() for at in places]
    mixture = shown(stage, look, blend(mixed(*places)))
    numpy.testing.assert_allclose(mixture, sum(ends) / len(ends), atol=0.004)


def test_the_order_of_the_textures_does_not_matter(stage):
    weights = (0.1, 0.3, 0.2, 0.25, 0.15)
    look, _ = carded(stage)
    straight = shown(stage, look, blend(weights)).copy()
    order = (3, 0, 4, 2, 1)
    turned = blend(tuple(weights[at] for at in order), tuple(BASIS[at] for at in order))
    numpy.testing.assert_allclose(shown(stage, look, turned), straight, atol=0.004)


def test_weights_past_one_and_below_zero_are_the_same_sum(stage):
    """Nothing is limited: twice METAL less half of the fill is that sum, brighter than white."""
    look, plain = carded(stage)
    metal = shown(stage, look, blend(unit(0))).copy()
    pushed = shown(stage, look, blend((2.0, 0.0, 0.0, 0.0, 0.0)))
    numpy.testing.assert_allclose(pushed, 2.0 * metal - plain, atol=0.01)
    assert pushed.max() > 1.0
    numpy.testing.assert_allclose(shown(stage, look, blend((-0.5, 0.0, 0.0, 0.0, 0.0))), 1.5 * plain - 0.5 * metal, atol=0.01)


def test_weights_that_move_compile_no_shader_run_no_body_and_rest_when_they_stop(stage):
    live = [unit(0)]
    look, first = carded(stage, blend(lambda: live[0]))
    first = first.copy()
    programs = len(effects.PROGRAMS)
    assert stage.frame() == [] and stage.asked == 0
    for live[0] in (mixed(0, 1), unit(1), mixed(0, 1, 2, 3, 4)):
        assert stage.frame() == []
        assert stage.asked > 0
    assert stage.frame() == [] and stage.asked == 0
    assert len(effects.PROGRAMS) == programs
    fixed = shown(stage, look, blend(mixed(0, 1, 2, 3, 4)))
    assert len(effects.PROGRAMS) == programs                # a fixed vector is the same program too
    live[0] = unit(0)
    look[0] = blend(lambda: live[0])
    numpy.testing.assert_array_equal(stage.again(), first)
    assert abs(fixed - first).max() > 0.05


def test_a_sweep_and_its_reversal_meet_a_fresh_start(stage):
    """METAL to GLASS: the midpoint on the way out, on the way back, and drawn fresh are one picture."""
    t = [0.0]
    look, _ = carded(stage, blend(lambda: (1.0 - t[0], t[0], 0.0, 0.0, 0.0)))
    seen = {}
    for step, t[0] in enumerate((0.25, 0.5, 0.75, 1.0, 0.75, 0.5, 0.25, 0.0)):
        assert stage.frame() == []
        seen[step] = stage.image().copy()
    numpy.testing.assert_array_equal(seen[1], seen[5])
    numpy.testing.assert_array_equal(seen[0], seen[6])
    numpy.testing.assert_array_equal(shown(stage, look, blend(mixed(0, 1))), seen[1])


def test_the_blend_asks_for_no_frame_and_the_pointer_runs_nothing(stage):
    carded(stage, blend(mixed(0, 1, 2, 3, 4)))
    assert stage.frame() == [] and stage.asked == 0
    point(stage, 50.0, 40.0)
    assert stage.frame() == [] and stage.asked == 0


def test_a_pattern_moves_with_its_card_and_a_field_stays_in_the_pass(stage):
    look, _ = carded(stage, at=(8, 8, 72, 72))

    def picture(left, **more):
        look[1] = (left, 8, left + 64, 72)
        return shown(stage, look, blend(mixed(0, 2, 4), **more)).copy()
    near, far = picture(8), picture(31)
    # Its own: the pattern came along (to a step of the texture's half floats: `p` is interpolated).
    numpy.testing.assert_allclose(far[8:72, 31:95], near[8:72, 8:72], atol=0.001)
    near, far = picture(8, field=1.0), picture(31, field=1.0)
    numpy.testing.assert_allclose(far[20:60, 43:60], near[20:60, 43:60], atol=0.001)       # the pass's: it stayed (inside both cards)
    assert abs(far[8:72, 31:95] - near[8:72, 8:72]).max() > 0.05


def test_glass_is_see_through_and_metal_is_not(stage):
    look, plain = carded(stage)
    glass = shown(stage, look, [BASE(rest=0.0), GLASS(w=1.0)]).copy()
    metal = shown(stage, look, [BASE(rest=0.0), METAL(w=1.0)])
    assert 0.2 < glass[40, 60, 3] <= 1.0 and metal[40, 60, 3] == pytest.approx(1.0, abs=0.004)
    behind = numpy.array(DARK[:3]) ** 2.2
    assert glass[40, 60, 2] > glass[40, 60, 0] > behind[0]                     # the pane's blue over the dark root


def test_a_vector_takes_one_weight_for_each_texture():
    with pytest.raises(TypeError, match='one weight for each'):
        blend((0.5, 0.5))
    assert len(blend((0.5, 0.5), (METAL, GLASS))) == 3
    assert len(blend((1.0,) * 7, BASIS + (METAL, GLASS))) == 8


def test_a_look_row_holds_ten_textures_and_an_eleventh_is_refused(stage):
    """The honest limit of carrying the vector in the stages' own uniforms: a row is 32 floats
    (the binding's LOOK_VALUES), each stage takes three and the base one."""
    look, _ = carded(stage)
    ten = BASIS + BASIS
    assert sum(len(one.written[name]) for one in blend((0.0,) * 10, ten) for name in one.written) == 31
    metal = shown(stage, look, blend(unit(0))).copy()
    numpy.testing.assert_array_equal(shown(stage, look, blend(unit(5, 10), ten)), metal)
    with pytest.raises(ValueError, match='32 floats at most'):
        shown(stage, look, blend(unit(10, 11), ten + (METAL,)))
