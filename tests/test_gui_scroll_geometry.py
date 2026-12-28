"""State-backed relative geometry and cached viewport scrolling."""
from collections import Counter

import pytest

from meltygui.core.rendering.retained_gui_prototype import RetainedGui


def list_scene(count=1000, graphics=False, state_registry=None):
    cache = RetainedGui(graphics=graphics, state_registry=state_registry)
    calls = Counter()
    ids = {}

    @cache.gui(width=200, height=20)
    def row(input_value, cache=None):
        calls[input_value] += 1
        ids[input_value] = cache.current
        if graphics:
            from meltygui import imgui
            color = 0xFF0000FF if input_value % 2 == 0 else 0xFF00FF00
            imgui.get_window_draw_list().add_rect_filled(0, 0, 200, 20, color)
        cache.region('row', (0, 0, 200, 20))

    @cache.gui(width=200, height=100, scroll=True)
    def viewport(input_value, draw_state=None, cache=None):
        calls['viewport'] += 1
        ids['viewport'] = cache.current
        for i in range(count):
            row(i, key=i, left=0, top=i*20)
        return False, draw_state

    with cache.frame(): state = viewport(None)[1]
    return cache, state, calls, ids, viewport


def test_scroll_culls_and_reuses_child_bodies_without_moving_local_coordinates():
    cache, state, calls, ids, _ = list_scene()
    try:
        assert calls == Counter({**{i: 1 for i in range(5)}, 'viewport': 1})
        hidden = cache.graph.info(ids['viewport'])['children'][-1]
        assert cache.states[hidden].unique == cache.uniques[hidden]
        assert cache.position(hidden) == (0, 999*20)
        assert calls['viewport'] == 1 and len(calls) == 6
        before = cache.graph.geometry_stats()
        state.scroll_offset = (0, 400)
        cache.flush()
        assert calls['viewport'] == 1
        assert set(calls) == {*range(5), *range(20, 25), 'viewport'}
        assert (cache.states[ids[20]].left, cache.states[ids[20]].top) == (0, 400)
        assert cache.position(ids[20]) == (0, 0)
        assert cache.graph.hits(10, 10)[1][0][0] == ids[20]
        after = cache.graph.geometry_stats()
        assert after[0]-before[0] < 100  # Local candidates, not the 1000 declarations.
        previous = calls.copy()
        state.scroll_offset = (0, 0)
        cache.flush()
        assert calls == previous
    finally:
        cache.close()


def test_mid_frame_coordinate_conversion_and_unrelated_root_cache_hits():
    cache = RetainedGui(graphics=False)
    graph = cache.graph
    def add(parent, key, pos, size=(100, 100)):
        n = graph.declare(parent, 1, key, None, {}, (*pos, *size), False)
        graph.begin(n)
        return n
    a = add(0, 'a', (100, 200), (500, 500))
    b = add(a, 'b', (30, 40))
    c = add(b, 'c', (5, 6))
    graph.commit(c, (False, None), False)
    graph.commit(b, (False, None), False)
    graph.commit(a, (False, None), False)
    other = add(0, 'other', (500, 600))
    graph.commit(other, (False, None), False)
    try:
        assert graph.origin(c) == (135, 246)
        assert graph.origin(c, b, True) == (5, 6)
        graph.origin(other)
        graph.state(a).scroll_offset = (10, 20)
        assert graph.origin(c) == (125, 226)
        assert graph.convert_point((0, 0), c, a, False, True) == (35, 46)
        assert graph.convert_point((0, 0), c, other) == (-375, -374)
        before = graph.geometry_stats()[1]
        for _ in range(100):
            assert graph.origin(c) == (125, 226)
            assert graph.origin(other) == (500, 600)
        assert graph.geometry_stats()[1] == before
        graph.state(b).left, graph.state(b).top = (60, 70)
        assert graph.origin(c) == (155, 256)
        assert graph.info(c)['executions'] == 1
    finally:
        cache.close()


def test_state_identity_and_geometry_survive_hide_show_and_checkpoint():
    cache = RetainedGui(graphics=False)
    instances = []
    @cache.gui(inject={'local': list})
    def window(input_value, draw_state=None, local=None):
        instances.append((draw_state, local))
    @cache.gui
    def root(input_value):
        if input_value: window(None, name='window', melty_window=True,
                               initial={'width': 250, 'height': 150, 'left': 10, 'top': 20})
    try:
        with cache.frame(): root(True)
        state, local = instances[-1]
        local.append('kept')
        state.left, state.top = (80, 90)
        state.width, state.height = 350, 220
        cache.flush()
        with cache.frame(): root(False)
        cache.prepare_save()
        assert not cache.graph.windows()
        with cache.frame(): root(True)
        assert instances[-1][0] is state and instances[-1][1] is local
        assert local == ['kept']
        assert cache.graph.info(cache.graph.windows()[0])['rect'] == (80, 90, 350, 220)
    finally:
        cache.close()


def test_nested_wheel_routes_to_inner_then_outer_at_boundary():
    cache = RetainedGui(graphics=False)
    ids = {}
    @cache.gui(width=100, height=20)
    def row(input_value): pass
    @cache.gui(width=100, height=100, scroll=True)
    def inner(input_value, cache=None):
        ids['inner'] = cache.current
        for i in range(20): row(i, key=i, left=0, top=i*20)
    @cache.gui(width=150, height=150, scroll=True)
    def outer(input_value, cache=None):
        ids['outer'] = cache.current
        inner(None, left=10, top=10)
        row(None, key='end', left=0, top=500)
    try:
        with cache.frame(): outer(None)
        assert cache.scroll_at((20, 20), (0, 40))
        cache.flush()
        assert cache.states[ids['inner']].scroll_offset == (0, 40)
        assert cache.states[ids['outer']].scroll_offset == (0, 0)
        cache.states[ids['inner']].scroll_offset = (0, 300)
        assert cache.scroll_at((20, 20), (0, 40))
        cache.flush()
        assert cache.states[ids['outer']].scroll_offset == (0, 40)
        assert cache.graph.hits(20, 200)[1] == []
    finally:
        cache.close()


def test_viewport_gpu_translation_and_cached_pixels(gl_context):
    import numpy as np
    from test_retained_gui_gpu import pixels
    cache, state, calls, ids, _ = list_scene(graphics=True)
    try:
        texture = cache.gpu.texture(ids['viewport'])
        image = np.flipud(pixels(texture, 200, 100))
        assert tuple(image[10, 10]) == (255, 0, 0, 255)
        assert tuple(image[30, 10]) == (0, 255, 0, 255)
        state.scroll_offset = (0, 20)
        cache.flush()
        image = np.flipud(pixels(texture, 200, 100))
        assert tuple(image[10, 10]) == (0, 255, 0, 255)
        assert tuple(image[30, 10]) == (255, 0, 0, 255)
        assert calls['viewport'] == 1 and all(c == 1 for c in calls.values())
        before = calls.copy()
        state.left, state.top = (50, 60)
        cache.flush()
        assert calls == before
        assert cache.graph.hits(60, 70)[1][0][0] == ids[1]
    finally:
        cache.close()


def test_composite_tile_eviction_preserves_state_and_bounds_gpu_memory(gl_context):
    from meltygui import imgui
    cache = RetainedGui()
    cache.max_scroll_tiles = 8
    state_objects = {}
    calls = Counter()

    @cache.gui(width=100, height=20, inject={'local': list})
    def chip(input_value, local=None, draw_state=None):
        calls[input_value] += 1
        state_objects[input_value] = draw_state
        imgui.text(str(input_value))

    @cache.gui(width=200, height=20)
    def row(input_value):
        chip(input_value*2, key='left', left=0, top=0)
        chip(input_value*2+1, key='right', left=100, top=0)

    @cache.gui(width=200, height=100, scroll=True)
    def viewport(input_value, draw_state=None):
        for i in range(100): row(i, key=i, left=0, top=i*20)
        return False, draw_state

    try:
        with cache.frame(): state = viewport(None)[1]
        first = state_objects[0]
        first.local.append('retained')
        for offset in range(100, 1600, 100):
            state.scroll_offset = (0, offset)
            cache.flush()
        assert len(cache.scroll_tiles) <= 8
        assert len(cache.captures) <= 25
        assert cache.gpu.stats()[2] <= 80_000 + 8*32_000
        state.scroll_offset = (0, 0)
        cache.flush()
        assert state_objects[0] is first
        assert first.local == ['retained'] and calls[0] == 2
    finally:
        cache.close()


def test_unchanged_writes_and_position_queries_do_not_execute_bodies():
    cache, state, calls, ids, _ = list_scene(100)
    try:
        before = calls.copy()
        for _ in range(10):
            state.left, state.top = (0, 0)
            state.scroll_offset = (0, 0)
            state.width = 200
            cache.flush()
        assert calls == before
        assert 'abs_left' not in state.as_dict() and 'abs_top' not in state.as_dict()
        state.left, state.top = (50, 60)
        assert cache.position(ids[0]) == (50, 60)
        cache.flush()
        assert calls == before
    finally:
        cache.close()


def test_scroll_offset_restores_as_an_ordinary_state_parameter():
    from meltygui.core.conversion.load_save_v2 import dumps, loads
    from meltygui.core.runtime.app_session import AppSession, prune
    session = AppSession()
    cache, state, _, _, _ = list_scene(100, state_registry=session.draw_state_registry)
    state.scroll_offset = (0, 400)
    cache.flush()
    cache.close()
    session = loads(dumps(session), run_on_load=False)
    prune(session)
    cache, state, calls, ids, _ = list_scene(100, state_registry=session.draw_state_registry)
    try:
        assert state.scroll_offset == (0, 400)
        assert set(calls) == {*range(20, 25), 'viewport'}
        assert cache.graph.hits(10, 10)[1][0][0] == ids[20]
    finally:
        cache.close()


def test_window_drag_after_ancestor_scroll_preserves_relative_placement():
    from test_gui_collision_layout import attach_native
    cache = RetainedGui(graphics=False)
    ids, calls = {}, Counter()
    @cache.gui(width=100, height=60)
    def window(input_value, cache=None):
        ids['window'] = cache.current
        calls['window'] += 1
    @cache.gui(width=20, height=20)
    def end(input_value): pass
    @cache.gui(width=400, height=200, scroll=True)
    def viewport(input_value, cache=None):
        ids['viewport'] = cache.current
        window(None, melty_window=True, initial={'left': 20, 'top': 120})
        end(None, left=0, top=500)
    try:
        with cache.frame(): viewport(None)
        attach_native(cache, 640, 480)
        cache.states[ids['viewport']].scroll_offset = (0, 80)
        cache.flush()
        assert cache.window_rect(ids['window'])[:2] == (20, 40)
        before = calls.copy()
        cache.geometry.pointer((30, 50), pressed=True, down=True)
        cache.geometry.pointer((55, 65), down=True)
        cache.geometry.pointer((55, 65), released=True)
        cache.flush()
        assert (cache.states[ids['window']].left, cache.states[ids['window']].top) == (45, 135)
        assert cache.window_rect(ids['window'])[:2] == (45, 55)
        assert calls == before
    finally:
        cache.close()


@pytest.mark.parametrize('fill', [True, False])
def test_column_hit_and_drag_follow_scrolled_owner(fill):
    cache = RetainedGui(graphics=False)
    ids, layouts, calls = {}, {}, Counter()
    @cache.gui(width=1e8 if fill else 100, height=1e8 if fill else 40)
    def cell(input_value, cache=None):
        ids[input_value] = cache.current
    @cache.gui(width=200, height=40)
    def row(input_value, cache=None):
        calls['row'] += 1
        ids['row'] = cache.current
        with cache.geometry.declare(('a', 'b'), axis=0, key='columns', padding=0, mins=20) as layout:
            layouts['row'] = layout
            for key in ('a', 'b'):
                with layout.cell(key): cell(key, key=key)
    @cache.gui(width=200, height=100, scroll=True)
    def viewport(input_value, cache=None):
        ids['viewport'] = cache.current
        row(None, left=0, top=50)
    try:
        with cache.frame(): viewport(None)
        cache.states[ids['viewport']].scroll_offset = (0, 30)
        cache.flush()
        assert cache.geometry.hit(100, 30)[1] == [layouts['row']]
        before = calls.copy()
        cache.geometry.pointer((100, 30), pressed=True, down=True)
        for split in (120, 100):
            cache.geometry.pointer((split, 30), down=True)
            cache.flush()
            assert cache.graph.rect(ids['a']) == (0, 0, split if fill else 100, 40)
            assert cache.graph.rect(ids['b']) == (split, 0, 200 - split if fill else 100, 40)
            assert cache.position(ids['a']) == (0, 20)
            assert cache.geometry.hit(split, 30)[1] == [layouts['row']]
        cache.geometry.pointer((100, 30), released=True)
        cache.flush()
        assert cache.graph.rect(ids['b']) == (100, 0, 100, 40)
        if fill:
            assert calls == before
    finally:
        cache.close()


class Cascade:
    """A capture whose containers moved what is drawn 5 right and 7 down, and cut it to 150 wide
    (meltygui-imgui: DrawCapture.remap, unmap)."""
    grown = 7.0
    displacement = (0., 0., 5., 7.)

    def remap(self, x, y, width, height):
        return x + 5, y + 7, min(width, 150.0), height

    def unmap(self, x, y):
        return None if y < 7 else (x - 5, y - 7)


@pytest.mark.style_internal
def test_a_view_that_cascades_says_where_its_children_are_drawn():
    cache, state, calls, ids, _ = list_scene(10)
    try:
        viewport = ids['viewport']
        assert cache.graph.visible_children(viewport)[0] == (ids[0], 0, 0, 200, 20)
        cache.graph.cascade(viewport, Cascade())
        assert cache.graph.visible_children(viewport)[0] == (ids[0], 5, 7, 150, 20)
        # The pointer at 10, 10 is over what row 0 wrote at 5, 3: the row is drawn at 5, 7.
        assert cache.graph.hits(10, 10)[1] == [(ids[0], 5, 7), (viewport, 5, 7)]
        assert cache.graph.hits(10, 3)[1] == [(viewport, 0, 0)]         # over a margin: no child
        # The input handler reads the pointer the same way: in each view's own layout.
        assert cache.imgui_input.local(ids[0], (10, 10)) == (5, 3)
        assert cache.imgui_input.local(ids[1], (10, 30)) == (5, 3)
        assert cache.imgui_input.local(viewport, (10, 30)) == (5, 23)
        cache.graph.cascade(viewport, None)
        assert cache.graph.visible_children(viewport)[0] == (ids[0], 0, 0, 200, 20)
        assert cache.graph.hits(10, 10)[1] == [(ids[0], 0, 0), (viewport, 0, 0)]
        assert cache.imgui_input.local(ids[1], (10, 30)) == (10, 10)
    finally:
        cache.close()


@pytest.mark.style_internal
def test_cascaded_hit_stops_at_the_painted_right_edge():
    cache, _, _, ids, _ = list_scene(10)
    try:
        viewport = ids['viewport']
        cache.graph.cascade(viewport, Cascade())
        assert cache.graph.hits(154, 12)[1][0][0] == ids[0]
        assert cache.graph.hits(155, 12)[1] == [(viewport, 5, 7)]
        assert cache.graph.clip_rect(ids[0]) == (5, 7, 155, 27)
    finally:
        cache.close()


class Overlap:
    # First row stays put. The others move up seven pixels.
    grown = -7.
    displacement = (0., -7., 0., 0.)

    def remap(self, x, y, width, height):
        return x, y - 7 if y > 0 else y, width, height

    def unmap(self, x, y):
        return x, y + 7 if y >= 13 else y


@pytest.mark.style_internal
def test_signed_displacement_brings_a_row_into_view_from_below():
    cache, state, calls, ids, _ = list_scene(50)
    try:
        viewport = ids['viewport']
        cache.graph.cascade(viewport, Overlap())
        state.scroll_offset = (0, 400)
        cache.flush()
        assert calls[25] == 1
        assert cache.graph.visible_children(viewport)[-1] == (ids[25], 0, 93, 200, 20)
        assert cache.graph.visible(ids[25])
        assert cache.graph.clip_rect(ids[25]) == (0, 93, 200, 100)
        assert cache.graph.hits(10, 98)[1][0] == (ids[25], 0, 93)
        assert cache.imgui_input.local(ids[25], (10, 98)) == (10, 5)
        assert cache.scroll_at((10, 98), (0, 1000))
        assert state.scroll_offset == (0, 893)
    finally:
        cache.close()


@pytest.mark.style_internal
def test_signed_horizontal_displacement_with_zero_net_growth():
    class Sideways:
        displacement = (-20, 0, 0, 0)
        grown = 0

        def remap(self, x, y, w, h):
            return x - 20, y, w, h

        def unmap(self, x, y):
            return x + 20, y

    cache, _, _, ids, _ = list_scene(5)
    try:
        parent, child = ids['viewport'], ids[0]
        cache.states[child].left = 210
        cache.graph.cascade(parent, Sideways())
        assert cache.graph.visible_children(parent)[0] == (child, 190, 0, 200, 20)
        assert cache.graph.clip_rect(child) == (190, 0, 200, 20)
        assert cache.graph.hits(196, 5)[1][0] == (child, 190, 0)
    finally:
        cache.close()


@pytest.mark.style_internal
def test_overlapping_rows_use_paint_order_and_keep_the_drag_owner():
    cache, _, _, ids, _ = list_scene(10)
    try:
        cache.graph.cascade(ids['viewport'], Overlap())
        assert cache.graph.hits(10, 12)[1][0] == (ids[0], 0, 0)
        assert cache.graph.hits(10, 14)[1][0] == (ids[1], 0, 13)
        assert cache.imgui_input.local(ids[1], (10, 14)) == (10, 1)
        # A drag begun in the first row still has that row's coordinates.
        assert cache.imgui_input.local(ids[0], (10, 14)) == (10, 14)
        assert cache.imgui_input.local(ids[1], (10, 12)) == (10, -1)
    finally:
        cache.close()


def test_explicit_scroll_stays_under_the_callers_control():
    cache = RetainedGui(graphics=False)
    seen = []

    @cache.gui(width=200, height=100, scroll=True)
    def viewport(input_value, scroll_offset=(0., 0.), draw_state=None):
        seen.append(scroll_offset)
        return False, draw_state

    try:
        with cache.frame():
            state = viewport(None, scroll_offset=(0., 30.))[1]
        assert seen == [(0., 30.)]
        assert state.scroll_offset == (0., 30.)
        assert not cache.later
    finally:
        cache.close()


@pytest.mark.parametrize('count,limit', [(4, 0), (5, 7), (6, 27)])
@pytest.mark.style_internal
def test_styled_growth_only_scrolls_past_the_viewport(count, limit):
    cache, state, _, ids, _ = list_scene(count)
    try:
        cache.graph.cascade(ids['viewport'], Cascade())
        assert cache.scroll_at((20, 20), (0, 100)) == bool(limit)
        assert state.scroll_offset == (0, limit)
    finally:
        cache.close()


@pytest.mark.style_internal
def test_a_child_a_cascade_draws_in_the_viewport_is_in_sight():
    """Row 19 is laid out just above the viewport and pushed into it: it is run and kept like the
    rows laid out in it (composing a child that was culled raised 'missing retained reference')."""
    cache, state, calls, ids, _ = list_scene()
    try:
        viewport = ids['viewport']
        cache.graph.cascade(viewport, Cascade())
        state.scroll_offset = (0, 400)
        cache.flush()
        drawn = {child[0] for child in cache.graph.visible_children(viewport)}
        assert len(drawn) == 6 and drawn <= set(cache.graph.visible_nodes())
        assert set(calls) == {*range(5), *range(19, 25), 'viewport'}
    finally:
        cache.close()


def test_a_box_in_a_view_that_scrolls_keeps_its_child_when_scrolled(gl_context, style_rules):
    """The body paints a box where it is drawn and its child is laid out where it scrolls: under
    a margin the box holds the child at any scroll (meltygui-imgui: rescroll, child_dummy)."""
    from meltygui import imgui, style
    cache = RetainedGui()
    ids = {}

    @cache.gui(width=100, height=20)
    def row(input_value):
        pass

    def viewport(input_value, scroll_offset=(0.0, 0.0), draw_state=None, cache=None):
        ids['viewport'] = cache.current
        top = scroll_offset[1]
        draw = imgui.get_window_draw_list()
        draw.add_rect_filled(0, 0, 200, 100, (0.1, 0.1, 0.1))
        draw.add_rect_filled(10, 40 - top, 200, 80 - top, (0.3, 0.3, 0.3))
        row(None, key='row', left=16, top=44)
        row(None, key='end', left=0, top=300)
        return False, draw_state

    viewport = cache.gui(width=200, height=100, scroll=True)(viewport)
    try:
        with cache.frame(), style(margin=lambda kind: 4 if kind == 'box' else None):
            viewport(None)
        viewport_id = ids['viewport']
        child = cache.graph.visible_children(viewport_id)[0][0]
        assert cache.graph.visible_children(viewport_id)[0] == (child, 20, 48, 100, 20)
        assert cache.scroll_at((20, 20), (0, 38))
        cache.graph.invalidate_node(viewport_id)        # the wheel reruns a view that reads its scroll
        cache.flush()
        assert cache.graph.visible_children(viewport_id)[0] == (child, 20, 10, 100, 20)
    finally:
        cache.close()
