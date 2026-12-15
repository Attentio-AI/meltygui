"""A7 signed texture trial. Read back actual look rows and linear GL pixels."""
import numpy as np
import pytest

from test_style_effect import GREY, MID, stage, rules
from meltygui import effect, style
from meltygui.core.styling.texture import (
    METAL, GLASS, SOURCE_CODE, DISK, MEMORY, TEST_BASIS, Palette, material,
)

BASIS = (METAL, GLASS, SOURCE_CODE, DISK, MEMORY)
ZERO = (0.,) * 5
CODE = (0., 0., .4, 0., 0.)
SAMPLE = np.s_[11:69, 11:109]


def rows(stage, name='root'):
    data = stage.cache.captures[stage.nodes[name]].rows()
    return np.frombuffer(data, np.float32).reshape((-1, 45))[:, 13:]


def block(draw, inset=10, color=GREY):
    draw.add_rect_filled(inset, inset, 120-inset, 80-inset, color)


def test_three_levels_and_reverse(stage):
    live = [CODE]
    rule = style(textures=BASIS, texture=lambda parent, delta: parent + delta + live[0])

    def paint(draw):
        with rule:
            for i in (5, 10, 15):
                block(draw, i)
            with style(texture=lambda parent, delta: parent + delta - CODE):
                block(draw, 20)

    stage.show(paint)
    assert rows(stage)[:, 2] == pytest.approx([.4, .8, 1.2, .8])
    live[0] = (0., 0., -.4, 0., .75)
    assert not stage.frame()
    assert rows(stage)[:, 2] == pytest.approx([-.4, -.8, -1.2, -1.6])
    assert rows(stage)[:, 4] == pytest.approx([.75, 1.5, 2.25, 2.25])
    assert not stage.frame() and not stage.asked


def test_entering_and_shared_parent(stage):
    def paint(draw):
        with style(textures=BASIS, texture=(.2, 0, 0, 0, 0)):
            with style(texture=lambda parent, delta: parent + delta + (.3, 0, 0, 0, 0)):
                block(draw, 4)
                with style(texture=(.3, 0, 0, 0, 0)):
                    with style(texture=lambda parent, delta: parent + delta + CODE):
                        block(draw, 12)
    stage.show(paint)
    assert rows(stage)[0, :5] == pytest.approx((.5, 0, 0, 0, 0))
    assert rows(stage)[1, :5] == pytest.approx((.6, 0, .4, 0, 0))


@pytest.mark.parametrize('basis', [(MEMORY,), BASIS, TEST_BASIS])
def test_unpackable_channels(stage, basis):
    n = len(basis)
    def edit(parent, delta):
        *prefix, last = parent + delta
        return (*prefix, last + .75)
    def paint(draw):
        with style(textures=basis, texture=edit):
            block(draw)
    stage.show(paint)
    assert rows(stage)[0, :n] == pytest.approx((0.,)*(n-1) + (.75,))


def test_sibling_palettes_and_remap(stage):
    def paint(draw):
        with style(textures=BASIS, texture=(0, 0, 0, .7, .2)):
            block(draw, 2)
            for x, palette in ((8, (MEMORY, DISK)), (64, Palette((MEMORY, DISK), reset=True))):
                with style(textures=palette):
                    draw.add_rect_filled(x, 14, x + 48, 66, GREY)
    stage.show(paint)
    assert rows(stage)[1, :2] == pytest.approx((.2, .7))
    assert rows(stage)[2, :2] == pytest.approx((0, 0))


def test_permutation_and_strength(stage):
    v = (.8, .2, 0., 0., 0.)
    class Look:
        textures = BASIS
        texture = v
    rule = style(Look)
    def paint(draw):
        with rule:
            block(draw)
    first = stage.show(paint)[SAMPLE]
    Look.textures, Look.texture = BASIS[::-1], v[::-1]
    for _ in range(3):
        stage.frame()
    assert rows(stage)[0, :5] == pytest.approx(v[::-1])
    np.testing.assert_allclose(first, stage.image()[SAMPLE], atol=.001)
    Look.textures, Look.texture = BASIS, tuple(2*x for x in v)
    for _ in range(3):
        stage.frame()
    assert rows(stage)[0, :5] == pytest.approx(Look.texture)
    assert np.abs(first - stage.image()[SAMPLE]).max() > .04


@pytest.mark.parametrize('soft', (False, True))
def test_sweep(stage, soft):
    amount = [ZERO]
    scope = style(textures=Palette(BASIS, soft=soft), texture=lambda parent, delta: parent + delta + amount[0])
    def paint(draw):
        with scope:
            block(draw, color=MID)
    zero = stage.show(paint)[SAMPLE]
    programs = set(stage.cache.levels.programs)
    for index in range(5):
        held = {}
        for x in (0., .4, .999, 1., 1.001, 1.6, 4., .4, -.8, .4, 0.):
            amount[0] = tuple(x if i == index else 0 for i in range(5))
            assert not stage.frame()
            image = stage.image()[SAMPLE]
            assert rows(stage)[0, :5] == pytest.approx(amount[0])
            assert np.array_equal(zero[:, :, 3], image[:, :, 3])
            if x:
                assert np.abs(image - zero).max() > .002
            else:
                np.testing.assert_array_equal(image, zero)
            if x in held:
                np.testing.assert_array_equal(image, held[x])
            held[x] = image
        assert np.abs(held[1.001] - held[.999]).max() < .005
    assert set(stage.cache.levels.programs) == programs
    assert not stage.frame() and not stage.asked


def test_class_edit_and_effect(stage):
    class Look:
        textures = BASIS
        texture = ZERO
    shader = effect('return vec4(color.rgb * gain, color.a);', gain=.5)
    scope = style(Look, effect=shader)
    def paint(draw):
        with scope:
            block(draw)
    first = stage.show(paint)
    Look.texture = CODE
    for _ in range(3):
        stage.frame()
    assert rows(stage)[0, :6] == pytest.approx(CODE + (.5,))
    assert not np.array_equal(first, stage.image())
    Look.texture = ZERO
    for _ in range(3):
        stage.frame()
    np.testing.assert_array_equal(first, stage.image())


def test_wrapped_named_child_and_live_reseat(stage):
    live = [.4]
    def chip(draw):
        draw.add_rect_filled(1, 1, 21, 16, MID)
    a, b = stage.view('a', chip, 24, 18), stage.view('b', chip, 24, 18)
    def children(draw):
        a(left=0, top=0)
        b(left=40, top=0)
    wrap = stage.view('wrap', children, 72, 18)
    def local(parent, delta):
        return parent + delta + (0., 0., -parent[2], 0., parent[2])
    def paint(draw):
        with style(textures=BASIS, texture=lambda parent, delta: parent + delta + (0.,0.,live[0],0.,0.),
                   inside={a: style(texture=local)}):
            block(draw, 5)
            wrap(left=15, top=20)
    stage.show(paint)
    assert rows(stage, 'a')[0, :5] == pytest.approx((0, 0, 0, 0, .4))
    assert rows(stage, 'b')[0, :5] == pytest.approx((0, 0, .8, 0, 0))
    live[0] = -.2
    for _ in range(4):
        runs = stage.frame()
        assert len(set(runs)) == len(runs)
    assert rows(stage, 'a')[0, :5] == pytest.approx((0, 0, 0, 0, -.2))
    assert rows(stage, 'b')[0, :5] == pytest.approx((0, 0, -.4, 0, 0))
    assert not stage.frame() and not stage.asked


def test_empty_zero_and_cancellation(stage):
    def paint(draw):
        for index, mode in enumerate((None, (), ZERO, CODE)):
            x = 30 * index
            with style(textures=BASIS, texture=lambda parent, delta: parent + delta + CODE):
                draw.add_rect_filled(x, 0, x+29, 78, GREY)
                if mode is None:
                    context = style(textures=(), effect='return color;')
                elif mode == CODE:
                    context = style(texture=lambda parent, delta: parent + delta - CODE)
                elif mode == ZERO:
                    context = style(texture=lambda parent, delta: ZERO)
                else:
                    context = style(textures=())
                with context:
                    draw.add_rect_filled(x+2, 10, x+27, 70, MID)
    image = stage.show(paint)
    for i in (1, 2, 3):
        np.testing.assert_array_equal(image[12:68, 3:26], image[12:68, i*30+3:i*30+26])
    assert np.max(np.abs(rows(stage)[-1, :5])) < 1e-6


def test_invalid_and_repaired():
    with pytest.raises(ValueError, match='duplicate'):
        style(textures=(METAL, METAL))
    with pytest.raises(ValueError, match='generator'):
        style(textures=('missing',))
    with pytest.raises(ValueError, match='coordinates'):
        style(textures=BASIS, texture=(1, 2))
    assert style(textures=()).texture is not None
    assert style(textures=BASIS, texture=CODE).texture is not None
    with pytest.raises(ValueError, match='32'):
        material(style(textures=BASIS).texture, style(effect=effect('return color;', **{f'x{i}': 1. for i in range(28)})).effect)
