"""Faults found in the style prototype after its specification passed, one case each: what a
surface keeps of its styles when it goes, the reach of a view's own ground, light on a root view,
a view rastered by itself. The real path needs a reserved desktop:

    .venv/bin/pytest tests/test_style_faults.py
"""
import gc
import math
import weakref
from types import SimpleNamespace

import meltygui_imgui as imgui
import numpy
import pytest

import test_relative_style as base
from test_relative_style import rules                   # fixture
from meltygui.core.styling import relative_style
from meltygui import style


@pytest.fixture
def uncollected():
    """The collector off for the case: what goes, goes with its last holder and not with a later
    collection."""
    gc.collect()                            # what earlier cases left in cycles ends here, not in the case
    gc.disable()
    try:
        yield
    finally:
        gc.enable()


@pytest.fixture
def freed(monkeypatch, uncollected):
    """The addresses of the rules that end while the collector is off, as the binding is told them
    (`forget_style`)."""
    gone, forget = [], imgui.forget_style
    monkeypatch.setattr(imgui, 'forget_style', lambda address: (gone.append(address), forget(address)))
    return gone


def held(refs):
    """Which of the things behind these weak references are still there."""
    return [ref() is not None for ref in refs]


@pytest.mark.style_internal
def test_the_rules_a_surface_kept_go_with_it(rules, freed):
    """A surface keeps the rows its views pushed in their last run. It goes, and they go with it:
    its recorders do not hold it in a cycle that waits for the collector."""
    owner, levels = base.surface({1: 0})
    rules['app:view1'] = base.row(lambda parent, delta: parent)
    scope = owner.captures[1]
    scope.begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    owner.stack.append(1)
    with style(background=lambda parent, delta: parent + delta + 0.25):
        pushed = id(scope.told[-1][1])
    owner.stack.pop()
    scope.end_view(True)
    assert freed == []                      # kept for the next run to compare with
    del scope, owner, levels
    assert freed == [pushed]


def test_a_closed_surface_keeps_no_rule(rules, uncollected, monkeypatch):
    """The real surface: `close` lets go of the rows of its views, on the thread that closes it, and
    of its views themselves: what a body captured goes with the last name of the view."""
    from conftest import _ensure_gl_context
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()
    cache, told, captured = RetainedGui(calibration=False), [], []
    cache.melty_colors()

    def view():
        rule = lambda parent, delta: parent + delta + 0.375
        lift = style(background=rule)
        captured.append(weakref.ref(rule))

        @cache.gui(width=40, height=40)
        def card():
            rule = lambda parent, delta: parent + delta + 0.125
            with style(background=rule):
                told.append(weakref.ref(rule))
                imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (0.2, 0.2, 0.2, 1.0))
            lift.push()
            lift.pop()
        return card

    card = view()
    try:
        card()
        assert held(told + captured) == [True, True]
    finally:
        cache.close()
    assert held(told) == [False] and held(captured) == [True]
    del card
    assert held(captured) == [False]


@pytest.mark.style_internal
def test_a_closed_surface_releases_its_style_owner():
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    cache = RetainedGui(graphics=False)
    cache.close()
    assert cache.levels.owner is None and cache.levels not in relative_style.SURFACES


@pytest.mark.style_internal
def test_an_instrumented_function_goes_with_its_last_name():
    """A function a table names runs a dispatcher, whose constants hold its record: the record
    does not hold the function back, so the function, its closure and what that captured (a view
    of a closed surface, the styles of its body) go without the collector."""
    import weakref
    from meltygui.core.runtime import dispatch
    asker = SimpleNamespace(on=False, call=None)
    gc.collect()
    gc.disable()
    try:
        held = [object]

        def chip():
            return held
        record, alive = dispatch.instrument(chip, asker), weakref.ref(chip)
        assert record.function is chip and chip() is held
        del chip
        assert alive() is None and record.function is None
    finally:
        gc.enable()


def test_a_table_goes_with_the_last_style_that_holds_it(rules, uncollected):
    """A table remembers what it does with each thing it met (its steps). None of that holds
    the table back: it goes with the style that wrote it, and the styles of its rows and their
    rules with it."""
    def chip():
        return 'drawn'
    rule = lambda parent, delta: parent + delta + 0.0625
    look = style(background=rule)
    rule = weakref.ref(rule)
    outer = style(inside={chip: look})
    with outer:
        assert chip() == 'drawn'            # a thing a row names: the table keeps its step
    assert held([rule]) == [True]
    del outer, look
    assert held([rule]) == [False]


@pytest.mark.style_internal
def test_a_table_keeps_a_step_for_a_thing_a_row_names(rules):
    """What makes the case above one about steps: stock's table keeps them on itself."""
    def chip():
        return 'drawn'
    outer = style(inside={chip: style(background=lambda parent, delta: parent + delta + 0.0625)})
    with outer:
        chip()
    assert outer.inside.steps


def test_the_row_a_table_gives_a_view_does_not_keep_the_table(rules, uncollected, monkeypatch):
    """The real surface: a view that a row names takes a row of its own, which holds the table in
    force inside it. The table remembers that row and is not kept by it."""
    from conftest import _ensure_gl_context
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()
    cache, told = RetainedGui(calibration=False), []
    cache.melty_colors()

    def views():
        rule = lambda parent, delta: parent + delta + 0.03125
        look = style(background=rule)
        told.append(weakref.ref(rule))

        @cache.gui(width=20, height=20)
        def chip():
            imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (0.2, 0.2, 0.2, 1.0))

        @cache.gui(width=40, height=40)
        def card():
            with style(inside={chip: look}):
                chip(left=10, top=10)
        return card

    card = views()
    try:
        card()
        assert held(told) == [True]
    finally:
        cache.close()
    del card
    assert held(told) == [False]


# --- What a block costs: a push that is as it was makes nothing ------------------------------------

@pytest.mark.style_internal
def test_a_block_that_opens_again_as_it_was_keeps_its_row(rules):
    """The very style, pushed at the same place of a body over the same row and under the same
    table as in the last run, has the row of that run: nothing is made for it. Another table (a
    rule of `inside` that answers anew) or another row under it makes another."""
    owner, levels = base.surface({1: 0})
    rules['app:view1'] = base.row(lambda parent, delta: parent)
    scope, more = owner.captures[1], [{}]
    lift = style(background=lambda parent, delta: parent + delta + 0.1)
    other = style(radius=lambda parent: parent + 1.0)
    asks = style(inside=lambda parent: parent | more[0])

    def run(outer):
        scope.begin_view(10.0, 10.0, 0.0, 0.0, b'view')
        owner.stack.append(1)
        with outer:
            with asks:
                rows = list(levels.stacks[1])
        owner.stack.pop()
        scope.end_view(True)
        return rows

    run(lift)
    first = run(lift)                       # (a body that pushed other styles than in its last run runs once in full)
    again = run(lift)
    assert again[0] is first[0] and again[1] is first[1]
    more[0] = {float: lift}
    asked = run(lift)                       # the rule answers another table: the block's row is another
    assert asked[0] is first[0] and asked[1] is not first[1] and asked[1]['inside'] is not first[1]['inside']
    assert run(lift)[1] is asked[1]
    under = run(other)                      # another style under it: both rows are others
    assert under[0] is not first[0] and under[1] is not asked[1] and under[1]['radius'] is other.radius
    assert relative_style.OPEN[0] == 0


def test_a_surface_with_no_table_and_no_effect_asks_nothing_once_a_frame(stage):
    """Colour rules and blocks without a table leave the frames idle. The rule that answers the
    table of a block is asked as frames arrive, for as long as the block is there."""
    asked = []
    lift = style(background=lambda parent, delta: parent + delta + 0.1)
    asks = style(inside=lambda parent: asked.append(1) or parent)
    block = [lift]

    def paint(draw_list):
        with block[0]:
            draw_list.add_rect_filled(10, 10, 50, 40, MID)
    stage.show(paint)
    assert stage.frame() == [] and stage.asked == 0 and not asked
    block[0] = asks
    stage.again()
    del asked[:]
    stage.frame()
    assert asked                                        # asked again as a frame arrives, while its block is there
    block[0] = lift
    stage.again()
    del asked[:]
    stage.frame()
    assert not asked                                    # the block is gone: nothing is asked


@pytest.mark.style_internal
def test_what_a_frame_asks_of_the_styles_hangs_on_one_flag(rules):
    """What the new code asks once a frame (the rule of a block's table, a look that moves, a
    table a body left in force) hangs on one flag of the surface, which a frame tests and no
    more. Colour rules and blocks without a table leave it down; a table that a rule answers
    raises it for as long as the block is there."""
    owner, levels = base.surface({1: 0})
    rules['app:view1'] = base.row(lambda parent, delta: parent)
    scope, asked = owner.captures[1], []
    lift = style(background=lambda parent, delta: parent + delta + 0.1)
    asks = style(inside=lambda parent: asked.append(1) or parent)

    def run(*blocks):
        scope.begin_view(10.0, 10.0, 0.0, 0.0, b'view')
        owner.stack.append(1)
        for block in blocks:
            block.push()
        owner.stack.pop()
        scope.end_view(True)

    run(lift)
    levels.refresh()
    assert levels.live is False and not asked
    run(asks)
    assert levels.live is True
    del asked[:]
    levels.refresh()
    assert asked and levels.live is True                # asked again, once a frame, while its block is there
    run(lift)
    levels.refresh()
    del asked[:]
    levels.refresh()
    assert levels.live is False and not asked           # the block is gone: nothing is asked


# --- Effects: the real path (tests/test_style_effect.py has the stage and the bodies) -------------

from test_style_effect import (DARK, GREEN, GREY, KEEP, MID, PALE, PLACE, RED, WHITE, close, effect, light, seam,
                               stage, under, written)      # `stage`: a fixture


def test_a_ground_a_body_paints_reaches_past_the_rectangle_of_its_view(stage):
    """A view with no `tint` that paints its own background, called under an effect with reach:
    the fill that covers the view is its ground as a tint is, and what is under it is drawn in
    the view around it, not cut at the view's own edge."""
    halo = effect(GREEN, reach=8)
    chip = stage.view('chip', lambda draw_list: draw_list.add_rect_filled(0, 0, 30, 20, GREY), 30, 20)

    def paint(draw_list):
        with style(effect=halo):
            chip(left=45, top=30)
    image = stage.show(paint)
    close(image[40, 60], light(0.2))                    # the view's own ground
    close(image[40, 41], (0.0, 1.0, 0.0))               # 4 px left of the view
    close(image[26, 60], (0.0, 1.0, 0.0))               # 4 px above it
    close(image[53, 70], (0.0, 1.0, 0.0))               # 4 px below it
    close(image[40, 30], light(0.1))                    # 15 px left: past its reach


def test_a_fill_inside_a_view_keeps_its_reach_inside_that_view(stage):
    """Only a view's ground reaches past it: a smaller fill of its body is cut at the view's
    edge, as all a view draws is."""
    look = style(effect=effect(GREEN, reach=8))

    def fill(draw_list):
        with look:
            draw_list.add_rect_filled(0, 4, 20, 16, GREY)
    chip = stage.view('chip', fill, 30, 20, tint=DARK)
    image = stage.show(lambda draw_list: chip(left=45, top=30))
    close(image[40, 70], (0.0, 1.0, 0.0))               # right of the fill, inside the view
    close(image[40, 41], light(0.1))                    # left of the view: cut at its edge


def test_light_that_covers_nothing_is_kept_on_a_view_with_no_ground(stage):
    """A glow adds light and covers nothing (alpha 0). A root with no `tint` has no ground under
    it, and its texture is straight alpha, which holds no colour without cover: the light is
    written under the least cover that carries it, so whoever draws the texture adds it back
    (colour times cover) and keeps what is under it."""
    glow = written('glow')

    def paint(draw_list):
        with style(effect=glow):
            draw_list.add_rect_filled(50, 30, 70, 50, GREY)
    image = stage.show(paint, tint=None)
    near = image[40, 46]                                # 3.5 px left of the shape
    lit = numpy.array((1.0, 0.6, 0.2)) * math.exp(-3.5 / 8.0)
    numpy.testing.assert_allclose(near[:3] * near[3], lit, rtol=0.03)
    assert 0.0 < near[3] < 0.02                         # and next to no cover: the ground under it stays
    close(image[40, 60], light(0.2))                    # the shape, opaque over its glow
    assert image[40, 60, 3] == 1.0
    assert not image[40, 10].any()                      # 40 px left: past its reach, nothing


def test_a_shadow_on_a_view_with_no_ground_is_its_cover(stage):
    """What that leaves as it was: a shadow is cover with no light, and a see-through fill its colour."""
    shadow = written('shadow')

    def paint(draw_list):
        with style(effect=shadow):
            draw_list.add_rect_filled(40, 30, 80, 50, GREY)
        draw_list.add_rect_filled(4, 4, 24, 12, (1.0, 0.5, 0.25, 0.5))
    image = stage.show(paint, tint=None)
    below = image[53, 60]                               # 3.5 px below the shape, in its shadow
    assert not below[:3].any() and 0.1 < below[3] < 0.35
    numpy.testing.assert_allclose(image[8, 12], (*base.light(1.0)[:1], base.light(0.5)[0], base.light(0.25)[0], 0.5), atol=0.02)


@pytest.mark.parametrize('shared', [False])
def test_the_light_of_a_view_rastered_by_itself_falls_on_the_view_around_it(stage, shared):
    """Who draws such a texture: the pass of the view around it. The light is added to that
    view's ground, which keeps its own colour under it."""
    glow = written('glow')

    def lamp(draw_list):
        with style(effect=glow):
            draw_list.add_rect_filled(20, 15, 40, 25, GREY)
    chip = stage.view('chip', lamp, 60, 40)             # no tint: nothing of its own under the glow
    image = stage.show(lambda draw_list: chip(left=30, top=20))
    lit = numpy.array((1.0, 0.6, 0.2)) * math.exp(-3.5 / 8.0)
    close(image[40, 46], light(0.1) + lit)              # 3.5 px left of the shape, on the root's ground
    close(image[40, 60], light(0.2))
    close(image[10, 10], light(0.1))


@pytest.mark.parametrize('shared', [True, False])
def test_what_is_behind_a_shape_is_all_that_was_drawn_before_it(stage, shared):
    """The pass is copied for a shape that reads what is behind it, and from then on only where
    it was drawn since: each shape sees the ones before it, the plain fills between them, and
    what was there from the start."""
    moved = effect('return behind(p + shift);', shift=(0.0, 0.0))
    red, left, far = style(effect=RED), style(effect=moved(shift=(-60.0, 0.0))), style(effect=moved(shift=(-30.0, 30.0)))

    def paint(draw_list):
        seam(draw_list)                                             # grey left of x 60, pale right of it
        with red:
            draw_list.add_rect_filled(10, 10, 30, 30, MID)          # A: red, by a program that reads nothing
        with left:
            draw_list.add_rect_filled(70, 10, 90, 30, MID)          # B shows A: the first copy is the whole pass
        draw_list.add_rect_filled(10, 50, 30, 70, WHITE)            # a plain fill, drawn after that copy
        with left:
            draw_list.add_rect_filled(70, 50, 90, 70, MID)          # C shows the plain fill
            draw_list.add_rect_filled(100, 5, 110, 15, MID)         # D shows the seam's grey at x 40, as copied first
        with far:
            draw_list.add_rect_filled(100, 20, 110, 30, MID)        # E shows C, 30 px below and 30 left of it
    image = stage.show(paint)
    close(image[20, 20], (1.0, 0.0, 0.0))
    close(image[20, 80], (1.0, 0.0, 0.0))               # B
    close(image[60, 80], light(1.0))                    # C
    close(image[10, 105], light(0.2))                   # D
    close(image[25, 105], light(1.0))                   # E: C, which shows the plain fill
    close(image[40, 100], light(0.8))                   # and the seam is as it was


def test_a_look_is_told_once_in_a_run_however_often_its_block_opens(stage):
    """A block around each of many fills: the binding is handed the effects once, and each
    later block the telling it has."""
    look = style(effect=effect(RED))

    def paint(draw_list):
        for at in range(8):
            with look:
                draw_list.add_rect_filled(4 + 14 * at, 10, 14 + 14 * at, 30, MID)
    image = stage.show(paint)
    for at in range(8):
        close(image[20, 9 + 14 * at], (1.0, 0.0, 0.0))
    close(image[20, 16], light(0.1))                    # between two of them


@pytest.mark.style_internal
def test_the_binding_is_handed_a_look_once_in_a_run(stage):
    """The case above as stock keeps it cheap: one telling for all the blocks of the run."""
    test_a_look_is_told_once_in_a_run_however_often_its_block_opens(stage)
    assert len(stage.cache.captures[stage.nodes['root']].looks_run) == 1


def test_the_ground_of_a_view_with_a_texture_of_its_own_reaches_past_it(stage):
    """The shared pass, where the cache policy gives a view a texture of its own: that texture is
    the view's rectangle and holds nothing past it, so what is under the view's ground is drawn
    by the pass that draws the texture, around it."""
    halo = effect(GREEN, reach=8)
    chip = stage.view('chip', lambda draw_list: None, 30, 20, tint=GREY)

    def paint(draw_list):
        with style(effect=halo):
            chip(left=45, top=30)
    stage.cache.raster_policy.choose = lambda *observation, **context: True     # the policy wants every view kept
    stage.show(paint)
    for _ in range(3):
        stage.frame()
    assert stage.cache.gpu.is_raster(stage.nodes['chip'])     # it has one
    image = stage.image()
    close(image[40, 60], light(0.2))                    # the view's own ground
    close(image[40, 41], (0.0, 1.0, 0.0))               # 4 px left of the view
    close(image[26, 60], (0.0, 1.0, 0.0))               # 4 px above it
    close(image[53, 60], (0.0, 1.0, 0.0))               # 4 px below it
    close(image[40, 30], light(0.1))                    # 15 px left: past its reach


def test_a_view_that_reads_what_is_behind_it_gets_no_texture_of_its_own(stage):
    """The cache policy would keep a view as a texture of its own, which holds nothing behind the
    view: one whose effect reads what is behind its shapes stays in the pass of the view around it."""
    glass = effect('return behind(p + shift);', shift=(-40.0, 0.0))
    look = style(effect=glass)

    def pane(draw_list):
        with look:
            draw_list.add_rect_filled(0, 0, 30, 20, MID)
    chip = stage.view('chip', pane, 30, 20)

    def paint(draw_list):
        seam(draw_list)                                 # grey left of x 60, pale right of it
        chip(left=80, top=30)                           # shows what is 40 px to its left: the grey, then the pale
    stage.show(paint)
    cache = stage.cache
    cache.raster_policy.choose = lambda *observation, **context: True       # the policy wants every view kept
    for _ in range(6):
        cache.invalidate_id(stage.nodes['root'])
        stage.frame()
    image = stage.image()
    close(image[40, 85], light(0.2))                    # 45 px left of it: the grey half
    close(image[40, 105], light(0.8))                   # 65: the pale half


@pytest.mark.style_internal
def test_a_view_that_reads_what_is_behind_it_is_left_out_of_the_cache(stage):
    """The case above as stock draws it: the policy leaves the view in the pass around it."""
    test_a_view_that_reads_what_is_behind_it_gets_no_texture_of_its_own(stage)
    assert stage.cache.gpu.raster(stage.nodes['chip'], True)        # it had no texture of its own


@pytest.mark.style_internal
def test_linked_uniforms_identify_moving_effects_and_backdrops(stage):
    levels = stage.cache.levels

    def usage(body):
        look = style(effect=body).effect
        levels.ready(look)
        return levels.programs[look.parts[0][0].number][1]

    assert usage('return vec4(fract(time));') == (True, False, False)
    assert usage('return vec4(mouse, 0.0, 1.0);') == (False, True, False)
    assert usage('float timeline = 0.5; return color * timeline;') == (False, False, False)
    assert usage('return behind(p);') == (False, False, True)


def kept_glass(stage, nested):
    """`chip` over the seam (in `box` when `nested`), kept as a texture by a policy that keeps every
    view, with glass in it while `active[0]`: gives `active` and the view that is kept."""
    active = [False]
    glass = style(effect=effect('return behind(p + shift);', shift=(-40.0, 0.0)))

    def pane(draw_list):
        with glass if active[0] else style():
            draw_list.add_rect_filled(0, 0, 30, 20, MID)
    chip = stage.view('chip', pane, 30, 20)
    box = stage.view('box', lambda draw_list: chip(left=0, top=0), 32, 24) if nested else chip

    def paint(draw_list):
        seam(draw_list)
        box(left=80, top=30)
    stage.cache.raster_policy.choose = lambda *args, **kwargs: True
    stage.show(paint)
    node = stage.nodes['box' if nested else 'chip']
    assert stage.cache.gpu.is_raster(node)              # kept before the glass comes
    return active, node


@pytest.mark.parametrize('nested', [False, True])
def test_glass_in_an_already_cached_view(stage, nested):
    active, _ = kept_glass(stage, nested)
    for active[0] in (True, False, True):
        image = stage.again('chip')
        if active[0]:
            close(image[40, 85], light(0.2))
            close(image[40, 105], light(0.8))
        else:
            close(image[40, 85], light(0.5))


@pytest.mark.style_internal
@pytest.mark.parametrize('nested', [False, True])
def test_glass_takes_the_view_it_is_in_out_of_the_cache(stage, nested):
    """The case above as stock draws it: the kept view is no texture while glass is in it, and
    one again when the glass goes."""
    active, node = kept_glass(stage, nested)
    for active[0] in (True, False, True):
        stage.again('chip')
        assert bool(stage.cache.gpu.is_raster(node)) is not active[0]


@pytest.mark.parametrize('body', ['/* fixed over time */ return color;', 'float unused = time; return color;',
                                  'return colour * time;', 'float timeline = 0.5; return color * timeline;'])
def test_only_active_uniforms_keep_drawing(stage, body):
    def paint(draw_list):
        with style(effect=body):
            draw_list.add_rect_filled(10, 10, 70, 60, MID)
    stage.show(paint)
    for _ in range(3):
        assert stage.frame() == [] and stage.asked == 0


def test_failure_while_opening_an_effect_unwinds_its_block(stage):
    def bad():
        raise ValueError('bad reach')

    def leaf():
        pass

    block = style(inside={leaf: style(effect=effect(GREEN, reach=1)(reach=bad))})
    failed, past = [], []

    def paint(draw_list):
        with block:
            try:
                leaf()
            except ValueError:
                failed.append(True)
            draw_list.add_rect_filled(5, 5, 20, 20, MID)        # in the block: nothing of the row is open
        try:
            leaf()                                              # past it: its table is over
        except ValueError:
            past.append(True)
        draw_list.add_rect_filled(30, 5, 45, 20, MID)

    image = stage.show(paint)
    assert failed and not past
    close(image[12, 12], light(0.5))
    close(image[12, 37], light(0.5))


def test_discarded_shaders_leave_the_cache(stage):
    body = ['return color;']
    keep = style(effect=GREEN)

    def paint(draw_list):
        with keep:
            draw_list.add_rect_filled(5, 5, 20, 20, MID)
        with style(effect=body[0]):
            draw_list.add_rect_filled(30, 5, 50, 20, MID)
    stage.show(paint)
    for index in range(96):
        body[0] = f'return color; // edit {index}'
        stage.cache.invalidate_id(stage.nodes['root'])
        stage.frame()
    close(stage.image()[12, 12], (0.0, 1.0, 0.0))     # the one still in use stays


@pytest.mark.style_internal
def test_the_programs_of_discarded_shaders_are_let_go(stage):
    test_discarded_shaders_leave_the_cache(stage)
    assert len(stage.cache.levels.programs) < 96


def test_an_effect_under_a_margin_is_given_the_fill_as_it_is_drawn(stage):
    """A margin moves and sizes a fill after the body painted it (the binding's cascade). The
    fill under an effect is placed as any fill is, its round corners with it, and the effect is
    given the rectangle it is drawn in: `p`, `size`, and what goes under it out to its reach.
    (Where the margin puts the fill is the layout's choice: it is read from the plain picture.)"""
    look = [None]
    chip = stage.view('chip', lambda draw_list: None, 30, 20, tint=MID)

    def paint(draw_list):
        with style(margin=3.0, radius=lambda: 6.0):
            with under(look[0]):
                draw_list.add_rect_filled(8, 8, 112, 72, GREY)      # holds the chip (stock: 3 px in at each side, 3 px down)
                chip(left=40, top=30)
    stage.show(paint)
    plain = stage.again('chip')
    (left, right), (top, bottom) = spanned(plain[40, :, 0]), spanned(plain[:, 60, 0])     # stock: x 11 to 109, y 11 to 75
    width, height = right - left, bottom - top
    look[0] = KEEP
    numpy.testing.assert_allclose(stage.again('chip'), plain, atol=0.004)       # its corners too
    look[0] = [effect(GREEN, reach=6), PLACE]
    image = stage.again('chip')
    assert image[40, left + 1, 0] == pytest.approx(1.5 / width, abs=0.01)       # `p.x / size.x` across the fill as drawn
    assert image[40, right - 2, 0] == pytest.approx((width - 1.5) / width, abs=0.01)
    assert image[bottom - 8, 60, 1] == pytest.approx((height - 7.5) / height, abs=0.01)
    close(image[40, left - 4], (0.0, 1.0, 0.0))         # 4 px left of it: under it, out to its reach
    close(image[bottom + 3, 60], (0.0, 1.0, 0.0))       # 4 px below it
    close(image[40, left - 8], light(0.1))              # 8 px left: past its reach


def spanned(line):
    """Where a GREY fill is drawn along a line of a picture: its first pixel and the one after its last."""
    grey = numpy.flatnonzero(numpy.abs(line - light(0.2)[0]) < 0.01)
    assert grey.size, 'expected a visible grey fill'
    return grey[0], grey[-1] + 1


@pytest.mark.style_internal
def test_rules_that_hold_styles_which_give_the_same_are_one_rule():
    """A rule of a table that hands on a style made for it, written anew: the same code around a
    style that gives the same is the same rule, so the table around it is the one it was. A
    style that gives something else makes another."""
    def made(size):
        small = style(font_size=size)
        return style(inside=lambda parent: parent | {float: small})
    assert made(13.0).inside is made(13.0).inside
    assert made(13.0).inside is not made(14.0).inside
    held = lambda size: style(inside=lambda parent, small=style(font_size=size): parent | {float: small})    # as a default
    assert held(13.0).inside is held(13.0).inside and held(13.0).inside is not held(14.0).inside
    assert style(inside={base.SimpleNamespace: made(13.0)}).inside is style(inside={base.SimpleNamespace: made(13.0)}).inside


# --- A window that is closed: tests/editor_host.py, as the cases of test_style_inside.py run ------

import test_style_inside as cases
from test_relative_style import typeface                # fixture
from test_style_inside import leaves                    # fixture: the view that draws a Tag


def test_a_closed_window_keeps_none_of_the_styles_its_views_were_drawn_under(typeface, uncollected):
    """An app as the cases draw one: a window and its surface, a collection, rows by type and by
    path, a row whose table is a rule, a swapped view, an effect. The window is closed and
    stays (the fixture's own closures hold its host, as an app's own objects may hold a
    window); the app lets go of its view, which held the styles. Every rule goes then, with the
    collector off: nothing the closed window, its surface or the tables remember holds one."""
    rules_made = []

    def app():
        tone, bigger = lambda parent, delta: parent + delta + 0.0078125, lambda parent: parent + 3.0
        lift = style(background=tone, effect=effect(KEEP))
        rows = lambda parent: parent | {float: lift}
        inner = style(inside=rows)
        table = {cases.Dog: inner, str: cases.SMALL, (cases.tabs, cases.tab): cases.swap(cases.fancy_tab),
                 (cases.fancy_tab, cases.button): style(font_size=bigger)}
        rules_made.extend([weakref.ref(rule) for rule in (tone, rows, bigger)])

        def body():
            with style(inside=table):
                cases.pet(cases.REX, key='rex')
                cases.tabs(cases.TITLES, name='tabs')
        return cases.bodied(body)

    host = typeface(app())
    host.settle()
    assert cases.DREW['tab one'] == 'fancy_tab' and cases.fonts()['rex.name'] == 13
    host.close()
    assert held(rules_made) == [True] * 3   # the app's view holds its styles, and the host holds the view
    host.view = host.arguments = host.result = None     # the app lets go of it: the host, its window and its surface stay
    assert held(rules_made) == [False] * 3


def test_a_collection_keys_its_rows_by_the_string_it_always_did(typeface, leaves, monkeypatch):
    """The rows of a collection keep the identity they had before there were tables (the keys
    from the top as text, which saved row states are found by). What a table reads, the keys
    themselves, is carried by that string (keyed.py: `KeyPath`), so a row of a table reaches a
    value under any key: one with the separator in it, a number, a tuple."""
    called = row_keys(typeface, monkeypatch)
    assert all(isinstance(key, str) for key in called)
    assert {str(key) for key in called} == set(KEYED)
    assert {tag: base.SEEN.get(tag) for tag in cases.CRATE} == cases.at(22, cases.CRATE)


@pytest.mark.style_internal
def test_the_string_of_a_row_carries_its_keys(typeface, leaves, monkeypatch):
    """What a table reads of that string (keyed.py: `KeyPath.parts`): the keys themselves."""
    assert {str(key): key.parts for key in row_keys(typeface, monkeypatch)} == KEYED


GAP, PAIR = '\x1f', ('x', 'y')
# The key of each row of `cases.crate()` as text, and the keys it carries.
KEYED = {f"{GAP}'a/b'": ('a/b',), f'{GAP}7': (7,), f'{GAP}{PAIR!r}{GAP}{hash(PAIR)}': (PAIR,), f"{GAP}'x'{GAP}'y'": ('x', 'y')}


def row_keys(typeface, monkeypatch):
    """The keys a collection under a (dict, Tag) row calls the views of its rows with."""
    from meltygui.view.common import dict_view
    called, find = [], dict_view.default_for

    def found(value, key):
        view = find(value, key)
        if view is dict_view.draw_collection:
            return view

        def seen(*values, **arguments):
            called.append(arguments['key'])
            return view(*values, **arguments)
        return seen
    monkeypatch.setattr(dict_view, 'default_for', found)
    cases.settled(typeface, cases.collection({(dict, cases.Tag): cases.BIG}, cases.crate()))
    return called


def test_a_key_that_carries_its_keys_is_the_view_its_string_names(rules, monkeypatch):
    """A view called with such a key is the one its text names: declared under the plain string,
    as a state saved before was, with nothing of the keys kept in the call."""
    from conftest import _ensure_gl_context
    from meltygui.core.rendering.keyed import KeyPath
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()
    cache, key, nodes, counts, value = RetainedGui(calibration=False), ["\x1f'a'"], [], [], [0.0]
    cache.melty_colors()

    @cache.gui(width=20, height=20)
    def chip(input_value: float = 0.0, count=0, draw_state=None):
        if not count:
            draw_state.count = 1                        # seed once so a redraw makes no further edit
        nodes.append(cache.current)
        counts.append(count)

    @cache.gui(width=40, height=40)
    def card():
        chip(value[0], key=key[0])

    def frame():
        cache._take_later()
        cache.flush()
        with cache.frame():
            card()
        cache.flush()

    try:
        frame()
        key[0], value[0] = KeyPath("\x1f'a'", ('a',)), 1.0     # (another value, so that its body runs)
        cache.invalidate(card)
        frame()
        assert len(nodes) == 2 and nodes[0] == nodes[1] and counts == [0, 1]
        key[0] = KeyPath("\x1f'a'", ('a',))            # as a collection does in every run: another object, the same text
        cache.invalidate(card)
        frame()
        assert len(nodes) == 2                          # the call is as it was: finished without its body
        key[0] = KeyPath("\x1f'b'", ('b',))
        cache.invalidate(card)
        frame()
        assert nodes[2] != nodes[0] and counts[2] == 0
    finally:
        cache.close()


@pytest.mark.parametrize('shared', [False])
@pytest.mark.parametrize('ground', ['tint', 'fill'])
def test_the_ground_of_a_view_reaches_past_it_when_every_view_is_rastered_alone(stage, shared, ground):
    """`Toggles.Rust.auto_cache` off: every view is a texture of its own size, which holds nothing
    past the view. What is under a view's ground (its tint, or a fill of its body that covers
    it) is drawn by the raster of the view around it, before that texture and around it."""
    halo = effect(GREEN, reach=8)
    if ground == 'tint':
        chip = stage.view('chip', lambda draw_list: None, 30, 20, tint=GREY)
    else:
        chip = stage.view('chip', lambda draw_list: draw_list.add_rect_filled(0, 0, 30, 20, GREY), 30, 20)

    def paint(draw_list):
        draw_list.add_rect_filled(100, 0, 120, 80, PALE)            # drawn before the view: its reach lies over it
        with style(effect=halo):
            chip(left=45, top=30)
        draw_list.add_rect_filled(0, 0, 44, 6, WHITE)               # and after it: over nothing of the reach
    image = stage.show(paint)
    close(image[40, 60], light(0.2))                    # the view's own ground
    close(image[40, 41], (0.0, 1.0, 0.0))               # 4 px left of the view
    close(image[26, 60], (0.0, 1.0, 0.0))               # 4 px above it
    close(image[53, 70], (0.0, 1.0, 0.0))               # 4 px below it
    close(image[40, 79], (0.0, 1.0, 0.0))               # 4 px right of it
    close(image[40, 30], light(0.1))                    # 15 px left: past its reach
    close(image[40, 110], light(0.8))                   # the fill drawn before it, past its reach
    close(image[3, 20], light(1.0))


@pytest.mark.parametrize('shared', [False, True])
def test_the_ground_of_a_view_reaches_past_it_in_a_view_that_scrolls(stage, shared):
    """A view that scrolls places the views in it by where they are, not by a command of its own:
    the reach of their grounds is drawn there too, rastered alone or in the shared pass."""
    halo = effect(GREEN, reach=8)
    chip = stage.view('chip', lambda draw_list: None, 30, 20, tint=GREY)

    def body():
        stage.nodes['root'] = stage.cache.current
        with style(effect=halo):
            chip(left=45, top=30)
    body.__name__ = body.__qualname__ = 'scrolling root'
    stage.sizes['root'] = (120, 80)
    stage.root = stage.cache.gui(width=120, height=80, listen=(), tint=DARK, scroll=True)(body)
    for _ in range(4):
        stage.frame()
    image = stage.image()
    close(image[40, 60], light(0.2))                    # the view's own ground
    close(image[40, 41], (0.0, 1.0, 0.0))               # 4 px left of the view
    close(image[26, 60], (0.0, 1.0, 0.0))               # 4 px above it
    close(image[53, 70], (0.0, 1.0, 0.0))               # 4 px below it
    close(image[40, 30], light(0.1))                    # 15 px left: past its reach
