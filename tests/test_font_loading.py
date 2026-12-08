"""Fonts load themselves: boot bakes the UI font and what the app's last first frame drew with."""
import os
import shutil
import subprocess
import sys

from pathlib import Path

import pytest

from meltygui import imgui
from meltygui.core.styling import fonts, warm_start
from meltygui.core.styling.fonts import Font

MONO = (Font.JETBRAINS_MONO_19, Font.FONTAWESOME_MONO_19)
SMALLER = (-2.0, 0.0, False, False)     # a style two points under the font's own size


@pytest.fixture
def io():
    previous = imgui.get_current_context()
    context = imgui.create_context()
    imgui.set_current_context(context)
    io = imgui.get_io()
    io.display_size, io.delta_time = (300, 200), 1 / 60
    try:
        yield io
    finally:
        imgui.destroy_context(context)
        imgui.set_current_context(previous)


def baked(manager):
    return {font for font, handle in manager._handles.items() if handle is not None}


def test_boot_bakes_the_ui_font_alone_and_another_when_it_is_asked_for(io):
    manager = fonts.FontManager(io)
    manager.prewarm()
    assert baked(manager) == {Font.DEJAVU_SANS_18, Font.FONTAWESOME_14}
    assert not manager.waiting()
    assert manager.get(Font.FONTAWESOME_MONO_19) is None      # drawn without it in this frame
    assert manager.waiting()
    assert manager.flush_pending()
    assert not manager.waiting()
    assert manager.get(Font.FONTAWESOME_MONO_19) is not None
    assert baked(manager) == {Font.DEJAVU_SANS_18, Font.FONTAWESOME_14, *MONO}


def test_the_next_boot_bakes_what_the_first_frame_drew_with_sizes_included(io):
    first = fonts.FontManager(io)
    first.prewarm()
    first.get(Font.FONTAWESOME_MONO_19)
    small = first.styled_font(Font.DEJAVU_SANS_18, SMALLER)
    first._get(small)
    hint = first.asked()
    assert hint == ['DEJAVU_SANS_18@16@400', 'FONTAWESOME_MONO_19']

    boot = fonts.FontManager(io)
    boot.expect(hint)
    boot.prewarm()
    assert not boot.waiting()
    assert boot.get(Font.FONTAWESOME_MONO_19) is not None
    again = boot.styled_font(Font.DEJAVU_SANS_18, SMALLER)
    assert again == small and boot._get(again) is not None
    assert not boot.waiting()
    # Its icons came with it, at the size's share of their own.
    assert len(boot._variant_groups[again]) == 2
    assert Font.DEJAVU_SANS_24 not in baked(boot)


def test_a_font_the_first_frame_no_longer_draws_with_leaves_the_hint(io):
    manager = fonts.FontManager(io)
    manager.expect(['JETBRAINS_MONO_19', 'DEJAVU_SANS_18@16@400'])
    manager.prewarm()
    assert set(MONO) <= baked(manager)
    manager.get(Font.DEJAVU_SANS_18)
    assert manager.asked() == ['DEJAVU_SANS_18']
    # The record has ended: a font asked for later is none of the first frame's.
    manager.get(Font.DEJAVU_SANS_24)
    assert manager.asked() == []


def test_a_hint_written_before_sizes_or_by_another_version_is_read(io):
    manager = fonts.FontManager(io)
    # Until 2026-12-07 the hint named every font that was loaded, eager ones included.
    manager.expect(['DEJAVU_SANS_18', 'FONTAWESOME_14', 'JETBRAINS_MONO_19', 'FONTAWESOME_MONO_19',
                    'NO_SUCH_FONT', 'DEJAVU_SANS_18@large@400', 'DEJAVU_SANS_18@16', 'DEJAVU_SANS_18@18@400', '@', ''])
    manager.prewarm()
    assert baked(manager) == {Font.DEJAVU_SANS_18, Font.FONTAWESOME_14, *MONO}


def test_the_hint_is_kept_between_launches(tmp_path, monkeypatch):
    monkeypatch.delenv('MELTY_COLD', raising=False)
    assert warm_start.font_hint(tmp_path) == ()
    warm_start.remember_fonts(tmp_path, ['DEJAVU_SANS_18@16@400', 'FONTAWESOME_MONO_19'])
    assert warm_start.font_hint(tmp_path) == ('DEJAVU_SANS_18@16@400', 'FONTAWESOME_MONO_19')
    warm_start.remember_fonts(tmp_path, [])
    assert warm_start.font_hint(tmp_path) == ()


def test_a_font_that_is_not_baked_asks_for_the_frame_that_bakes_it(io, monkeypatch):
    # An app that goes idle after the frame that asked would keep drawing without the font.
    from meltygui.core.windowing import glfw_utils
    asked = []
    monkeypatch.setattr(glfw_utils, 'request_render', lambda *args: asked.append(args))
    manager = fonts.FontManager(io)
    manager.prewarm()
    manager.get(Font.DEJAVU_SANS_18)
    assert not asked
    manager.get(Font.FONTAWESOME_MONO_19)
    manager.get(Font.JETBRAINS_MONO_19)       # the same group: one bake, one frame
    assert len(asked) == 1
    manager.flush_pending()
    manager.get(Font.FONTAWESOME_MONO_19)
    assert len(asked) == 1


def test_a_hint_that_is_not_text_starts_the_app_without_one(tmp_path, monkeypatch):
    monkeypatch.delenv('MELTY_COLD', raising=False)
    (tmp_path / 'first-frame-fonts').write_bytes(b'\xff\xfe\x00\x9c garbage \xc3')
    assert warm_start.font_hint(tmp_path) == ()
    warm_start.remember_fonts(tmp_path, ['DEJAVU_SANS_24'])
    assert warm_start.font_hint(tmp_path) == ('DEJAVU_SANS_24',)


def test_a_hint_that_cannot_be_written_leaves_nothing_behind(tmp_path, monkeypatch):
    monkeypatch.delenv('MELTY_COLD', raising=False)
    (tmp_path / 'first-frame-fonts').mkdir()
    warm_start.remember_fonts(tmp_path, ['DEJAVU_SANS_24'])
    assert [path.name for path in tmp_path.iterdir()] == ['first-frame-fonts']


HELD = '''\
import meltygui

@meltygui.glfw_window(name='Font hold', app_id='font-hold-test', width=320, height=200)
def body():
    from meltygui.core.melty import Melty
    from meltygui.core.styling.fonts import Font
    fonts = Melty.font_mgr          # the second font is asked for only once the first is there
    both = fonts.get(Font.DEJAVU_SANS_24) is not None and fonts.get(Font.JETBRAINS_MONO_14) is not None
    print('drawn', 'with' if both else 'without', flush=True)

meltygui.run()
'''


@pytest.mark.skipif(sys.platform != 'darwin' and not (os.environ.get('WAYLAND_DISPLAY') or os.environ.get('DISPLAY')),
                    reason='opens a window')
def test_the_first_frame_on_screen_has_its_fonts(tmp_path, pytestconfig):
    """A real launch, twice. MELTY_BENCH ends it with the first frame that is handed over: without a
    hint that is the third one drawn, the first two having each asked for a font that was not
    baked; with the hint the first launch left, it is the first."""
    script = tmp_path / 'font_hold.py'
    script.write_text(HELD)
    # The folders are kept between runs, all but the app's own: a launch that compiles the
    # shaders and reads the cursor theme anew takes 1.5 s, one that finds them 0.4 s.
    home = Path(pytestconfig.cache.mkdir('font-hold'))
    hint = home / 'cache' / 'font-hold-test' / 'first-frame-fonts'
    shutil.rmtree(hint.parent, ignore_errors=True)
    env = dict(os.environ, MELTY_BENCH='1', MELTY_SHOW_FPS='0',
               **{f'XDG_{name}_HOME': str(home / name.lower()) for name in ('CACHE', 'CONFIG', 'STATE', 'DATA')})
    env.pop('MELTY_COLD', None)

    def launch():
        result = subprocess.run([sys.executable, str(script)], env=env, cwd=tmp_path, close_fds=False,
                                text=True, capture_output=True, timeout=30)
        assert result.returncode == 0, result.stderr[-2000:]
        return [line for line in result.stdout.splitlines() if line.startswith('drawn')]

    assert launch() == ['drawn without', 'drawn without', 'drawn with']
    assert hint.read_text() == 'DEJAVU_SANS_24 JETBRAINS_MONO_14'
    assert launch() == ['drawn with']


def test_hinting_a_bake_leaves_the_widget_that_is_held(io):
    """A font baked while a slider is dragged (a style that sizes text from it): the hinting pass
    finds the glyph rects without a frame of the app's own ImGui context, so the drag goes on."""
    pytest.importorskip('freetype')
    io.ini_file_name = None             # the test's window is not kept in the checkout's imgui.ini
    manager = fonts.FontManager(io)
    manager.prewarm()
    value, active, row = [0.2], [], [30.0]

    def frame(x, down):
        io.mouse_pos = (x, row[0])
        io.mouse_down[0] = down
        imgui.new_frame()
        imgui.set_next_window_position(0.0, 0.0)
        imgui.set_next_window_size(280.0, 100.0)
        imgui.begin('host')
        imgui.set_next_item_width(200.0)
        _, value[0] = imgui.slider_float('value', value[0], 0.0, 1.0)
        active.append(imgui.is_item_active())
        row[0] = (imgui.get_item_rect_min().y + imgui.get_item_rect_max().y) * 0.5
        imgui.end()
        imgui.render()

    io.fonts.get_tex_data_as_rgba32()
    frame(40.0, False)
    frame(40.0, False)                  # on the slider, now that the first frame laid it out
    frame(40.0, True)
    frame(60.0, True)
    assert active[-1]
    manager.get(Font.DEJAVU_SANS_24)
    assert manager.flush_pending()
    width, height, pixels = io.fonts.get_tex_data_as_rgba32()
    clock = imgui.get_time()
    assert manager.hint_atlas(width, height, bytes(pixels)) is not None
    assert sum(hinted for hinted, _ in manager.hint_stats.values()) > 100       # the rects were found
    assert imgui.get_time() == clock and imgui.get_io().display_size == io.display_size
    before = value[0]
    frame(120.0, True)
    assert active[-1] and value[0] > before
    io.mouse_down[0] = False


def test_a_styled_size_that_is_not_baked_is_the_nearest_one_until_the_bake(io):
    """`style(font=...)` asks for sizes as a slider moves: until a size is baked its text keeps
    the nearest size there is, not the font around it."""
    manager = fonts.FontManager(io)
    manager.prewarm()
    family = fonts._FAMILY_OF[Font.DEJAVU_SANS_18]
    written = manager._handles[Font.DEJAVU_SANS_18]
    assert manager.sized(family, 18.0, 400.0) is written and not manager.waiting()
    assert manager.sized(family, 21.0, 400.0) is written and manager.waiting()
    manager.flush_pending()
    larger = manager.sized(family, 21.0, 400.0)
    assert larger is not None and larger is not manager._handles[Font.DEJAVU_SANS_18] and not manager.waiting()
    assert manager.sized(family, 20.0, 400.0) is larger and manager.waiting()
    assert manager.sized(fonts._FAMILY_OF[Font.JETBRAINS_MONO_19], 12.0, 400.0) is None     # none of its family is there
