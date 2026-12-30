"""Right-click an unmodified view through the normal desktop input path."""
import meltygui_imgui as imgui
import pytest
from editor_host import Host
from test_gui_context_menu import right_click
from test_origin_paths import expand

from meltygui import gui
from meltygui.core.windowing import window_constants as glfw
from meltygui.rust import draw_button


@pytest.mark.parametrize('floating', [False, True])
def test_right_click_reaches_live_plain_helper(floating):
    def bar(y, gain):
        width = gain * 200
        draw = imgui.get_window_draw_list()
        draw.add_rect_filled(10, y, 10 + width, y + 20, 0xffffffff)
        draw.add_circle(45, y + 10, 8, 0xff00ffff, 24, 3)

    @gui
    def mixer():
        bar(20, .5)
        bar(70, .5)

    @gui(width=540, height=350)
    def app():
        mixer(melty_window=floating, initial={'left': 12, 'top': 12, 'width': 210, 'height': 160})

    host = Host(app)
    try:
        cache = host.cache
        panel, = (n for n, r in cache.records.items() if r[2].__name__ == 'mixer')
        x, y = cache.position(panel)
        at = x + 45, y + 80
        right_click(host, at, drag=(18., 0.))
        assert not cache.focus.stack
        right_click(host, at)
        assert cache.focus.stack
        assert cache.focus.stack[-1].parent == panel
        assert host.top_inspection.drawing.target[0][0] == 'add_rect_filled'
        host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
        assert not cache.focus.stack
        host.frame()
        other = x + 25, y + 30
        right_click(host, other)
        assert cache.position(cache.focus.stack[-1].node) == other
        host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
        host.frame()
        runs = cache.executor.runs
        host.frame()
        assert cache.executor.runs == runs
    finally:
        host.close()


@pytest.mark.parametrize('floating', [False, True])
def test_inspector_inside_inspector(floating):
    from meltygui.model import origin_model

    @gui
    def meter(levels):
        gain = levels['gain']
        imgui.get_window_draw_list().add_rect_filled(10, 10, 150 * gain, 40, 0xffffffff)

    @gui(width=740, height=540)
    def app(levels):
        meter(levels, melty_window=floating, initial={'left': 8, 'top': 8, 'width': 180, 'height': 110})

    levels = {'gain': .5}
    host = Host(app, levels=levels)
    try:
        cache = host.cache
        panel, = (n for n, r in cache.records.items() if r[2].__name__ == 'meter')
        x, y = cache.position(panel)
        right_click(host, (x + 25, y + 25))
        outer = cache.focus.stack[-1]
        assert outer.parent == panel
        assert cache.invocations[outer.node][0].gain == .5
        expand(host, 'add_rect_filled', 'lower_right_x')
        field = host.field('draw_float', 'add_rect_filled', 'lower_right_x', 'gain')
        x, y = cache.position(field)
        right_click(host, (x + 12, y + 9))
        assert len(cache.focus.stack) == 2
        parent, child = cache.focus.stack
        assert parent is outer and child.parent == field
        assert cache.invocations[child.node][0].value == .5
        host.frame()
        runs = cache.executor.runs
        host.frame()
        assert cache.executor.runs == runs
        host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
        assert cache.focus.stack == [outer]
        host.frame((x + 12, y + 9), True)
        host.frame((x + 36, y + 9), True)
        host.frame(down=False)
        host.frame()
        assert cache.invocations[outer.node][0].gain == levels['gain'] > .5
        host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
        host.frame()
        assert not cache.focus.stack and not origin_model._active
    finally:
        host.close()


@pytest.mark.parametrize('live', [False, True])
def test_resize_only_redraws_the_popup(live):
    from test_gui_collision_layout import attach_native

    from meltygui import columns
    from meltygui.model.derivatives_model import derivatives
    from meltygui.rust import draw_any

    runs = []
    levels = {'levels': {'gain': .5}}

    @gui(width=760, height=560)
    def app():
        runs.append(1)
        if live:
            derivatives()
        with columns(2) as (left, right):
            with left:
                draw_any(levels)
            with right:
                imgui.text('Other pane')

    host = Host(app)
    attach_native(host.cache, width=760, height=560)
    try:
        cache = host.cache
        table, = (n for n, r in cache.records.items() if r[2].__name__ == 'draw_collection')
        x, y = cache.position(table)
        right_click(host, (x + 112, y + 9))
        popup, = cache.focus.stack
        assert popup.parent == table
        host.frame()
        x, y = cache.position(popup.node)
        _, _, w, h = cache.graph.rect(popup.node)
        at = x + w - 24, y + h - 24
        host.frame(at)
        host.io.mouse_down[1] = True
        host.frame(at)
        recording = host.top_inspection.recording
        before = len(runs), recording.events
        for dx in (-36, -60, 0):
            host.frame((at[0] + dx, at[1] + dx))
            assert cache.graph.rect(popup.node)[2:] == pytest.approx((w + dx, h + dx))
            assert (len(runs), recording.events) == before
        host.io.mouse_down[1] = False
        host.frame(at)
        assert cache.focus.stack == [popup]
        cache.invalidate_node(table)
        host.frame()
        assert recording.events > before[1]
    finally:
        host.io.mouse_down[1] = False
        host.close()


@pytest.mark.parametrize('nested', [False, True])
@pytest.mark.parametrize('resize', [False, True])
def test_inspect_edge_push(nested, resize):
    """Allow any number of cached siblings to repaint. Only the inspection traces must wait."""
    from test_gui_collision_layout import attach_native

    from meltygui import columns

    heights = []

    @gui
    def meter(levels, height=0.):
        gain = levels['gain']
        span = height * gain
        heights.append(height)
        imgui.get_window_draw_list().add_rect_filled(10, 10, 80, span, 0xffffffff)

    @gui
    def app(levels):
        with columns(2) as (left, right):
            with left:
                meter(levels)
            with right:
                imgui.text('Other pane')

    levels = {'gain': .5}
    host = Host(app, levels=levels, left=0., top=0., width=800., height=600.)
    cache = host.cache
    native = attach_native(cache, width=800, height=600)
    try:
        right_click(host, (35, 35))
        outer, = cache.focus.stack
        expand(host, 'add_rect_filled', 'span')
        if nested:
            x, y = cache.position(host.field('draw_float', 'add_rect_filled', 'span', 'gain'))
            right_click(host, (x + 12, y + 9))
            assert len(cache.focus.stack) == 2
        host.frame()
        stack = list(cache.focus.stack)
        popup = stack[-1].node
        x, y = cache.position(popup)
        _, _, w, h = cache.graph.rect(popup)
        at = (x + w - 24, y + h - 24) if resize else (x + w - 45, y + 10)
        host.frame(at)
        host.io.mouse_down[int(resize)] = True
        host.frame(at)
        before = heights[-1]
        events = {i.recording: i.recording.events for i in cache._inspections.values()}
        for delta in (20, 40, 12):
            end = at[0], at[1] + 600 - y - h + delta
            host.frame(end, height=600. + delta)
            assert native.last[1][1] == pytest.approx(700 + delta)
            assert cache.position(popup)[1] + cache.graph.rect(popup)[3] == pytest.approx(600 + delta)
            assert heights[-1] == pytest.approx(before + delta)
            assert cache.focus.stack == stack
            assert all(rec.events == count for rec, count in events.items())
        host.io.mouse_down[int(resize)] = False
        host.frame(end)
        host.frame()
        assert cache.focus.stack == stack
        assert cache.invocations[outer.node][0].span == pytest.approx((before + 12) * .5)
        runs = cache.executor.runs
        host.frame()
        assert cache.executor.runs == runs
        if nested:
            host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
        x, y = cache.position(host.field('draw_float', 'add_rect_filled', 'span', 'gain'))
        host.frame((x + 12, y + 9), True)
        host.frame((x + 36, y + 9), True)
        host.frame(down=False)
        host.frame()
        assert cache.invocations[outer.node][0].gain == levels['gain'] > .5
    finally:
        host.io.mouse_down[0] = host.io.mouse_down[1] = False
        host.close()


def test_expression_fold_moves_the_next_edit_and_returns(tmp_path):
    """Any number of operands or intervening rows is fine. Follow the same edge by key."""
    from test_derivatives_plan import scene
    from test_origin_paths import inspect

    from meltygui import Source

    path = tmp_path / 'bars.py'
    app = scene(path, """
        from meltygui import gui, imgui

        def bar(draw, levels):
            for row in ('top', 'bottom'):
                if row == 'bottom':
                    left = levels['start'] + 1.
                    x = left + 10.
                    edge = levels['edge']
                    draw.add_rect_filled(x, 40., edge, 100., (.2, .4, .7))

        @gui(width=640, height=530)
        def app(levels):
            bar(imgui.get_window_draw_list(), levels)
    """)['app']
    _ = Source(path).tree
    levels = {'start': 10., 'edge': 200.}
    host = Host(app, levels=levels)
    try:
        fields = inspect(host, 'app', 40, 60)
        stack = fields.stack
        assert list(stack).index('bar') < list(stack).index('app')
        body = stack['bar']
        loop = next(body[k] for k in body if body.title(k, False).startswith('for '))
        guard = next(loop[k] for k in loop if loop.title(k, False).startswith('if '))
        assert guard['x'] == 21.
        call = 'add_rect_filled'
        cache = host.cache

        def edge():
            return host.field('draw_float', call, 'edge')

        identity = cache.uniques[edge()]
        start = cache.position(edge())
        expand(host, call, 'x')
        expand(host, call, 'x', 'left')
        moved = cache.position(edge())
        assert moved[1] > start[1]
        for here, vacant in ((moved, start), (start, moved)):
            assert cache.uniques[edge()] == identity and cache.position(edge()) == here
            for point, owns in ((vacant, False), (here, True)):
                x, y = point
                for dx in (0, 24, 0):
                    host.frame((x + 15 + dx, y + 8), True)
                    host.frame()
                    if owns and dx:
                        assert levels['edge'] > 200.
                    else:
                        assert levels['edge'] == pytest.approx(200.)
                host.frame(down=False)
                host.frame()
            if here == moved:
                x, y = cache.position(host.field('branch', call, 'x'))
                host.click(x + 4, y + 8)
                host.frame()
    finally:
        host.close()


def test_record_only_the_selected_instance():
    import sys

    from meltygui.model.origin_model import recorded

    traced = []

    @gui
    def meter(input_value: str):
        traced.append((input_value, recorded(sys._getframe()) is not None))
        imgui.get_window_draw_list().add_rect_filled(5, 5, 110, 32, 0xffffffff)

    @gui(width=740, height=540)
    def app(cache):
        cache.with_callers()
        for i, name in enumerate(('before', 'pick', 'after')):
            meter(name, key=name, left=0, top=i * 50, width=150, height=40)

    host = Host(app)
    try:
        cache = host.cache
        x, y = cache.position(next(iter(cache.root_ids)))
        right_click(host, (x + 16, y + 65))
        assert cache.focus.stack
        traced.clear()
        for node, record in cache.records.items():
            if record[2].__name__ == 'meter':
                cache.invalidate_node(node)
        host.frame()
        assert dict(traced) == {'before': False, 'pick': True, 'after': False}
    finally:
        host.close()


def test_custom_inspector_can_inspect_its_own_drawing():
    import meltygui
    from meltygui.model import origin_model

    def swatch(upper, lower):
        draw = imgui.get_window_draw_list()
        draw.add_rect_filled(5, 5, upper, 32, 0xffffffff)
        draw.add_rect_filled(5, 42, lower, 70, 0xffffffff)

    @gui
    def inspector(input_value):
        swatch(90., 90.)

    @gui(width=740, height=540)
    def empty():
        pass

    meltygui.inspect_gui(inspector)
    host = Host(empty)
    try:
        cache = host.cache
        node, = cache.root_ids
        for depth, dy in enumerate((15, 15, 55), 1):
            x, y = cache.position(node)
            right_click(host, (x + 20, y + dy))
            assert len(cache.focus.stack) == depth
            popup = cache.focus.stack[-1]
            assert popup.parent == node
            node, = (n for n, r in cache.records.items()
                     if r[2].__name__ == 'inspector' and cache.graph.parent(n) == popup.node)
        for popup, used in zip(cache.focus.stack[1:], ('upper', 'lower'), strict=True):
            fields = cache.invocations[popup.node][0]
            assert fields.upper == fields.lower == 90.
            assert fields.metadata(used).affects == ('lower_right_x',)
        host.click(2, 2)
        host.frame()
        assert not cache.focus.stack and not origin_model._active
    finally:
        host.close()
        meltygui.inspect_gui(None)


@pytest.mark.parametrize('widget', ['text', 'button', 'retained'])
def test_normal_imports_open_inspector(widget):
    @gui(width=480, height=300)
    def app():
        if widget == 'retained':
            draw_button('Inspect', width=120, height=36)
        elif widget == 'button':
            imgui.button('Inspect', 120, 36)
        else:
            imgui.text('Inspect')

    host = Host(app)
    try:
        x, y = host.cache.position(next(iter(host.cache.root_ids)))
        right_click(host, (x + 5, y + 7))
        assert host.cache.focus.stack
        target = host.top_inspection.drawing.target
        assert target is not None
        if widget != 'retained':
            assert target[0][0] == widget
    finally:
        host.close()


def test_inspect_uses_the_editors_own_drawing_frame(monkeypatch):
    from meltygui.core.rendering import gui_inspection
    from meltygui.rust import draw_editor

    scopes = []
    discover = gui_inspection._derivatives

    def record(frame):
        scopes.append(frame.f_globals['__name__'])
        return discover(frame)

    monkeypatch.setattr(gui_inspection, '_derivatives', record)

    @gui(width=480, height=300)
    def app():
        draw_editor('value = 42')

    host = Host(app)
    try:
        x, y = host.cache.position(next(iter(host.cache.root_ids)))
        right_click(host, (x + 12, y + 9))
        assert host.cache.focus.stack
        assert scopes[-1] == 'meltygui.view.common.editor_view'
    finally:
        host.close()


@pytest.mark.parametrize('floating', [False, True])
def test_inspect_gap_keeps_the_nearest_call_and_its_edit(monkeypatch, floating):
    """Either label can win a tie. A nearer or directly hit letter owns its color."""
    from meltygui import toggles

    @gui
    def panel(colors):
        draw = imgui.get_window_draw_list()
        draw.add_rect_filled(5., 5., 116., 60., (.1, .2, .3), 5.)
        for name, x in (('left', 20.), ('right', 28.)):
            ink = colors[name]
            draw.add_text(x, 20., ink, 'I')

    @gui(width=520, height=320)
    def app(colors):
        panel(colors, melty_window=floating, initial={'left': 12, 'top': 12, 'width': 160, 'height': 90})

    original = {'left': (.6, .2, .1), 'right': (.2, .6, .1)}
    colors = original.copy()
    host = Host(app, colors=colors)
    try:
        cache = host.cache
        node, = (n for n, r in cache.records.items() if r[2].__name__ == 'panel')
        x, y = cache.position(node)
        # The test font draws I from 2 to 5 in a seven-pixel cell.
        for dx, owner in ((26, 'left'), (29, 'right'), (25, 'left')):
            right_click(host, (x + dx, y + 27))
            fields = cache.invocations[cache.focus.stack[-1].node][0]
            assert host.top_inspection.drawing.target[0][0] == 'add_text'
            assert fields.ink == original[owner]
            monkeypatch.setattr(toggles, 'inspect_min_size', 0)
            fields.ink = (.1, .4, .8)
            host.frame()
            assert colors == {**original, owner: (.1, .4, .8)}
            fields.ink = original[owner]
            host.frame()
            assert colors == original
            host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
            host.frame()
            monkeypatch.setattr(toggles, 'inspect_min_size', 14)
        monkeypatch.setattr(toggles, 'inspect_min_size', 0)
        right_click(host, (x + 26, y + 27))
        assert host.top_inspection.drawing.target[0][0] == 'add_rect_filled'
    finally:
        host.close()


def test_text_between_glyphs():
    @gui(width=410, height=210)
    def app():
        imgui.text('A     B')

    host = Host(app)
    try:
        x, y = host.cache.position(next(iter(host.cache.root_ids)))
        right_click(host, (x + 21, y + 7))
        assert host.cache.focus.stack
        assert host.top_inspection.drawing.target[0][0] == 'text'
    finally:
        host.close()


@pytest.mark.parametrize('floating', [False, True])
def test_default_and_custom_inspector_edit_drawing_scope(tmp_path, floating):
    from test_derivatives_plan import scene
    from test_gui_collision_layout import attach_native

    import meltygui
    from meltygui import Source
    from meltygui.model.source_file_model import flush
    from meltygui.rust import draw_any

    path = tmp_path / 'mixer.py'
    widths = []
    app = scene(path, """
        from meltygui import gui, imgui

        def bar(y, gain):
            width = gain * 200
            widths.append(width)
            imgui.get_window_draw_list().add_rect_filled(10, y, 10 + width, y + 18, 0xffffffff)

        @gui
        def mixer(levels):
            bar(20, levels['left'])
            bar(70, levels['right'])

        @gui(width=620, height=360)
        def app(levels):
            mixer(levels, melty_window=floating,
                  initial={'left': 8, 'top': 8, 'width': 165, 'height': 130})
    """, widths=widths, floating=floating)['app']
    before = path.read_text()
    _ = Source(path).tree
    levels = {'left': .5, 'right': .5}
    seen = []

    @gui
    def custom(input_value):
        if not seen:
            input_value.width = 120
        seen.append(input_value)
        draw_any(input_value)

    host = Host(app, levels=levels)
    attach_native(host.cache, width=620, height=360)
    try:
        cache = host.cache

        def nodes(name):
            return [n for n, r in cache.records.items() if r[2].__name__ == name]

        panel, = nodes('mixer')
        x, y = cache.position(panel)
        right_click(host, (x + 38, y + 78))
        popup = cache.focus.stack[-1].node
        assert any(cache.graph.parent(n) == popup for n in nodes('draw_inspect'))
        fields = cache.invocations[popup][0]
        assert fields['levels["right"]'] == fields.gain == .5
        assert fields.width == 100
        if 'levels["left"]' in fields:
            assert fields.metadata('levels["left"]').usage == 'unused'
        expand(host, 'bar')
        expand(host, 'bar', 'parameters')
        x, y = cache.position(host.field('draw_float', 'bar', 'parameters', 'gain'))
        for delta in (0, 24, 43, 0, 24):
            host.frame((x + 34 + delta, y + 8), True)
            host.frame()
            assert levels['left'] == .5
            if delta:
                assert levels['right'] > .5
            else:
                assert levels['right'] == pytest.approx(.5)
            assert widths[-2:] == pytest.approx([100., 200 * levels['right']])
        host.frame(down=False)
        # After a number took the keyboard, the popup can still move by its background.
        left, top = cache.position(popup)
        for dx, down in [(0, True), (28, True), (28, False)]:
            host.frame((left + 6 + dx, top + 123), down)
        host.frame()
        assert cache.focus.stack and cache.focus.stack[-1].node == popup
        assert cache.position(popup) == (left + 28, top)
        meltygui.inspect_gui(custom)
        host.frame()
        host.frame()
        assert seen and seen[-1].width == pytest.approx(120.)
        assert levels == {'left': .5, 'right': pytest.approx(.6)}
        assert widths[-2:] == [100., pytest.approx(120.)]
        meltygui.inspect_gui(None)
        host.frame()
        host.frame()
        assert nodes('draw_inspect') and not nodes('custom')
        flush()
        assert path.read_text() == before
    finally:
        host.close()
        meltygui.inspect_gui(None)


@pytest.mark.parametrize('floating', [False, True])
def test_view_background_inspects_the_live_wrapped_view(tmp_path, floating):
    import sys

    from test_derivatives_plan import scene

    import meltygui
    from meltygui import Source

    path = tmp_path / 'panel.py'
    app = scene(path, """
        from meltygui import gui, imgui

        @gui
        def draw_open(tint=(.1, .1, .1, 1.), radius=143):
            imgui.text('Open File Browser')
            some_constant = 5
            x, y = imgui.get_cursor_screen_pos()
            imgui.get_window_draw_list().add_rect_filled(
                x, y, x + radius, y + radius + some_constant, imgui.get_color_u32_rgba(*tint), radius)
            imgui.dummy(radius, radius)

        @gui(width=560, height=390)
        def app():
            draw_open(height=None, melty_window=floating,
                      initial={'left': 8, 'top': 8, 'width': 486})
    """, floating=floating)['app']
    _ = Source(path).tree
    seen = []

    @gui
    def inspect(input_value):
        frame = sys._getframe()
        while frame and frame.f_code.co_name != 'draw_open':
            frame = frame.f_back
        seen.append((frame is not None, dict(input_value)))

    meltygui.inspect_gui(inspect)
    host = Host(app)
    try:
        cache = host.cache
        panel, = (node for node, record in cache.records.items() if record[2].__name__ == 'draw_open')
        x, y = cache.position(panel)
        right_click(host, (x + 310, y + 80))
        assert cache.focus.stack and cache.focus.stack[-1].parent == panel
        live, fields = seen[-1]
        assert live and fields['tint'] == (.1, .1, .1, 1.)
        assert fields['radius'] == fields['local'].radius == 143
        assert fields['some_constant'] == 5 and 'app' in fields['callers']
        host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
        right_click(host, (x + 72, y + 80))
        assert host.top_inspection.drawing.target[0][0] == 'add_rect_filled'
    finally:
        host.close()
        meltygui.inspect_gui(None)


@pytest.mark.parametrize('floating', [False, True])
def test_style_exit_keeps_the_view_and_edits_only_this_glass_call(tmp_path, floating):
    """A different keyword order or numeric spelling is fine. The next draw must use the edit."""
    import sys

    from test_derivatives_plan import scene
    from test_origin_paths import inspect, nodes, popup_fields

    import meltygui
    from meltygui import Source, effects, style
    from meltygui.model.source_file_model import flush
    from meltygui.rust import draw_inspect

    path = tmp_path / 'glass.py'
    app = scene(path, """
        from meltygui import gui, style, effects
        from meltygui.rust import draw_button

        @gui
        def sample(argument_string='Hello there', argument_number=89):
            with style(effect=effects.glass()):
                local_string = 'Hello local'
                local_number = 42
                draw_button(f'{argument_string} {local_string}', width=None)

        @gui(width=640, height=480)
        def app():
            sample(melty_window=floating, initial={'width': 530, 'height': 430})
    """, floating=floating)['app']
    _ = Source(path).tree
    original = effects.glass.values.copy()
    seen = []

    @gui
    def renderer(input_value):
        frame = sys._getframe()
        while frame and frame.f_code is not style.__exit__.__code__:
            frame = frame.f_back
        seen.append(frame is not None)
        return draw_inspect(input_value)

    meltygui.inspect_gui(renderer)
    host = Host(app)
    try:
        button, = nodes(host.cache, 'draw_button')
        fields = inspect(host, 'sample', 240, 95)
        assert seen and seen[0]
        assert fields.local_number == 42 and fields.argument_number == 89
        assert set(original) <= fields.style.effect.keys()
        for key, target in [('blur', 10.25), ('shine', .75), ('blur', 7.)]:
            popup_fields(host).style.effect[key] = target
            host.frame()
            look = host.cache.levels.contexts[button].effect
            assert look.effects[0].values[key] == (target,)
            assert len(host.cache.focus.stack) == 1
        assert effects.glass.values == original
        popup_fields(host).local_number = 108
        host.frame()
        assert popup_fields(host).local_number == 108
        assert host.cache.levels.contexts[button].effect.effects[0].values['blur'] == (7.,)
        flush()
        saved = path.read_text()
        assert saved.count('blur=') == saved.count('shine=') == 1
        assert 'glass(' in saved and 'Hello local' in saved
        host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
        host.frame()
        assert not host.cache.focus.stack
    finally:
        host.close()
        meltygui.inspect_gui(None)


def test_style_blocks_keep_distinct_destinations(tmp_path):
    """Nested and sibling groups may be presented in any order."""
    from test_derivatives_plan import scene
    from test_origin_paths import inspect

    from meltygui import Source
    from meltygui.model.source_file_model import flush

    path = tmp_path / 'blocks.py'
    app = scene(path, """
        from meltygui import effects, gui, style

        @gui(width=580, height=420)
        def app():
            with style(radius=3.):
                with style(effect=effects.glass(blur=7.)):
                    pass
            with style(effect=effects.blur(radius=7.)):
                pass
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'app', 250, 90)
        groups = [fields[k] for k in fields if k.startswith('style')]
        assert len(host.cache.focus.stack) == 1
        assert any(g.get('radius') == 3. for g in groups)
        glass, = (g.effect for g in groups if 'blur' in g.get('effect', ()))
        glass.blur = 12.5
        flush()
        assert '12.5' in path.read_text() and 'effects.blur(radius=7.)' in path.read_text()
    finally:
        host.close()


def test_style_fill_keeps_the_drawing_and_live_argument(tmp_path):
    """The drawing may have additional fields. A sibling style cannot take the click."""
    from test_derivatives_plan import scene
    from test_origin_paths import inspect

    from meltygui import Source

    path = tmp_path / 'fill.py'
    app = scene(path, """
        from meltygui import effects, gui, imgui, style

        @gui(width=560, height=320)
        def app(settings):
            with style(effect=effects.glass(blur=settings['blur'])):
                imgui.get_window_draw_list().add_rect_filled(0., 0., 120., 70., (.4, .5, .6))
            with style(radius=9.):
                pass
    """)['app']
    _ = Source(path).tree
    before = path.read_text()
    settings = {'blur': 8.}
    host = Host(app, settings=settings)
    try:
        fields = inspect(host, 'app', 30, 35)
        assert host.top_inspection.drawing.target[0][0] == 'add_rect_filled'
        assert fields.style.effect.blur == 8.
        fields.style.effect.blur = 11.
        host.frame()
        assert settings['blur'] == 11. and path.read_text() == before
        assert len(host.cache.focus.stack) == 1
    finally:
        host.close()


def test_style_effect_drag_keeps_one_popup_and_reverses(tmp_path):
    """Allow any drag sensitivity. Follow the blur row as the effect call grows."""
    from test_derivatives_plan import scene
    from test_origin_paths import inspect, nodes, popup_fields

    from meltygui import Source

    path = tmp_path / 'layers.py'
    app = scene(path, """
        from meltygui import effects, gui, style
        from meltygui.rust import draw_button

        @gui(width=660, height=460)
        def app():
            with style(effect=(effects.shadow(), effects.glass())):
                draw_button('Press', width=None)
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        button, = nodes(host.cache, 'draw_button')
        fields = inspect(host, 'app', 150, 110)
        glass = fields.style['effect 2']
        start = glass.blur
        chain = ('app', 'with style', 'effect')
        expand(host, *chain[:2])
        expand(host, *chain)
        expand(host, *chain, 'glass')
        x, y = host.cache.position(host.field('draw_float', *chain, 'glass', 'blur'))
        for dx in (0, 35, 0):
            host.frame((x + 26 + dx, y + 8), True)
            host.frame()
            shadow, glass = host.cache.levels.contexts[button].effect.effects
            value = popup_fields(host).style['effect 2'].blur
            assert value > start if dx else value == pytest.approx(start)
            assert glass.values['blur'] == (value,)
            assert shadow.values['blur'] == (fields.style.effect.blur,)
            assert len(host.cache.focus.stack) == 1
        host.frame(down=False)
        host.frame()
        runs = host.cache.executor.runs
        host.frame()
        assert host.cache.executor.runs == runs
    finally:
        host.close()


def test_style_bare_effect_specializes_only_its_use(tmp_path):
    """An inserted override can use any numeric spelling. Other uses keep the shared default."""
    from test_derivatives_plan import scene
    from test_origin_paths import inspect, nodes, popup_fields

    from meltygui import Source, effects
    from meltygui.model.source_file_model import flush

    path = tmp_path / 'bare.py'
    app = scene(path, """
        from meltygui import effects, gui, style
        from meltygui.rust import draw_button

        @gui(width=590, height=440)
        def app():
            with style(radius=3., effect=effects.blur):
                draw_button('First', width=None)
            with style(effect=effects.blur):
                draw_button('Second', width=None)
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        first, second = nodes(host.cache, 'draw_button')
        fields = inspect(host, 'app', 320, 140)
        fields.style.effect.radius = 14.5
        host.frame()
        popup_fields(host).style.radius = 6.
        host.frame()
        contexts = host.cache.levels.contexts
        assert contexts[first].effect.effects[0].values['radius'] == (14.5,)
        assert contexts[second].effect.effects[0].values == effects.blur.values
        flush()
        assert '14.5' in path.read_text() and '6.0' in path.read_text()
        assert path.read_text().count('effect=effects.blur)') == 1
    finally:
        host.close()


def test_empty_view_inspects_only_its_own_bounds():
    @gui(width=200, height=96)
    def empty():
        pass

    host = Host(empty)
    try:
        cache = host.cache
        node, = cache.root_ids
        x, y = cache.position(node)
        right_click(host, (x + 210, y + 46))
        assert not cache.focus.stack
        right_click(host, (x + 130, y + 46), drag=(25, 0))
        assert not cache.focus.stack
        right_click(host, (x + 130, y + 46))
        assert cache.focus.stack and cache.focus.stack[-1].parent == node
        assert host.top_inspection.node == node
        assert host.top_inspection.drawing.target is empty.__gui_definition__[0].__code__
        host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
        host.frame()
        assert not cache.focus.stack and not cache._inspections
    finally:
        host.close()
