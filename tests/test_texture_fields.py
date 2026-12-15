"""`texture_fields` (view/common/texture_fields.py), trial F15: five procedural materials mixed as
fields and lit once. What must hold whatever the materials look like: zero is the background, an
endpoint is one material, a mix is lit once, a dial moves it with no body run and comes back the
way it went. Run on an agent desktop:

    .venv/bin/pytest tests/test_texture_fields.py

A case draws a card on `stage` (tests/field_stage.py) and compares linear pixels.
"""
import itertools

import numpy
import pytest

from field_stage import EDGE, HEIGHT, WIDTH, Stage
from meltygui.core.styling import effect as effects
from meltygui.view.common.texture_fields import BASIS, FIELDS, mixed

ZERO = (0.0,) * 5
HALF = (0.5, 0.5, 0.0, 0.0, 0.0)                    # METAL and GLASS


def one(at):
    return tuple(1.0 if i == at else 0.0 for i in range(5))


def inside(image):
    return image[EDGE:HEIGHT - EDGE, EDGE:WIDTH - EDGE]


@pytest.fixture(scope='module')
def stage():
    made = Stage()
    yield made
    made.close()


def test_the_basis_is_the_five_materials_in_the_order_of_the_brief():
    assert BASIS == ('METAL', 'GLASS', 'SOURCE_CODE', 'DISK', 'MEMORY')


def test_all_zero_is_the_background_as_the_identity_effect_draws_it(stage):
    zero = stage.show(mixed(ZERO))
    numpy.testing.assert_array_equal(zero, stage.show(effects.effect('return color;')))
    numpy.testing.assert_allclose(zero, stage.show(None), atol=2e-4)        # under one 8 bit step of the plain fill


def test_the_five_endpoints_are_five_pictures(stage):
    ends = [inside(stage.show(mixed(one(at)))) for at in range(5)]
    for a, b in itertools.combinations(ends, 2):
        assert numpy.abs(a - b).mean() > 0.02


@pytest.mark.parametrize('at', range(5))
def test_an_endpoint_is_one_material_lit_once_or_apart(stage, at):
    numpy.testing.assert_array_equal(stage.show(mixed(one(at))), stage.show(mixed(one(at), blend=1.0)))


def test_the_control_is_the_mean_of_the_two_pictures_and_the_candidate_is_not(stage):
    metal, glass = stage.show(mixed(one(0))), stage.show(mixed(one(1)))
    back = stage.show(mixed(ZERO))
    # Pictures mixed: each drawn over the backdrop is the backdrop plus its part, so the parts add.
    numpy.testing.assert_allclose(stage.show(mixed(HALF, blend=1.0)), 0.5 * metal + 0.5 * glass, atol=2e-3)
    once = stage.show(mixed(HALF))
    assert numpy.abs(inside(once) - inside(0.5 * metal + 0.5 * glass)).mean() > 0.01
    assert numpy.abs(inside(once) - inside(back)).mean() > 0.05


def test_weights_over_one_are_shared_out_and_a_negative_one_is_none(stage):
    numpy.testing.assert_allclose(stage.show(mixed((2.0, 2.0, 0.0, 0.0, 0.0))), stage.show(mixed(HALF)), atol=1e-4)
    numpy.testing.assert_array_equal(stage.show(mixed((-1.0, 1.0, 0.0, 0.0, 0.0))), stage.show(mixed(one(1))))


def test_a_weight_under_one_leaves_the_rest_to_the_background(stage):
    back, full = inside(stage.show(mixed(ZERO))), inside(stage.show(mixed(one(2))))
    part = inside(stage.show(mixed((0.0, 0.0, 0.4, 0.0, 0.0))))
    assert 0.0 < numpy.abs(part - back).mean() < numpy.abs(full - back).mean()


def test_a_trace_of_another_material_changes_almost_nothing(stage):
    """No direction is taken from the largest weight alone: a grain added at 0.001 turns nothing over."""
    metal = stage.show(mixed(one(0)))
    for trace in (1e-4, 1e-3):
        assert numpy.abs(stage.show(mixed((1.0, 0.0, 0.0, trace, 0.0))) - metal).max() < 20.0 * trace


def test_a_dial_moves_the_mix_with_no_body_run_and_comes_back_the_way_it_went(stage):
    dial = [0.0]
    stage.show(mixed(lambda: (1.0 - dial[0], dial[0], 0.0, 0.0, 0.0)))
    programs, there, back = len(effects.PROGRAMS), [], []
    for t in (0.0, 0.25, 0.5, 0.75, 1.0):
        dial[0] = t
        assert stage.frame() == 0
        there.append(stage.image())
    for t in (0.75, 0.5, 0.25, 0.0):
        dial[0] = t
        assert stage.frame() == 0
        back.append(stage.image())
    for a, b in zip(there[-2::-1], back):
        numpy.testing.assert_array_equal(a, b)
    numpy.testing.assert_array_equal(there[2], stage.show(mixed(HALF)))    # and a fresh start at the midpoint
    assert len(effects.PROGRAMS) == programs                                # one program for every value
    assert not numpy.array_equal(there[0], there[2])


def test_nothing_runs_when_nothing_moves(stage):
    stage.show(mixed(lambda: HALF))
    assert [stage.frame() for _ in range(4)] == [0, 0, 0, 0]
    assert stage.asked == 0


def test_a_card_moved_by_whole_pixels_carries_its_pattern(stage):
    weights = (0.3, 0.2, 0.2, 0.15, 0.15)
    home = stage.show(mixed(weights), 320, 220, card=(10, 10, 210, 122))[10:122, 10:210]
    moved = stage.show(mixed(weights), 320, 220, card=(47, 21, 247, 133))[21:133, 47:247]
    numpy.testing.assert_allclose(moved[2:-2, 2:-2], home[2:-2, 2:-2], atol=4e-3)


def test_a_joined_field_runs_across_two_neighbours_as_across_one_card(stage):
    from field_stage import FILL
    from meltygui.core.styling.relative_style import style
    weights = (0.4, 0.0, 0.2, 0.2, 0.2)

    def two(draw_list):
        with style(effect=mixed(weights, joined=1.0)):
            draw_list.add_rect_filled(10, 10, 160, 210, FILL)
            draw_list.add_rect_filled(160, 10, 310, 210, FILL)
    whole = stage.show(mixed(weights, joined=1.0), 320, 220, card=(10, 10, 310, 210), radius=0.0)
    numpy.testing.assert_allclose(stage.draw(two, 320, 220)[12:208, 12:308], whole[12:208, 12:308], atol=4e-3)


@pytest.mark.parametrize('at', (0, 2, 3, 4))
def test_the_slope_that_is_lit_is_the_slope_of_the_height(stage, at):
    """Each material writes its slope beside its height. Drawn four times as large, the height's
    own differences from pixel to pixel must be that slope (GLASS's follows the card's edge)."""
    zoom, wide, high = 4.0, 4 * WIDTH, 4 * HEIGHT
    seen = stage.show(mixed(one(at), show=1.0, zoom=zoom), wide, high, card=(40, 40, wide - 40, high - 40), radius=0.0)[60:-60, 60:-60]
    height, slope = seen[..., 0].astype('float64') * zoom, seen[..., 1:3].astype('float64')
    down, across = numpy.gradient(height)
    for found, written in ((across, slope[..., 0]), (down, slope[..., 1])):
        if numpy.abs(written).max() > 1e-3:
            assert numpy.corrcoef(found.ravel(), written.ravel())[0, 1] > 0.9


def test_depth_none_is_a_flat_surface_and_keep_holds_the_relief_of_a_mix(stage):
    def slopes(**values):                               # away from the round corners, where the backdrop shows
        return numpy.abs(inside(stage.show(mixed((0.5, 0.0, 0.5, 0.0, 0.0), show=1.0, **values)))[12:-12, 12:-12, 1:3])
    assert slopes(depth=0.0).max() == 0.0
    numpy.testing.assert_allclose(slopes(keep=1.0), slopes() * 2.0 ** 0.5, rtol=5e-3, atol=2e-3)   # two halves: a length of 0.707
    numpy.testing.assert_allclose(slopes(depth=2.0), slopes() * 2.0, rtol=5e-3, atol=2e-3)


def test_mixed_takes_five_numbers_or_a_function_that_gives_them():
    fixed = mixed((0.1, 0.2, 0.3, 0.4, 0.5), depth=2.0)
    assert fixed.values['weights'] == (0.1, 0.2, 0.3, 0.4) and fixed.values['fifth'] == (0.5,) and fixed.values['depth'] == (2.0,)
    live = mixed(lambda: (0.1, 0.2, 0.3, 0.4, 0.5))
    assert live.values['weights']() == (0.1, 0.2, 0.3, 0.4) and live.values['fifth']() == 0.5
    assert fixed.body is FIELDS.body
