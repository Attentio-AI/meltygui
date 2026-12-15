"""Textures as a style value (trial F13, bounded coverage): `style(textures=, texture=)`.
docs/GUI_STYLING_TRIALS.md, "Texture values", is the contract. The value cases need no window;
the drawn ones paint on the `stage` of test_style_effect.py and read the levels' rows and pixels.

    WAYLAND_DISPLAY=<a reserved seat's socket> .venv/bin/pytest tests/test_style_texture.py

Flat generators (`RED`, `GREEN`, `BLUE`) make a pixel's numbers the coverage itself.
"""
import numpy
import pytest

from test_relative_style import light, rules             # `rules`: a fixture, for every case here too
from test_style_effect import DARK, GREY, MID, stage, Stage     # noqa: F401 (fixtures)
from meltygui.core.styling import effect as effects, relative_style, texture
from meltygui.core.styling.relative_style import style
from meltygui.core.styling.texture import DISK, GLASS, MEMORY, METAL, SOURCE_CODE, Mix, Texture, covered

PALETTE = (METAL, GLASS, SOURCE_CODE, DISK, MEMORY)
RED = Texture('RED', 'return vec3(1.0, 0.0, 0.0);')
GREEN = Texture('GREEN', 'return vec3(0.0, 1.0, 0.0);')
BLUE = Texture('BLUE', 'return vec3(0.0, 0.0, 1.0);')
FLAT = (RED, GREEN, BLUE)


def code(amount=0.4):
    return lambda parent, delta: parent + delta + (0, 0, amount, 0, 0)


def walk(chain, levels):
    """The vectors of `levels` nested levels under `chain`, outermost first."""
    state, found = texture.ZERO, []
    for _ in range(levels):
        state = chain.step(state.number)
        found.append(state)
    return found


def made(basis, *layers, report=None):
    basis = texture.bound(basis)
    return texture.chain(basis, tuple((texture.written(one), basis) for one in layers), report)


def near(mix, expected):
    numpy.testing.assert_allclose(tuple(mix), expected, atol=1e-9)


# --- The value: arithmetic, levels and layers ------------------------------------------------------

def test_arithmetic_is_per_coordinate_with_a_tuple_on_either_side():
    parent, delta = Mix((0.5, 0, 0, 0, 0)), Mix((0.1, 0, 0, 0, 0))
    near(parent + delta + (0, 0, 0.4, 0, 0), (0.6, 0, 0.4, 0, 0))
    near((0, 0, 0.4, 0, 0) + parent, (0.5, 0, 0.4, 0, 0))            # a plain tuple first does not concatenate
    near(parent * 2 - (1, 0, 0, 0, 0), (0, 0, 0, 0, 0))
    metal, glass, source, disk, memory = parent + delta             # it unpacks, the fifth channel too
    assert (metal, memory) == (0.6, 0)
    assert len(parent + delta) == 5 and (parent + delta)[4] == 0
    with pytest.raises(TypeError, match='5 texture coordinates take a number or 5 of them: got 2'):
        parent + (1, 2)


@pytest.mark.parametrize('count', (1, 5, 7))
def test_a_vector_has_as_many_coordinates_as_the_basis(count):
    basis = (PALETTE + (RED, GREEN))[:count]
    last = (0.0,) * (count - 1) + (0.25,)
    states = walk(made(basis, lambda parent, delta: parent + delta + last), 3)
    near(states[2].mix, (0.0,) * (count - 1) + (0.75,))
    # The uniforms: each chunk the state's number and three coordinates.
    flat = [one for chunk in states[2].chunks for one in chunk[1:]]
    assert flat[:count] == list(states[2].mix) and all(chunk[0] == states[2].number for chunk in states[2].chunks)


def test_three_zero_difference_levels_keep_the_whole_vector():
    states = walk(made(PALETTE, code()), 3)
    numpy.testing.assert_allclose([one.mix[2] for one in states], [0.4, 0.8, 1.2])
    # Only the drawing is bounded: the third level draws a full channel, and holds 1.2.
    numpy.testing.assert_allclose([covered(one.mix)[0][2] for one in states], [0.4, 0.8, 1.0])


def test_subtracting_recovers_the_vector_the_bound_did_not_touch():
    add, take = code(), lambda parent, delta: parent + delta - (0, 0, 0.4, 0, 0)
    numpy.testing.assert_allclose([one.mix[2] for one in walk(made(PALETTE, [add, add, add, take]), 4)], [0.4, 0.8, 1.2, 0.8])
    # A later layer that offsets every level by -0.4: 1.2 becomes 0.8, not the drawn 1.0 less 0.4.
    numpy.testing.assert_allclose([one.mix[2] for one in walk(made(PALETTE, add, (0, 0, -0.4, 0, 0)), 3)], [0.0, 0.4, 0.8],
                                  atol=1e-9)


def test_a_layer_sees_the_resolved_parent_and_the_entering_difference():
    # A parent of 0.2 metal styled to 0.5 and a child entering at 0.3: 0.6 metal and 0.4 source code.
    entering = [(0.2, 0, 0, 0, 0), (0.3, 0, 0, 0, 0)]
    parent, child = walk(made(PALETTE, entering, [(0.3, 0, 0, 0, 0), code()]), 2)
    near(parent.mix, (0.5, 0, 0, 0, 0))
    near(child.mix, (0.6, 0, 0.4, 0, 0))
    near(child.held[0][1], (0.3, 0, 0, 0, 0))                       # what it entered the layer with is kept


def test_an_offset_is_once_and_a_rule_at_each_level():
    numpy.testing.assert_allclose([one.mix[2] for one in walk(made(PALETTE, (0, 0, 0.4, 0, 0)), 3)], [0.4, 0.4, 0.4])
    numpy.testing.assert_allclose([one.mix[2] for one in walk(made(PALETTE, code()), 3)], [0.4, 0.8, 1.2])


def test_one_named_child_changes_alone():
    """A layer further in has the last word for the levels under it: it keeps, drops or scales
    what the rule around it gave."""
    basis = texture.bound(PALETTE)
    around = (texture.written(code()), basis)
    outer = walk(texture.chain(basis, (around,)), 2)[1]
    for rule, expected in ((lambda parent, delta: parent + delta, 0.8), (lambda parent: parent, 0.4),
                           (lambda parent, delta: parent + delta * 2, 1.2)):
        child = texture.chain(basis, (around, (texture.written(rule), basis))).step(outer.number)
        numpy.testing.assert_allclose(child.mix[2], expected + 0.4)     # on a parent at 0.8


def test_bounded_coverage_loses_strength_past_one_and_everything_below_zero():
    near(covered(Mix((0, 0, 0.4, 0, 0)))[0], (0, 0, 0.4, 0, 0))     # weaker than the full channel,
    assert covered(Mix((0, 0, 0.4, 0, 0)))[1] == pytest.approx(0.6)  # and the fill keeps the rest
    assert covered(Mix((0.8, 0.2, 0, 0, 0))) == covered(Mix((1.6, 0.4, 0, 0, 0)))     # strength is lost past one
    assert covered(Mix((0.5, -0.3, 0, 0, 0))) == covered(Mix((0.5, 0, 0, 0, 0)))      # a negative amount is lost
    # No jump as the total passes one.
    below, above = covered(Mix((0.6, 0.399999, 0, 0, 0))), covered(Mix((0.6, 0.400001, 0, 0, 0)))
    numpy.testing.assert_allclose(below[0], above[0], atol=1e-5)
    assert abs(below[1] - above[1]) < 1e-5


def test_another_basis_maps_by_generator_and_never_by_place():
    wide, narrow = texture.bound(PALETTE), texture.bound((DISK, METAL))
    near(texture.moved(Mix((0.1, 0.2, 0.3, 0.4, 0.5)), wide, narrow), (0.4, 0.1))
    near(texture.moved(Mix((0.4, 0.1)), narrow, wide), (0.1, 0, 0, 0.4, 0))
    # A level under the narrow basis, on a parent under the wide one: disk stays disk.
    around = (texture.written(lambda parent, delta: parent + delta + (0, 0, 0, 0.5, 0.25)), wide)
    parent = texture.chain(wide, (around,)).step(0)
    child = texture.chain(narrow, (around,)).step(parent.number)
    near(child.mix, (1.0, 0.0))                                     # disk 0.5 + 0.5; memory has no place here
    try:
        texture.rebase('reset')
        near(texture.chain(narrow, (around,)).step(parent.number).mix, (0.5, 0.0))    # the local vector starts over
    finally:
        texture.rebase('map')


def test_what_cannot_be_a_basis_or_a_vector_says_so():
    said = []
    report = lambda error, where: said.append(str(error))
    assert made(PALETTE, lambda parent, delta: parent + delta + (0, 0, 0.4), report=report) is None
    assert made(PALETTE, (0, 0, 0.4), report=report) is None
    assert made((), code(), report=report) is None                  # an empty basis binds no coordinate
    assert said == ['5 texture coordinates take a number or 5 of them: got 3',
                    'texture=(0.0, 0.0, 0.4) has 3 coordinates under textures=(METAL, GLASS, SOURCE_CODE, DISK, MEMORY), which binds 5',
                    '0 texture coordinates take a number or 0 of them: got 5']
    for bad, message in (((METAL, METAL), 'names METAL twice'), ((METAL, None), 'entry 1 is None, which is no generator'),
                         ('METAL', 'takes a tuple of generators')):
        with pytest.raises(TypeError, match=message):
            texture.bound(bad)
    with pytest.raises(TypeError, match='PAPER is missing its generator'):
        Texture('PAPER', '')
    assert made(PALETTE, code()) is not None                        # the corrected edit


# --- Drawn ----------------------------------------------------------------------------------------

def vectors(stage, name='root'):
    """The vectors of the levels the view `name` drew, in the order drawn."""
    scope = stage.cache.captures[stage.nodes[name]]
    return [state.mix for *_, state in reversed(texture.fills(scope))]


def nested(draw_list):
    draw_list.add_rect_filled(10, 10, 110, 70, GREY)
    draw_list.add_rect_filled(20, 20, 100, 60, GREY)
    draw_list.add_rect_filled(30, 30, 90, 50, GREY)


def flat(amounts, basis=FLAT):
    return style(textures=basis, texture=amounts)


def test_levels_of_one_view_compound_and_draw_bounded(stage):
    def paint(draw_list):
        with style(textures=FLAT, texture=lambda parent, delta: parent + delta + (0.4, 0, 0)):
            nested(draw_list)
    image = stage.show(paint, tint=None)
    numpy.testing.assert_allclose([mix[0] for mix in vectors(stage)], [0.4, 0.8, 1.2], atol=1e-6)
    grey = light(0.2)[0]
    for (x, y), red in (((15, 15), 0.4), ((25, 25), 0.8), ((60, 40), 1.0)):
        numpy.testing.assert_allclose(image[y, x, :3], [red + (1 - red) * grey, (1 - red) * grey, (1 - red) * grey], atol=0.02)


def test_the_fill_keeps_spare_coverage_and_a_total_past_one_is_normalized(stage):
    def paint(draw_list):
        for at, amounts in enumerate(((0.8, 0.2, 0), (1.6, 0.4, 0), (0.5, -0.3, 0), (0.5, 0, 0), (0, 0, 0))):
            with flat(amounts):
                draw_list.add_rect_filled(4 + 22 * at, 10, 22 + 22 * at, 70, GREY)
    image = stage.show(paint, tint=None)
    grey = light(0.2)[0]
    numpy.testing.assert_allclose(image[40, 12, :3], [0.8, 0.2, 0.0], atol=0.02)
    numpy.testing.assert_allclose(image[40, 34, :3], image[40, 12, :3], atol=1e-3)      # (1.6, 0.4) is (0.8, 0.2)
    numpy.testing.assert_allclose(image[40, 56, :3], image[40, 78, :3], atol=1e-3)      # the negative amount is gone
    numpy.testing.assert_allclose(image[40, 78, :3], [0.5 + 0.5 * grey, 0.5 * grey, 0.5 * grey], atol=0.02)
    numpy.testing.assert_allclose(image[40, 100, :3], [grey] * 3, atol=0.02)            # zero is the fill as written


def test_a_view_takes_the_vector_of_the_fill_it_sits_on(stage):
    chip = stage.view('chip', lambda draw_list: draw_list.add_rect_filled(2, 2, 28, 18, MID), 30, 20)

    def paint(draw_list):
        with style(textures=FLAT, texture=lambda parent, delta: parent + delta + (0.25, 0, 0)):
            draw_list.add_rect_filled(10, 10, 110, 70, GREY)
            chip(left=40, top=30)
    stage.show(paint, tint=None, frames=5)
    numpy.testing.assert_allclose(vectors(stage)[0], (0.25, 0, 0), atol=1e-6)
    numpy.testing.assert_allclose(vectors(stage, 'chip')[0], (0.5, 0, 0), atol=1e-6)


def test_views_in_views_carry_the_vector_down(stage):
    """A view on a view on a fill: each takes the state of the fill that holds it, through a view
    that draws no fill of its own, and a moved coefficient reaches the innermost one."""
    step = [0.25]
    dot = stage.view('dot', lambda draw_list: draw_list.add_rect_filled(1, 1, 9, 7, MID), 10, 8)

    def bare(draw_list):
        dot(left=4, top=2)
    through = stage.view('through', bare, 20, 12)

    def card(draw_list):
        draw_list.add_rect_filled(2, 2, 58, 38, MID)
        through(left=10, top=10)
    chip = stage.view('chip', card, 60, 40)

    def paint(draw_list):
        amount = step[0]
        with style(textures=FLAT, texture=lambda parent, delta: parent + delta + (amount, 0, 0)):
            draw_list.add_rect_filled(10, 10, 110, 70, GREY)
            chip(left=30, top=20)
    stage.show(paint, tint=None, frames=6)
    for name, red in (('root', 0.25), ('chip', 0.5), ('dot', 0.75)):
        numpy.testing.assert_allclose(vectors(stage, name)[0], (red, 0, 0), atol=1e-6)
    step[0] = 0.125
    stage.again(frames=4)
    for name, red in (('root', 0.125), ('chip', 0.25), ('dot', 0.375)):
        numpy.testing.assert_allclose(vectors(stage, name)[0], (red, 0, 0), atol=1e-6)
    stage.frame()
    assert stage.frame() == [] and stage.asked == 0


def test_the_generators_are_named_from_the_package():
    import meltygui
    assert (meltygui.METAL, meltygui.GLASS, meltygui.SOURCE_CODE, meltygui.DISK, meltygui.MEMORY) == PALETTE
    assert meltygui.Texture is Texture


def test_a_block_further_in_is_a_later_layer_and_ends_with_it(stage):
    def paint(draw_list):
        with style(textures=FLAT, texture=lambda parent, delta: parent + delta + (0.25, 0, 0)):
            draw_list.add_rect_filled(10, 10, 110, 70, GREY)
            with style(texture=lambda parent, delta: parent + delta + (0, 0.5, 0)):
                draw_list.add_rect_filled(20, 20, 60, 60, GREY)
            draw_list.add_rect_filled(70, 20, 100, 60, GREY)
    stage.show(paint, tint=None)
    first, second, third = vectors(stage)
    numpy.testing.assert_allclose(first, (0.25, 0, 0), atol=1e-6)
    numpy.testing.assert_allclose(second, (0.5, 0.5, 0), atol=1e-6)
    numpy.testing.assert_allclose(third, (0.5, 0, 0), atol=1e-6)


def test_a_block_that_binds_another_basis_keeps_amounts_by_generator_or_starts_over(stage):
    def paint(draw_list):
        with style(textures=FLAT, texture=lambda parent, delta: parent + delta + (0.25, 0, 0.5)):
            draw_list.add_rect_filled(10, 10, 110, 70, GREY)
            with style(textures=(BLUE, RED), texture=lambda parent, delta: parent + delta + (0, 0.125)):
                draw_list.add_rect_filled(20, 20, 100, 60, GREY)
    stage.show(paint, tint=None)
    numpy.testing.assert_allclose(vectors(stage)[1], (1.0, 0.625), atol=1e-6)       # blue 0.5 + 0.5, red 0.25 + 0.25 + 0.125
    try:
        texture.rebase('reset')
        stage.again()
        numpy.testing.assert_allclose(vectors(stage)[1], (0.5, 0.375), atol=1e-6)   # only what the rules add in the block
    finally:
        texture.rebase('map')
    stage.again()
    numpy.testing.assert_allclose(vectors(stage)[1], (1.0, 0.625), atol=1e-6)


def test_opposite_palettes_with_permuted_coordinates_draw_the_same_picture(stage):
    order = [PALETTE, (0.1, 0.2, 0.3, 0.15, 0.25)]

    def paint(draw_list):
        with style(textures=order[0], texture=order[1]):
            draw_list.add_rect_filled(10, 10, 110, 70, GREY, 6.0)
    first = stage.show(paint, tint=None).copy()
    order[:] = PALETTE[::-1], (0.25, 0.15, 0.3, 0.2, 0.1)
    second = stage.again()
    numpy.testing.assert_allclose(first, second, atol=2e-3)
    assert float(numpy.abs(first[40, 20:100, :3] - numpy.array(light(0.2))).max()) > 0.02     # and a texture is drawn


def test_removed_the_levels_are_drawn_as_written(stage):
    on = [True]

    def paint(draw_list):
        if on[0]:
            with style(textures=PALETTE, texture=code()):
                nested(draw_list)
        else:
            nested(draw_list)
    styled = stage.show(paint, tint=None).copy()
    on[0] = False
    plain = stage.again()
    numpy.testing.assert_allclose(plain[40, 60, :3], light(0.2), atol=0.02)
    assert float(numpy.abs(styled - plain).max()) > 0.05
    assert vectors(stage) == []
    on[0] = True
    numpy.testing.assert_allclose(stage.again(), styled, atol=1e-3)                 # and back, to the same picture


def test_a_moving_coefficient_compiles_nothing_and_an_idle_frame_runs_nothing(stage):
    amount = [0.0]

    def paint(draw_list):
        level = amount[0]
        with style(textures=PALETTE, texture=lambda parent, delta: parent + delta + (0, 0, level, 0, 0)):
            nested(draw_list)
    stage.show(paint, tint=None)
    programs = len(stage.cache.levels.programs), len(effects.PROGRAMS), len(texture.FAMILIES)
    for step in range(1, 21):
        amount[0] = step / 20
        stage.again(frames=1)
    numpy.testing.assert_allclose([mix[2] for mix in vectors(stage)], [1.0, 2.0, 3.0], atol=1e-6)
    # No program per value: one shader source, one link and one number the binding chains levels by.
    assert (len(stage.cache.levels.programs), len(effects.PROGRAMS), len(texture.FAMILIES)) == programs
    stage.frame()
    assert stage.frame() == [] and stage.asked == 0


def test_a_rule_that_reads_a_setting_is_asked_again_where_it_comes_into_force(stage):
    setting = [0.25]
    look = style(textures=FLAT, texture=lambda parent, delta: parent + delta + (setting[0], 0, 0))

    def paint(draw_list):
        with look:
            nested(draw_list)
    stage.show(paint, tint=None)
    numpy.testing.assert_allclose([mix[0] for mix in vectors(stage)], [0.25, 0.5, 0.75], atol=1e-6)
    setting[0] = 0.5
    stage.again()
    numpy.testing.assert_allclose([mix[0] for mix in vectors(stage)], [0.5, 1.0, 1.5], atol=1e-6)


def test_a_class_edit_moves_the_vector_as_a_direct_rule_does(stage):
    """`style(Look)` reads `textures` and `texture` from a class: assigning the tuple is the edit."""
    class Look:
        textures = FLAT
        texture = (0.5, 0.0, 0.0)
    look = style(Look)

    def paint(draw_list):
        with look:
            nested(draw_list)
    stage.show(paint, tint=None)
    numpy.testing.assert_allclose([mix[0] for mix in vectors(stage)], [0.5, 0.5, 0.5], atol=1e-6)     # an offset: once
    Look.texture = (0.25, 0.0, 0.0)
    stage.again()
    numpy.testing.assert_allclose([mix[0] for mix in vectors(stage)], [0.25, 0.25, 0.25], atol=1e-6)
    Look.texture = staticmethod(lambda parent, delta: parent + delta + (0.25, 0.0, 0.0))
    stage.again()
    numpy.testing.assert_allclose([mix[0] for mix in vectors(stage)], [0.25, 0.5, 0.75], atol=1e-6)   # a rule: at each level


def test_a_vector_that_cannot_be_answered_leaves_the_fills_as_written(stage, capsys):
    def paint(draw_list):
        with style(textures=PALETTE, texture=lambda parent, delta: parent + delta + (0, 0, 0.4)):
            nested(draw_list)
    image = stage.show(paint, tint=None)
    numpy.testing.assert_allclose(image[40, 60, :3], light(0.2), atol=0.02)
    assert '5 texture coordinates take a number or 5 of them: got 3' in capsys.readouterr().err


def test_an_effect_around_a_vector_draws_on_what_the_vector_drew(stage):
    def paint(draw_list):
        with style(textures=FLAT, texture=(0.5, 0, 0), effect='return vec4(color.rgb * 0.5, color.a);'):
            draw_list.add_rect_filled(10, 10, 110, 70, GREY)
    image = stage.show(paint, tint=None)
    grey = light(0.2)[0]
    numpy.testing.assert_allclose(image[40, 60, :3], [0.25 + 0.25 * grey, 0.25 * grey, 0.25 * grey], atol=0.02)
