"""Public rows and columns in independently captured views."""
from types import SimpleNamespace

import pytest

from meltygui import columns, rows
from meltygui.core.rendering.gui_prototype import _window
from meltygui.core.rendering.retained_gui_prototype import RetainedGui
from test_gui_collision_layout import attach_native


@pytest.fixture
def cache():
    cache = RetainedGui(graphics=False)
    token = _window.set(SimpleNamespace(cache=cache))
    try:
        yield cache
    finally:
        _window.reset(token)
        cache.close()


@pytest.mark.parametrize('make', [columns, rows])
@pytest.mark.parametrize('specs, expected', [
    ((220, ...), [220, 580]),
    ((..., 124), [676, 124]),
    ((166, ..., 148), [166, 486, 148]),
    ((5,), [160] * 5),
    (((10, 20),), [400, 400]),
])
def test_counts_keys_and_initial_spans(cache, make, specs, expected):
    @cache.gui(width=800, height=800)
    def root():
        with make(*specs, padding=0) as group:
            assert group.sizes() == expected
            for i, slot in enumerate(group):
                with slot as (w, h):
                    assert (w if make is columns else h) == expected[i]

    root()


@pytest.mark.parametrize('make', [columns, rows])
def test_mixed_spans_and_constraints(cache, make):
    @cache.gui(width=800, height=800)
    def root():
        with pytest.raises(TypeError):
            make('108 <= 172', ...)
        with pytest.raises(TypeError):
            make('=48')
        group = make(172, ..., 92, 100, mins=(108, 60, 92, 60), fixed=(None, None, 92, None))
        assert group.sizes() == [172, 436, 92, 100]
        group.move(1, -90)
        group.finish()
        assert group.sizes() == [108, 500, 92, 100]

    root()


def test_nested_pair_pushes_the_native_edge_and_reverses(cache):
    drawn = []
    layouts = []

    @cache.gui()
    def pair(input_value):
        drawn.append(cache.current)
        with columns(2, padding=0) as panes:
            layouts.append(panes)
        return False, input_value

    @cache.gui(width=800, height=400)
    def root(input_value):
        pair(None, width=1e8, height=1e8)
        return False, input_value

    root(None)
    native = attach_native(cache, 800, 400)
    cache.flush()
    geometry = cache.geometry
    geometry.pointer((400, 100), down=True, pressed=True)
    for x, width, up in [(740, 800, False), (838, 898, False), (720, 800, False), (720, 800, True)]:
        geometry.pointer((x, 100), down=not up, released=up)
        cache.flush()
        assert native.last[0] == (100, 100 + width)
        assert layouts[-1].sizes() == [x, width - x]
        assert geometry.frame_rect(drawn[-1])[2] == width
    runs = len(drawn)
    cache.flush()
    assert len(drawn) == runs


@pytest.mark.parametrize('make,axis', [(columns, 0), (rows, 1)])
@pytest.mark.parametrize('fill', [False, True])
def test_moving_pane_carries_an_indirect_split_and_its_hit_area(cache, make, axis, fill):
    """Any inner ratio works. Its divider should move with the pane and remain draggable."""
    ids = {}
    geometry = cache.geometry

    @cache.gui
    def leaf(input_value):
        ids[input_value] = cache.current

    @cache.gui
    def split():
        for key, pane in zip(('a', 'b'), make(2, padding=0)):
            with pane:
                leaf(key, key=key)

    @cache.gui
    def container(width=0., height=0.):
        split(left=20., top=20., width=1e8 if fill else width-30, height=1e8 if fill else height-30)

    @cache.gui(width=600, height=600)
    def root():
        with make(300, ..., mins=(100, 250), padding=0)[1]:
            container()

    def hand(at, **buttons):
        point = (at, 100) if axis == 0 else (100, at)
        geometry.pointer(point, drag_position=point, **buttons)
        cache.flush()

    def divider():
        return cache.position(ids['b'])[axis]

    root()
    native = attach_native(cache, 600, 600)
    cache.flush()
    start = divider()
    for delta in (140, -140):
        hand(200, right_pressed=True, right_down=True)
        before = native.last
        origin = cache.position(ids['a'])[axis]
        for move in (delta / 2, delta, delta, 0, delta):
            hand(200 + move, right_down=True)
            assert cache.position(ids['a'])[axis] == origin + move
            if fill:
                last = ids['b']
                assert cache.position(last)[axis] + cache.graph.rect(last)[axis+2] == native.last[axis][1] - 100
            else:
                assert divider() == start + move
            if not move:
                assert divider() == start
                assert native.last == before
        hand(200 + delta, right_released=True)
        moved = divider()
        for at in {start, moved}:
            travel = 12 if at == moved else 0
            hand(at, pressed=True, down=True)
            hand(at + 12, down=True)
            assert divider() == moved + travel
            hand(at, released=True)
            assert divider() == moved
        assert native.last[axis][0] == 100
        start = moved


def test_out_of_order_incomplete_wrap_and_expired_handle(cache):
    held = []
    drawn = []

    @cache.gui()
    def split(input_value):
        left, right = columns(2, padding=0)
        held.append(left)
        with right as size:
            drawn.append(size)
        return False, input_value

    @cache.gui(width=600, height=300)
    def root(input_value):
        split(None, width=None, height=1e8)
        return False, input_value

    root(None)
    cache.flush()
    assert drawn[-1] == (60, 300)
    assert cache.geometry.cell_scope is None
    with pytest.raises(RuntimeError, match="owner"):
        with held[0]:
            pass


def test_reversed_and_nested(cache):
    drawn = []

    @cache.gui(width=600, height=300)
    def root(input_value):
        panes = columns(2, padding=0)
        with panes[-1]:
            with rows(2, padding=0) as parts:
                for part in reversed(parts):
                    with part as size:
                        drawn.append(size)
        with panes[0] as size:
            drawn.append(size)
        return False, input_value

    root(None)
    assert drawn == [(300, 150), (300, 150), (300, 300)]


def test_reuse_a_pane_and_reject_escaped_nested_group(cache):
    drawn = []

    @cache.gui(width=800, height=400)
    def root():
        left, right = columns(2, padding=0)
        with right:
            nested = rows(2)
        with pytest.raises(RuntimeError, match="scope"):
            with nested[0]:
                pass
        with left as size:
            drawn.append(size)
        with left as size:
            drawn.append(size)

    root()
    assert drawn == [(400, 400), (400, 400)]


@pytest.mark.parametrize('make, across', [(columns, rows), (rows, columns)])
@pytest.mark.parametrize('right', [False, True])
def test_surviving_divider_reverses_after_a_sibling_changes(cache, make, across, right):
    """An unrelated split can change limits or disappear without moving this row."""
    layouts = {}
    minimum = 60

    @cache.gui(width=600, height=600)
    def root():
        first, second = across(2, padding=0)
        with first:
            layouts['active'] = make(('a', 'b', 'c'), mins=60, padding=0)
        if minimum:
            with second:
                make(2, mins=minimum, padding=0)

    def hand(travel, press=False, release=False):
        at = (165 if right else 200) + travel
        point = (at, 150) if make is columns else (150, at)
        buttons = (dict(right_down=not release, right_pressed=press, right_released=release)
                   if right else dict(down=not release, pressed=press, released=release))
        cache.geometry.pointer(point, drag_position=point, **buttons)
        cache.flush()
        return layouts['active'].sizes()

    root()
    attach_native(cache, 600, 600)
    start = hand(0, press=True)
    for minimum in (70, None, 60):
        assert hand(200) == [400, 60, 140]
        cache.invalidate(root)
        root()
        assert hand(200) == [400, 60, 140]
        assert hand(0) == start
    assert hand(0, release=True) == start


@pytest.mark.parametrize('make', [columns, rows])
def test_fixed_outer_pane_stays_flush_on_a_fixed_surface(cache, make):
    """The other axis can take any size. Pressure cannot open a gap at the origin."""
    layouts = {}

    @cache.gui(width=600, height=600)
    def root():
        outer = layouts['outer'] = make(2, fixed=(200, None), padding=0)
        with outer[0]:
            layouts['inner'] = make(2, mins=60, padding=0)

    root()
    attach_native(cache, 600, 600, mode='walls')
    for i, at in enumerate((100, 200, 200, 100, 100)):
        point = (at, 300) if make is columns else (300, at)
        cache.geometry.pointer(point, pressed=i == 0, down=i < 4, released=i == 4)
        cache.flush()
        assert layouts['outer'].sizes() == [200, 400]
        assert layouts['inner'].sizes() == ([140, 60] if at == 200 else [100, 100])


@pytest.mark.parametrize('make', [columns, rows])
def test_custom_moves_reverse_and_finish_like_a_divider(cache, make):
    """The owner can redraw early. Its final reading and saved sizes must agree."""
    seen = []

    @cache.gui(width=600, height=600)
    def root():
        layout = make(3, mins=60)
        seen.append((layout, layout.sizes()))

    root()
    layout, start = seen[-1]
    layout.move(1, 200)
    assert layout.sizes() == [400, 60, 140]
    layout.move(1, -200)
    assert layout.sizes() == start
    layout.move(1, 30)
    layout.finish()
    cache.flush()
    assert seen[-1][1] == [230, 170, 200]
    saved = cache.graph.state(layout.owner).save_state()[0]['meltygui.dividers']
    assert saved[layout.axis, make.__name__][1] == seen[-1][1]


@pytest.mark.parametrize('make', [columns, rows])
def test_native_travel_counts_once_across_new_constraints(cache, make):
    """Any initial split is fine. Only the hand moves the native edge."""
    minimum = 60

    @cache.gui(width=600, height=600)
    def root():
        make(2, mins=minimum)

    root()
    native = attach_native(cache, 600, 600)
    for step, expected in ((30, 730), (10, 740), (-40, 700)):
        pending = (((1, step),), ())
        if make is rows:
            pending = pending[::-1]
        native.observe((native.last, ((0, 1200), (0, 900)), 'feed', 1, pending))
        cache.flush()
        assert native.last[make is rows] == (100, expected)
        minimum += 1
        cache.invalidate(root)
        root()
    native.release()


def test_changing_a_minimum_during_a_push_keeps_the_original_split(cache):
    """Any feasible projected widths can hold a raised minimum until it's removed."""
    minimum = 60
    panes = []

    @cache.gui(width=600, height=600)
    def root():
        panes.append(columns(3, mins=(60, minimum, 60), padding=0))

    root()
    attach_native(cache, 600, 600, mode='walls')
    start = panes[-1].sizes()
    cache.geometry.pointer((200, 120), down=True, pressed=True)
    for at, minimum in ((400, 60), (400, 130), (200, 240), (200, 60)):
        cache.invalidate(root)
        root()
        cache.geometry.pointer((at, 120), down=True)
        cache.flush()
        a, b, c = panes[-1].sizes()
        assert a == at and b >= minimum and c >= 60 and a + b + c == 600
    cache.geometry.pointer((200, 120), released=True)
    cache.flush()
    assert panes[-1].sizes() == start


def test_persistence_does_not_subscribe_the_owner(cache):
    calls = []
    layouts = []
    visible = True

    @cache.gui(width=800, height=400)
    def root():
        calls.append(cache.current)
        if visible:
            layouts.append(columns(2))

    root()
    geometry = cache.geometry
    geometry.pointer((400, 100), down=True, pressed=True)
    geometry.pointer((530, 100), down=True)
    geometry.pointer((530, 100), released=True)
    cache.flush()
    root()
    assert len(calls) == 1
    state = cache.graph.state(calls[0])
    assert state.save_state()[0]['meltygui.dividers'][(0, 'columns')] == ((0, 1), [530, 270])
    visible = False
    cache.invalidate_id(calls[0])
    root()
    assert not geometry.layouts
    visible = True
    cache.invalidate_id(calls[0])
    root()
    assert layouts[-1].sizes() == [530, 270]


def test_hidden_tab_divider_survives_session_pruning():
    from meltygui import gui
    from meltygui.core.rendering.gui_window_prototype import _GuiWindow
    from meltygui.core.runtime.app_session import AppSession
    from test_gui_persistence import restore

    widths = []
    runs = []

    @gui
    def nested():
        runs.append('nested')
        left, right = columns(220, ..., mins=(100, 160), maxes=(380, None), padding=8)
        with left as size:
            widths.append(size[0])
        with right:
            rows(2, fixed=(54, None), mins=(54, 90), padding=8)

    @gui
    def pair():
        with columns(2, padding=0)[0] as size:
            assert size[0] == 400

    @gui
    def root(input_value: str):
        runs.append('root')
        (nested if input_value == 'Nested' else pair)()

    def run(session, first):
        host = _GuiWindow(graphics=False, state_registry=session.draw_state_registry)
        token = _window.set(host)

        def tick(tab):
            with host.cache.frame():
                root(tab, width=800, height=400)
            host.cache.flush()

        try:
            if first:
                tick('Nested')
                assert widths == [204]
                geometry = host.cache.geometry
                for x, move in ((220, dict(down=True, pressed=True)), (310, dict(down=True)),
                                (310, dict(released=True))):
                    geometry.pointer((x, 100), **move)
                    tick('Nested')
                assert runs == ['root', 'nested']
            tick('Pair')
            if not first:
                tick('Nested')
            host.cache.prepare_save()
        finally:
            _window.reset(token)
            host.close()

    session = AppSession()
    run(session, True)
    run(restore(session), False)
    assert widths == [204, 294]


def test_two_axis_wrap_shrinks_again_when_nested_rows_disappear(cache):
    layouts = []
    count = 3

    @cache.gui(width=None, height=None)
    def nested():
        layouts.append(cache.current)
        left, right = columns(2, padding=0)
        with right:
            rows(count, padding=0)
        with left:
            rows(2, padding=0)

    @cache.gui(width=800, height=400)
    def root():
        nested()

    root()
    cache.flush()
    assert cache.geometry.frame_rect(layouts[-1])[2:] == (120, 120)
    count = 1
    cache.invalidate_id(layouts[-1])
    root()
    cache.flush()
    assert cache.geometry.frame_rect(layouts[-1])[2:] == (120, 80)


def test_last_layout_retired_releases_automatic_attachment(cache):
    owners = []
    show = True

    @cache.gui()
    def panel():
        owners.append(cache.current)
        if show:
            columns(2)

    @cache.gui(width=800, height=400)
    def root():
        panel(width=1e8, height=1e8)

    root()
    show = False
    cache.invalidate_id(owners[0])
    root()
    cache.flush()
    assert owners[0] not in cache.geometry.anchored


@pytest.mark.parametrize('make', [columns, rows])
def test_split_follows_the_cursor_and_releases_the_gap(make):
    from editor_host import Host
    from meltygui import gui, imgui, style
    from meltygui.rust import draw_editor

    seen = []

    @gui
    def root(input_value: int):
        for _ in range(input_value):
            imgui.text('Should not overlap')
        x, y = imgui.get_cursor_screen_pos()
        with style(margin=0):
            panes = make(2)
            with panes[0]:
                draw_editor('first line')
        seen.append((panes, x, y, imgui.get_cursor_screen_pos().y))

    host = Host(root, input_value=1, width=600, height=400, left=0, top=0)
    try:
        cache = host.cache
        geometry = cache.geometry
        editor, = [n for n, r in cache.records.items() if r[2] is draw_editor.__gui_definition__[0]]
        for count in (1, 3, 0, 1):
            host.frame(input_value=count)
            panes, x, y, after = seen[-1]
            assert geometry.layout_rect(panes) == (x, y, 600, 400 - y)
            assert after == 400 + imgui.get_style().item_spacing.y
            assert cache.graph.rect(editor) == geometry.cell_rect(panes, 0)
            assert cache.graph.rect(editor)[:2] == (x + 4, y + 4)
            if count:
                assert not geometry.hit(300, y - 1)[1]
                assert all(n != editor for n, *_ in cache.graph.hits(10, y - 1)[1])
            assert geometry.hit(300, y + 1)[1] == [panes]
            assert sum(panes.sizes()) == (600 if make is columns else 400 - y)
        before = cache.executor.runs
        host.frame()
        assert cache.executor.runs == before
    finally:
        host.close()


def test_split_follows_a_header_added_above_a_cached_panel():
    from editor_host import Host
    from meltygui import gui, imgui

    @gui
    def panel():
        rows(2, padding=0)

    @gui
    def root(input_value: bool):
        if input_value:
            imgui.text('Heading')
        with columns(2, padding=0)[1]:
            panel()

    host = Host(root, input_value=False, width=600, height=400, left=0, top=0)
    try:
        geometry = host.cache.geometry
        host.cache.executor.end_frame()
        for header in (True, False, True):
            host.frame(input_value=header)
            outer, inner = sorted(geometry.layouts.values(), key=lambda layout: layout.axis)
            rect = geometry.cell_rect(outer, 1)
            assert geometry.layout_rect(inner) == rect
            assert rect[1] + rect[3] == 400
            assert not host.cache.executor.end_frame()
    finally:
        host.close()


def test_split_after_same_line_and_nested_header():
    from editor_host import Host
    from meltygui import gui, imgui
    from meltygui.rust import draw_tabs

    seen = []

    @gui
    def root():
        imgui.dummy(90, 20)
        imgui.same_line(spacing=10)
        outer = columns(2, padding=0)
        with outer[1]:
            draw_tabs(options=('Code', 'GUI'))
            cursor = imgui.get_cursor_screen_pos()
            inner = rows(2, padding=0)
            seen.append((outer, inner, cursor))

    host = Host(root, width=600, height=400, left=0, top=0)
    try:
        geometry = host.cache.geometry
        outer, inner, (x, y) = seen[-1]
        assert geometry.layout_rect(outer) == (100, 0, 500, 400)
        assert outer.sizes() == [250, 250]
        assert x == 350 and y > 0
        assert geometry.layout_rect(inner) == (x, y, 250, 400 - y)
        # When the tabs wrap, the rows move down while the column divider
        # is still held. Reverse before releasing it.
        for at in (350, 536, 540, 400, 350):
            host.frame((at, 180), True)
            _, current, cursor = seen[-1]
            assert geometry.gesture is not None
            assert cursor.y > y if at > 500 else cursor.y == y
            assert geometry.layout_rect(current) == (at, cursor.y, 600 - at, 400 - cursor.y)
        host.frame((350, 180), False)
        assert geometry.layout_rect(outer) == (100, 0, 500, 400)
    finally:
        host.close()


@pytest.mark.parametrize('make', [columns, rows])
def test_pane_cursor_places_tabs_above_editor_and_reflows_on_drag(make):
    from editor_host import Host
    from meltygui import gui, imgui
    from meltygui.rust import draw_tabs, draw_editor

    cursors = []

    @gui
    def root():
        panes = make(3)
        outside = imgui.get_cursor_screen_pos()
        with panes[1]:
            start = imgui.get_cursor_screen_pos()
            imgui.new_line()
            tabs = imgui.get_cursor_screen_pos()
            draw_tabs(options=('Code', 'GUI'))
            imgui.new_line()
            editor = imgui.get_cursor_screen_pos()
            draw_editor('import sys')
            cursors.append((start, tabs, editor))
        assert imgui.get_cursor_screen_pos() == outside

    host = Host(root, width=600, height=390, left=0, top=0)
    cache = host.cache
    try:
        layout, = cache.geometry.layouts.values()
        strip, body = (next(n for n, r in cache.records.items() if r[2] is view.__gui_definition__[0])
                       for view in (draw_tabs, draw_editor))
        step = 132 if make is columns else 24
        for delta in (0, step, -step):
            if delta:
                layout.move(1, delta)
                host.frame()
            x, y, w, h = cache.geometry.cell_rect(layout, 1)
            start, tabs, editor = cursors[-1]
            assert start == (x, y)
            assert tabs.x == editor.x == x
            assert tabs.y > y
            left, top, width, height = cache.graph.rect(strip)
            assert (left, top, width) == (x, tabs.y, w)
            assert 0 < height < h and editor.y > top + height
            assert cache.graph.rect(body) == (x, editor.y, w, y + h - editor.y)
        layout.finish()
        host.frame()
        before = cache.executor.runs
        host.frame()
        assert cache.executor.runs == before
    finally:
        host.close()


def test_pane_same_line_fills_to_the_inner_divider(gl_context):
    from meltygui import imgui

    cache = RetainedGui()
    token = _window.set(SimpleNamespace(cache=cache))
    ids = {}

    @cache.gui(height=24)
    def item(input_value):
        ids[input_value] = cache.current

    @cache.gui(width=600, height=300)
    def root():
        with columns(3, padding=8)[1]:
            imgui.text('Name')
            item('fixed', width=60)
            imgui.same_line(spacing=6)
            item('fill')

    try:
        root()
        x, y, w, h = cache.graph.rect(ids['fixed'])
        assert (x, w, h) == (208, 60, 24)
        assert y > 8
        assert cache.graph.rect(ids['fill']) == (274, y, 118, 24)
    finally:
        _window.reset(token)
        cache.close()


def test_wrapped_empty_and_raw_panes_measure_once_in_any_order(monkeypatch):
    from test_retained_gui_gpu import pixels
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    from conftest import _ensure_gl_context
    from meltygui import imgui

    _ensure_gl_context()
    cache = RetainedGui()
    token = _window.set(SimpleNamespace(cache=cache))
    owners = []

    @cache.gui(width=None, height=None)
    def panel():
        owners.append(cache.current)
        left, right = columns(2, padding=0)
        with right:
            top, bottom = rows(2, padding=0)
            with bottom:
                imgui.text('B')
        with left:
            imgui.text('L')

    @cache.gui(width=800, height=400)
    def root():
        panel()

    try:
        root()
        cache.flush()
        w, h = cache.graph.rect(owners[-1])[2:]
        rgba = pixels(cache.gpu.texture(owners[-1]), int(w), int(h))
        assert rgba[:, :60, 3].any()
        assert rgba[:, 60:, 3].any()
        assert cache.graph.rect(owners[-1])[2:] == (120, 80)
        assert cache.geometry.frame_rect(owners[-1])[2:] == (120, 80)
        n = len(owners)
        root()
        cache.flush()
        assert len(owners) == n
    finally:
        _window.reset(token)
        cache.close()
