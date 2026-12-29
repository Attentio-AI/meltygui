"""Pick the output of a background style in a private, editable application."""
import pytest
from editor_host import Host
from test_derivatives_plan import scene
from test_origin_paths import inspect, nodes, popup_fields

from meltygui import Source
from meltygui.model.source_file_model import flush


@pytest.mark.parametrize('nested', [False, True])
def test_background_follows_the_same_rule_through_its_parent(tmp_path, nested):
    """Allow any source spelling and row order. Both fills must use the one new gain."""
    path = tmp_path / 'gain.py'
    app = scene(path, """
        from meltygui import gui, imgui, style

        @gui(width=120, height=60)
        def chip():
            imgui.get_window_draw_list().add_rect_filled(0, 0, 120, 60, (.4, .4, .4))

        @gui(width=720, height=560, tint=(0., 0., 0., 1.))
        def app():
            draw = imgui.get_window_draw_list()
            with style(background=lambda parent, delta: parent + delta * 0.5):
                draw.add_rect_filled(0, 0, 180, 100, (.2, .2, .2))
                if nested:
                    chip(left=20, top=20)
                else:
                    draw.add_rect_filled(20, 20, 140, 80, (.4, .4, .4))
    """, nested=nested)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'chip' if nested else 'app', 35, 35)
        assert fields.background[:3] == pytest.approx((.2,) * 3, abs=.002)
        fields.background = (.3,) * 3
        host.frame()
        host.frame()
        assert popup_fields(host).background == pytest.approx((.3,) * 3, abs=.002)
        flush()
        line, = (line for line in path.read_text().splitlines() if 'lambda' in line)
        assert float(line.split('*')[1].split(')')[0]) == pytest.approx(.75, abs=.003)
        assert '(.4, .4, .4)' in path.read_text()
        popup_fields(host).background = (.2,) * 3
        host.frame()
        assert popup_fields(host).background == pytest.approx((.2,) * 3, abs=.002)
    finally:
        host.close()


def open_color(host, name):
    """Open the same color control used for other RGB and RGBA entries."""
    cache = host.cache
    chip = host.field('draw_color', host.top_inspection.drawing.target[0][0], name)
    x, y = cache.position(chip)
    w, h = cache.graph.rect(chip)[2:]
    host.click(x + w / 2, y + h / 2)
    host.frame()
    picker, = nodes(cache, 'draw_color_picker')
    return picker


@pytest.mark.parametrize('floating', [False, True])
def test_picker_edits_only_the_selected_constant_rule_and_reverses(tmp_path, floating):
    """Any sensitivity is fine. Track the first RGB channel by its key across edits."""
    path = tmp_path / 'swatches.py'
    app = scene(path, """
        from meltygui import gui, imgui, style

        @gui
        def card():
            draw = imgui.get_window_draw_list()
            with style(background=lambda: (.3, .3, .3)):
                draw.add_rect_filled(0, 0, 120, 60, (.8, .8, .8))
            with style(background=lambda: (.3, .3, .3)):
                draw.add_rect_filled(0, 80, 120, 140, (.8, .8, .8))

        @gui(width=740, height=570)
        def app():
            card(melty_window=floating, initial=dict(left=4, top=6, width=170, height=180))
    """, floating=floating)['app']
    _ = Source(path).tree
    before = path.read_text()
    host = Host(app)
    try:
        original = inspect(host, 'card', 30, 105).background
        assert original == pytest.approx((.3,) * 3, abs=.001)
        cache = host.cache
        popup = cache.focus.stack[-1].node
        picker = open_color(host, 'background')
        channel = min((n for n in nodes(cache, 'draw_float') if cache.graph.parent(n) == picker),
                      key=lambda n: cache.position(n)[1])
        identity = cache.uniques[channel]
        for dx in (0, 36, 0):
            current, = (n for n in nodes(cache, 'draw_float') if cache.uniques[n] == identity)
            x, y = cache.position(current)
            host.frame((x + 24 + dx, y + 8), True)
            host.frame()
            color = cache.invocations[popup][0].background
            assert color[0] > original[0] if dx else color == pytest.approx(original, abs=.002)
            assert color[1:] == pytest.approx(original[1:], abs=.002)
            if dx:
                flush()
                changed = path.read_text()
                assert changed != before
                assert changed.split('lambda:')[1] == before.split('lambda:')[1]
                assert changed.count('(.8, .8, .8)') == 2
        host.frame(down=False)
        host.frame()
        runs = cache.executor.runs
        host.frame()
        assert cache.executor.runs == runs
    finally:
        host.close()


@pytest.mark.parametrize('setting', ['module', 'class', 'dictionary'])
def test_rule_reads_shared_input_after_an_earlier_layer(tmp_path, setting, style_rules):
    """Expose any additional controls. The owner and the achieved color must agree."""
    path = tmp_path / 'setting.py'
    read = {'module': 'gain', 'class': 'Look.gain', 'dictionary': "settings['gain']"}[setting]
    scope = scene(path, f"""
        from meltygui import gui, imgui, style

        gain = .5
        settings = {{'gain': .5}}

        class Look:
            gain = .5

        @style(background=lambda parent, delta: (parent + delta) * {read})
        @gui(width=170, height=120)
        def panel():
            imgui.get_window_draw_list().add_rect_filled(0, 0, 160, 80, (.4, .4, .4))

        @gui(width=720, height=480)
        def app():
            with style(background=.2):
                panel()
    """)
    _ = Source(path).tree
    host = Host(scope['app'])
    try:
        fields = inspect(host, 'panel', 15, 30)
        assert fields.background == pytest.approx((.3,) * 3, abs=.002)
        fields.background = (.45,) * 3
        host.frame()
        host.frame()
        assert popup_fields(host).background == pytest.approx((.45,) * 3, abs=.002)
        assert fields.style.background == .2
        flush()
        if setting == 'dictionary':
            assert scope['settings']['gain'] == pytest.approx(.75, abs=.003)
        else:
            from runpy import run_path
            saved = run_path(str(path))
            gain = saved['gain'] if setting == 'module' else saved['Look'].gain
            assert gain == pytest.approx(.75, abs=.003)
    finally:
        host.close()


@pytest.mark.parametrize('rule', ['(.1, .1, .1)', 'lambda: (.1, .1, .1)', 'lambda parent, delta: parent + delta + (.1, .1, .1)'])
def test_hdr_background_roundtrip_after_close(tmp_path, rule):
    """Any channel spelling is valid, and the tuple can be part of a larger expression."""
    from meltygui.core.windowing import window_constants as glfw

    path = tmp_path / 'wide.py'
    app = scene(path, f"""
        from meltygui import gui, imgui, style

        @gui(width=720, height=490)
        def app():
            with style(background={rule}):
                imgui.get_window_draw_list().add_rect_filled(0., 0., 120., 72., (.2, .2, .2))
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        target = (-.17, .48, 1.34)
        fields = inspect(host, 'app', 20, 35)
        fields.background = target
        host.frame()
        host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
        host.frame()
        assert not host.cache.focus.stack
        fields = inspect(host, 'app', 20, 35)
        assert fields.background == pytest.approx(target, abs=.002)
        fields.background = (.2, .3, .4)
        host.frame()
        assert popup_fields(host).background == pytest.approx((.2, .3, .4), abs=.002)
        flush()
        assert '(.2, .2, .2)' in path.read_text()
    finally:
        host.close()


def test_style_chip_keeps_its_owner_across_resize_and_return(tmp_path):
    """Any chip size works. Only the visible control may open its picker."""
    from test_gui_collision_layout import attach_native
    from test_gui_context_menu import right_click

    from meltygui.core.windowing import window_constants as glfw

    path = tmp_path / 'resize.py'
    app = scene(path, """
        from meltygui import gui, imgui, style

        @gui(width=780, height=570)
        def app():
            with style(background=lambda: (.3, .3, .3)):
                imgui.get_window_draw_list().add_rect_filled(0, 0, 100, 100, (.5, .5, .5))
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    cache = host.cache
    attach_native(cache, width=780, height=570)
    try:
        original = inspect(host, 'app', 30, 30).background
        popup = cache.focus.stack[-1].node
        wide = cache.graph.rect(popup)[2]
        key = cache.uniques[host.field('draw_color', 'add_rect_filled', 'background')]
        for width in (wide + 175, wide):
            x, y = cache.position(popup)
            _, _, w, h = cache.graph.rect(popup)
            right_click(host, (x + w - 14, y + h - 12), drag=(width - w, 0))
            host.frame()
            chip = host.field('draw_color', 'add_rect_filled', 'background')
            assert cache.uniques[chip] == key
            assert cache.invocations[chip][0] == pytest.approx(original)
            picker = open_color(host, 'background')
            assert cache.invocations[picker][0] == pytest.approx(original)
            host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
            host.frame()
            assert cache.focus.stack[-1].node == popup
    finally:
        host.close()


@pytest.mark.parametrize('styled', [False, True])
def test_rectangle_outline_uses_ordinary_color_fields(tmp_path, styled):
    """The raw color may have any label. A resolved color edits only its source rule."""
    path = tmp_path / 'border.py'
    scope = scene(path, """
        from meltygui import gui, imgui, style

        palette = {'edge': (.6, .6, .6)}
        class Look:
            background = lambda parent, delta: parent + delta * .5

        @gui(width=780, height=570, tint=(0., 0., 0., 1.))
        def app():
            draw = imgui.get_window_draw_list()
            with style(Look if styled else Plain):
                draw.add_rect_filled(0, 0, 120, 100, (.4, .4, .4))
                draw.add_rect(20, 20, 90, 80, palette['edge'], thickness=8.)
    """, styled=styled, Plain=type('Plain', (), {}))
    _ = Source(path).tree
    host = Host(scope['app'])
    try:
        fields = inspect(host, 'app', 21, 50)
        key = next(k for k in fields if isinstance(fields[k], tuple)
                   and fields[k] == pytest.approx((.4 if styled else .6,) * 3, abs=.002))
        assert fields._editable(key)
        open_color(host, key)
        cache = host.cache
        area, = nodes(cache, 'field')
        x, y = cache.position(area)
        w, h = cache.graph.rect(area)[2:]
        host.click(x + w * .35, y + h * .32)
        host.frame()
        flush()
        if styled:
            assert scope['Look'].background(0., 1.) != .5
            assert scope['palette']['edge'] == (.6, .6, .6)
        else:
            assert scope['Look'].background(0., 1.) == .5
            assert scope['palette']['edge'] != (.6, .6, .6)
    finally:
        host.close()


@pytest.mark.parametrize('where', ['helper', 'inline', 'factory'])
def test_equal_gain_and_bias_keep_independent_live_loads(tmp_path, where):
    """Either input may come first. Only the edited load changes in the next draw."""
    from runpy import run_path

    path = tmp_path / 'repeated.py'
    expression = 'parent + delta * .5 + .5'
    body = 'adjust(parent, delta)' if where == 'helper' else expression
    layer = 'make()' if where == 'factory' else f'style(background=lambda parent, delta: {body})'
    app = scene(path, f"""
        from meltygui import gui, imgui, style

        def adjust(parent, delta):
            return {expression}

        def make():
            return style(background=lambda parent, delta: {expression})

        @gui(width=700, height=490, tint=(0., 0., 0., 1.))
        def app():
            with {layer}:
                imgui.get_window_draw_list().add_rect_filled(0, 0, 160, 100, (.4, .4, .4))
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'app', 30, 30)
        controls = fields.style.background
        names = [key for key in controls if controls[key] == .5]
        assert len(names) == 2
        controls[names[0]] = .6
        host.frame()
        fields = popup_fields(host)
        assert fields.style.background[names[1]] == .5
        assert any(abs(fields.background[0] - v) < .002 for v in (.74, .8))
        fields.style.background[names[1]] = .6
        host.frame()
        assert popup_fields(host).background == pytest.approx((.84,) * 3, abs=.002)
        flush()
        assert run_path(str(path))['adjust'](0., .4) == pytest.approx(.84 if where == 'helper' else .7)
    finally:
        host.close()


def test_multiline_rule_persists_only_the_picked_channels(tmp_path):
    """Allow any source formatting. Reopening the file must produce the chosen color."""
    path = tmp_path / 'long.py'
    app = scene(path, """
        from meltygui import gui, imgui, style

        class Look:
            background = lambda: (
                0.4, 0.4, 0.4,
            )

        @gui(width=700, height=470)
        def app():
            with style(Look):
                imgui.get_window_draw_list().add_rect_filled(0, 0, 100, 100, (.6, .6, .6))
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'app', 30, 30)
        fields.background = (.15, .15, .15)
        host.frame()
        assert popup_fields(host).background == pytest.approx((.15,) * 3, abs=.001)
        flush()
        from runpy import run_path
        assert run_path(str(path))['Look'].background() == pytest.approx((.15,) * 3, abs=.001)
    finally:
        host.close()


def test_rule_uses_recorded_helper_and_never_runs_for_solver_trials(tmp_path):
    """The engine can recheck any number of times. Asking for a new color makes no calls."""
    path = tmp_path / 'computed.py'
    calls = []
    app = scene(path, """
        from meltygui import gui, imgui, style

        def mix(base, offset, amount):
            calls.append(amount)
            if amount > 0:
                return base + offset * amount
            return base

        class Look:
            background = lambda parent, delta: mix(parent, delta, 0.5)

        @gui(width=700, height=470, tint=(0., 0., 0., 1.))
        def app():
            with style(Look):
                imgui.get_window_draw_list().add_rect_filled(0, 0, 100, 100, (.6, .6, .6))
    """, calls=calls)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'app', 30, 30)
        assert fields.background == pytest.approx((.3,) * 3, abs=.002)
        before = len(calls)
        fields.background = (.45, .45, .45)
        assert len(calls) == before
        host.frame()
        host.frame()
        assert calls[-1] == pytest.approx(.75, abs=.003)
        assert popup_fields(host).background == pytest.approx((.45,) * 3, abs=.002)
    finally:
        host.close()


def test_fit_one_background_while_holding_the_rest(tmp_path):
    """Any inputs that produce the three requested colors are valid."""
    from meltygui.core.windowing import window_constants as glfw

    path = tmp_path / 'several.py'
    app = scene(path, """
        from meltygui import gui, imgui, style

        class Look:
            background = lambda parent, delta: parent * (1., 1., 1.) + delta * (.75, .75, .75) + (.05, .05, .05)

        @gui(width=700, height=530, tint=(0., 0., 0., 1.))
        def app():
            draw = imgui.get_window_draw_list()
            with style(Look):
                draw.add_rect_filled(0, 0, 240, 160, (.2, .2, .2))
                draw.add_rect_filled(30, 30, 210, 130, (.6, .6, .6))
                draw.add_rect_filled(60, 60, 180, 100, (.4, .4, .4))
    """)['app']
    _ = Source(path).tree
    host = Host(app)

    def close():
        host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
        host.frame()

    try:
        positions = (15, 45, 75)
        expected = [(v,) * 3 for v in (.2, .55, .45)]
        for i in (0, 2, 1):
            # One right-click. No prior inspection of the other two colors.
            fields = inspect(host, 'app', positions[i], 80)
            r, g, b = expected[i]
            expected[i] = (r + .03, g - .02, b + .01)
            fields.background = expected[i]
            host.frame()
            close()
            for x, goal in zip(positions, expected, strict=True):
                assert inspect(host, 'app', x, 80).background == pytest.approx(goal, abs=2e-6)
                close()
    finally:
        host.close()


@pytest.mark.parametrize('rule', [
    'lambda parent, delta: parent + delta * .75 + .05',
    'lambda parent, delta, depth: parent + delta + (.05 if depth == 0 else .15)',
    "lambda parent, delta: parent + delta * settings['gain'] + settings['bias']",
])
def test_cached_child_tracks_the_edited_parent(tmp_path, rule):
    """The child can stay cached or draw again. Its rendered fill must stay put."""
    path = tmp_path / 'cached.py'
    app = scene(path, f"""
        from meltygui import gui, imgui, style

        settings = {{'gain': (.75, .75, .75), 'bias': (.05, .05, .05)}}
        class Look:
            background = {rule}

        @gui(width=180, height=100)
        def chip():
            imgui.get_window_draw_list().add_rect_filled(0, 0, 180, 100, (.6, .6, .6))

        @gui(width=700, height=530, tint=(0., 0., 0., 1.))
        def app():
            with style(Look):
                imgui.get_window_draw_list().add_rect_filled(0, 0, 240, 160, (.2, .2, .2))
                chip(left=30, top=30)
    """)['app']
    _ = Source(path).tree
    host = Host(app)

    def painted(name):
        node, = nodes(host.cache, name)
        return host.cache.captures[node]._paint_levels()[1][-1][1][1][:3]

    try:
        fields = inspect(host, 'app', 15, 80)
        original, child = fields.background, painted('chip')
        for desired in (original[0] + .04, original[0]):
            fields.background = (desired,) * 3
            host.frame()
            host.frame()
            fields = popup_fields(host)
            assert painted('app') == pytest.approx((desired,) * 3, abs=2e-6)
            assert painted('chip') == pytest.approx(child, abs=2e-6)
    finally:
        host.close()


def test_reuse_in_a_different_window_keeps_its_color(tmp_path):
    """The other surface may reuse or recompute its drawing, including its first tint."""
    path = tmp_path / 'windows.py'
    app = scene(path, """
        from meltygui import gui, imgui, style

        class Look:
            background = lambda parent, delta: parent + delta * .75 + .05

        @gui(width=700, height=530, tint=(0., 0., 0., 1.))
        def app(gray):
            with style(Look):
                draw = imgui.get_window_draw_list()
                draw.add_rect_filled(0, 0, 240, 160, (gray, gray, gray))
    """)['app']
    _ = Source(path).tree
    other = Host(app, gray=.6)
    host = Host(app, gray=.2)
    try:
        node, = nodes(other.cache, 'app')
        capture = other.cache.captures[node]
        original = capture._paint_levels()[1][-1][1][1]
        fields = inspect(host, 'app', 15, 80)
        fields.background = (.24,) * 3
        host.frame()
        other.frame()
        assert popup_fields(host).background == pytest.approx((.24,) * 3, abs=2e-6)
        assert other.cache.captures[node]._paint_levels()[1][-1][1][1] == pytest.approx(original, abs=2e-6)
    finally:
        host.close()
        other.close()


def test_pin_through_picker_drag_and_back(tmp_path):
    """The raw colors and both expressions may stay in any numeric format."""
    path = tmp_path / 'pin_drag.py'
    scope = scene(path, """
        from meltygui import gui, imgui, style

        settings = {'gain': .75, 'bias': .05}

        @gui(width=700, height=540, tint=(0., 0., 0., 1.))
        def app():
            draw = imgui.get_window_draw_list()
            with style(background=lambda parent, delta: parent + delta * settings['gain'] + settings['bias']):
                draw.add_rect_filled(0, 0, 240, 160, (.2, .2, .2))
                draw.add_rect_filled(30, 30, 210, 130, (.6, .6, .6))
    """)
    _ = Source(path).tree
    host = Host(scope['app'])
    cache = host.cache
    try:
        original = inspect(host, 'app', 10, 70).background
        popup = cache.focus.stack[-1].node
        picker = open_color(host, 'background')
        red = min((n for n in nodes(cache, 'draw_float') if cache.graph.parent(n) == picker),
                  key=lambda n: cache.position(n)[1])
        key = cache.uniques[red]
        for dx in (0, 22, 40, 12, 0):
            current, = (n for n in nodes(cache, 'draw_float') if cache.uniques[n] == key)
            x, y = cache.position(current)
            host.frame((x + 24 + dx, y + 8), True)
            host.frame()
            picked = cache.invocations[popup][0].background
            assert picked[0] > original[0] if dx else picked == pytest.approx(original, abs=.002)
            settings = scope['settings']
            inner = .6 * settings['gain'] + 2 * settings['bias']
            assert inner == pytest.approx(.55, abs=2e-6)
        host.frame(down=False)
    finally:
        host.close()


def test_sibling_compromise_keeps_the_picker_target(tmp_path):
    """One free direction for two incompatible pins. Any equivalent fit is fine."""
    path = tmp_path / 'compromise.py'
    app = scene(path, """
        from meltygui import gui, imgui, style

        @gui(width=720, height=540, tint=(0., 0., 0., 1.))
        def app():
            draw = imgui.get_window_draw_list()
            with style(background=lambda parent, delta: parent + delta * .75 + .05):
                for x, gray in [(0, .2), (200, .6), (400, .4)]:
                    draw.add_rect_filled(x, 0, x + 150, 100, (gray, gray, gray))
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'app', 60, 50)
        fields.background = (.24,) * 3
        host.frame()
        host.frame()
        app_node, = nodes(host.cache, 'app')
        _, levels = host.cache.captures[app_node]._paint_levels()
        picked, second, third = [style[0] for _, (_, style, layers), _ in levels if layers]
        assert picked == pytest.approx(.24, abs=2e-6)
        # Given .24 at .2, a gain change g moves the others by .04 + .4g and .04 + .2g.
        # The squared movement is minimized at g = -.12.
        assert (second - .50) ** 2 + (third - .35) ** 2 <= .00032 + 1e-7
        flush()
        assert 'lambda parent, delta: parent + delta *' in path.read_text()
    finally:
        host.close()


def test_tint_nested_over_a_non_gray_parent(tmp_path):
    """RGB may be fitted jointly or one channel at a time. Sibling colors stay independent."""
    path = tmp_path / 'tint.py'
    app = scene(path, """
        from meltygui import gui, imgui, style

        class Tint:
            background = lambda parent, delta: parent + delta + (.24, .05, .12)

        @gui(width=780, height=540, tint=(.06, .06, .06, 1.))
        def app():
            draw = imgui.get_window_draw_list()
            with style(Tint):
                draw.add_rect_filled(0, 0, 160, 130, (.17, .24, .38))
                draw.add_rect_filled(15, 15, 120, 95, (.32, .52, .66))
            with style(background=lambda: (.24, .05, .12)):
                draw.add_rect_filled(200, 0, 320, 130, (.32, .52, .66))
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'app', 40, 40)
        original = fields.background
        for goal in ((-.2, .77, .52), original):
            fields.background = goal
            host.frame()
            host.frame()
            fields = popup_fields(host)
            assert fields.background == pytest.approx(goal, abs=.002)
        flush()
        assert 'lambda: (.24, .05, .12)' in path.read_text()
    finally:
        host.close()


def test_partial_rule_preserves_the_passed_through_channel(tmp_path, style_rules):
    """An unattainable green can give any best effort. The raw green and rule must survive."""
    path = tmp_path / 'channel.py'
    app = scene(path, """
        from meltygui import gui, imgui, style
        from meltygui.rust import draw_button

        def tint(parent, delta):
            base = parent + delta
            return base[0] + .08, None, base[2] + .13

        @style(background=tint)
        @gui(width=750, height=570)
        def app():
            draw_button('Click', width=110, height=48)
    """)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'draw_button', 8, 8)
        original = fields.background
        assert fields._editable('background')
        fields.background = (.56, .83, 1.23)
        host.frame()
        host.frame()
        assert popup_fields(host).background != original
        flush()
        line, = (line for line in path.read_text().splitlines() if 'return base' in line)
        assert 'None' in line and 'base[0]' in line and 'base[2]' in line
    finally:
        host.close()


def test_external_edit_disables_the_old_style_binding(tmp_path):
    """The popup may rebind or go read-only. A stale drag cannot change the new formula."""
    path = tmp_path / 'stale.py'
    app = scene(path, """
        from meltygui import gui, imgui, style

        @gui(width=720, height=460)
        def app():
            with style(background=lambda parent, delta: parent + delta * .5):
                imgui.get_window_draw_list().add_rect_filled(0, 0, 100, 100, (.6, .6, .6))
    """)['app']
    source = Source(path).file
    _ = source.tree
    host = Host(app)
    try:
        fields = inspect(host, 'app', 20, 20)
        fields.background = (.4, .4, .4)
        host.frame()
        fields = popup_fields(host)
        start = source.text.index('parent + delta')
        source.splice(start, start + len('parent + delta'), 'parent - delta')
        edited = source.text
        with pytest.raises(ValueError):
            fields.background = (.3, .3, .3)
        host.frame()
        fresh = popup_fields(host)
        if fresh._editable('background'):
            fresh.background = (.25,) * 3
        assert source.text == edited
    finally:
        host.close()
