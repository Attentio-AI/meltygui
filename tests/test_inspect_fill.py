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
        picker, = nodes(cache, 'draw_color_picker')
        channel = min((n for n in nodes(cache, 'draw_float') if cache.graph.parent(n) == picker),
                      key=lambda n: cache.position(n)[1])
        identity = cache.uniques[channel]
        for dx in (0, 36, 0):
            current, = (n for n in nodes(cache, 'draw_float') if cache.uniques[n] == identity)
            x, y = cache.position(current)
            host.frame((x + 24 + dx, y + 8), True)
            host.frame()
            color = popup_fields(host).background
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


def test_picker_keeps_its_owner_across_resize_and_return(tmp_path):
    """The two layouts may use any split or sizes, and the picked gain can use any scale."""
    from test_gui_collision_layout import attach_native
    from test_gui_context_menu import right_click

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

        def channel():
            picker, = nodes(cache, 'draw_color_picker')
            red = min((n for n in nodes(cache, 'draw_float') if cache.graph.parent(n) == picker),
                      key=lambda n: cache.position(n)[1])
            x, y = cache.position(red)
            # The far end of the wrapped row leaves room for the color field on its left.
            edge = cache.graph.rect(red)[2]
            return cache.uniques[red], (x + edge - 20, y + 7)

        first, at = channel()
        wide = cache.graph.rect(popup)[2]
        for width in (398., wide):
            x, y = cache.position(popup)
            _, _, w, h = cache.graph.rect(popup)
            right_click(host, (x + w - 14, y + h - 12), drag=(width - w, 0))
            host.frame()
            assert cache.focus.stack[-1].node == popup
            key, here = channel()
            if width == wide:
                assert key == first
            assert abs(here[1] - at[1]) > 24
            for start in (at, here):
                host.frame(start, True)
                host.frame((start[0] + 14, start[1]), True)
                host.frame()
                now = popup_fields(host).background
                assert now[0] > original[0] if start == here else now == pytest.approx(original, abs=.002)
                host.frame(start, True)
                host.frame(down=False)
                host.frame()
                assert popup_fields(host).background == pytest.approx(original, abs=.002)
            at = here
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


def test_opaque_rule_keeps_the_real_output_without_trial_calls(tmp_path):
    """Any presentation is fine. Keep the drawn color visible with its original inputs."""
    path = tmp_path / 'opaque.py'
    calls = []
    app = scene(path, """
        from meltygui import gui, imgui, style

        def background():
            calls.append(1)
            return (.31, .31, .31)

        @gui(width=700, height=470)
        def app():
            with style(background=background):
                imgui.get_window_draw_list().add_rect_filled(0, 0, 100, 100, (.6, .6, .6))
    """, calls=calls)['app']
    _ = Source(path).tree
    host = Host(app)
    try:
        fields = inspect(host, 'app', 30, 30)
        assert fields.background[:3] == pytest.approx((.31,) * 3, abs=.001)
        assert fields.col == (.6, .6, .6)
        before = len(calls)
        with pytest.raises(ValueError):
            fields.background = (.42, .42, .42)
        assert len(calls) == before
        assert '(.31, .31, .31)' in path.read_text()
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
