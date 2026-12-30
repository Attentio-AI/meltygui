"""Fonts load themselves: boot bakes the UI font and a size of each face the app's last first frame
drew with; every other size bakes beside the launch and stands in until it arrives."""
import os
import shutil
import subprocess
import sys

from pathlib import Path
from types import SimpleNamespace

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


def test_the_first_frame_draws_a_face_it_has_at_any_size_and_waits_for_one_it_has_not(io):
    """Before the first frame is on screen a size of a face and weight the atlas has stands in at
    once, pixelated but in its own style; a face or weight it has not got holds the frame for a
    bake of one size of it (`flush_pending`), and its other sizes then stand in too."""
    manager = fonts.FontManager(io)
    manager.prewarm()
    family = fonts._FAMILY_OF[Font.DEJAVU_SANS_18]
    standing = manager.sized(family, 24.0, 400.0)
    assert standing is not None and standing.size == 24.0 and not manager.waiting()
    assert manager.sized(family, 18.0, 700.0) is None and manager.waiting()     # no bold yet
    assert manager.get(Font.JETBRAINS_MONO_19) is None                          # no mono yet
    assert manager.flush_pending() and not manager.waiting()
    assert manager.sized(family, 18.0, 700.0) is not None and manager.get(Font.JETBRAINS_MONO_19) is not None
    assert manager.sized(family, 30.0, 700.0).size == 30.0 and not manager.waiting()
    assert not any(fonts._spec(font).size == 24.0 for font in baked(manager))  # it bakes beside the launch
    manager.dispatch()
    assert {24.0, 30.0} <= {fonts._spec(font).size for font in manager._baking.include}
    assert manager._baking.done.wait(10)  # its wake ends in this test, not the next


def test_sizes_of_one_file_that_draw_other_letters_are_each_there_for_the_first_frame(io):
    """Mono 14 has the UI's letters alone; the editor's mono 19 has box drawing and icons too.
    A stand-in of 19 from 14 would draw those blank, so each is a face of its own."""
    warm = fonts.FontManager(io)
    warm.expect(['JETBRAINS_MONO_14', 'FONTAWESOME_MONO_19'])
    warm.prewarm()
    assert {Font.JETBRAINS_MONO_14, *MONO} <= baked(warm) and not warm.waiting()
    cold = fonts.FontManager(io)
    cold.prewarm()
    cold.get(Font.JETBRAINS_MONO_14)
    cold.flush_pending()
    assert cold.get(Font.JETBRAINS_MONO_19) is None and cold.waiting()


def test_the_next_boot_has_each_face_and_bakes_its_other_sizes_beside_the_launch(io):
    """The hint the first frame left: one size of each face and weight in it bakes before the
    first frame, the rest at once beside the launch, drawn by stand-ins until it arrives."""
    first = fonts.FontManager(io)
    first.prewarm()
    family = fonts._FAMILY_OF[Font.DEJAVU_SANS_18]
    for size, weight in ((16.0, 400.0), (24.0, 400.0), (20.0, 700.0), (28.0, 700.0)):
        first.sized(family, size, weight)
    first.get(Font.FONTAWESOME_MONO_19)
    hint = first.asked()

    boot = fonts.FontManager(io)
    boot.expect(hint)
    boot.prewarm()
    faces = {fonts._spec(font).path for font in baked(boot) if not fonts._spec(font).merge}
    assert len(faces) == len([font for font in baked(boot) if not fonts._spec(font).merge]) == 3
    assert boot._baking is not None                             # the other sizes, beside it
    for size, weight in ((16.0, 400.0), (24.0, 400.0), (20.0, 700.0), (28.0, 700.0)):
        assert boot.sized(family, size, weight).size == size
    assert not boot.waiting()
    assert boot._baking.done.wait(10) and boot.flush_pending()
    assert {16.0, 24.0, 20.0, 28.0} <= {fonts._spec(font).size for font in baked(boot)}  # in that one bake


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
    assert boot._baking.done.wait(10)  # its wake ends in this test, not the next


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
    assert manager._baking.done.wait(10)  # its wake ends in this test, not the next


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
from meltygui.core.runtime import app
from meltygui.core.styling.fonts import Font, _FAMILY_OF

@meltygui.glfw_window(name='Font hold', app_id='font-hold-test', width=320, height=200)
def body():
    from meltygui.core.melty import Melty
    fonts = Melty.font_mgr          # the bold is asked for only once the mono is there
    fonts.get(Font.DEJAVU_SANS_24)  # the UI's face: a stand-in, never a held frame
    both = (fonts.get(Font.JETBRAINS_MONO_14) is not None
            and fonts.sized(_FAMILY_OF[Font.DEJAVU_SANS_18], 18.0, 700.0) is not None)
    print('drawn', 'with' if both else 'without', flush=True)

@app.after_first_frame
def beside():
    from meltygui.core.melty import Melty
    fonts, job = Melty.font_mgr, Melty.font_mgr._baking
    print('24', 'baked' if fonts.peek(Font.DEJAVU_SANS_24) is not None
          else 'baking' if job is not None and Font.DEJAVU_SANS_24 in job.include else 'left out', flush=True)

meltygui.run()
'''


@pytest.mark.skipif(sys.platform != 'darwin' and not (os.environ.get('WAYLAND_DISPLAY') or os.environ.get('DISPLAY')),
                    reason='opens a window')
def test_the_first_frame_on_screen_has_its_fonts(tmp_path, pytestconfig):
    """The first presented frame has the requested faces, on both a cold and a warm launch."""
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
        return [line for line in result.stdout.splitlines() if line.startswith(('drawn', '24'))]

    cold = launch()
    assert cold[-2] == 'drawn with' and cold[-1] in ('24 baking', '24 baked')
    assert hint.read_text() == 'DEJAVU_SANS_18@18@700 DEJAVU_SANS_24 JETBRAINS_MONO_14'
    assert launch() in (['drawn with', '24 baking'], ['drawn with', '24 baked'])    # it may be in by then
    assert not list(hint.parent.glob('atlas-*'))                # no copy of an atlas (64 to 268 MB each)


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

    frame(40.0, False)
    frame(40.0, False)                  # on the slider, now that the first frame laid it out
    frame(40.0, True)
    frame(60.0, True)
    assert active[-1]
    manager.get(Font.JETBRAINS_MONO_19)     # a face the boot has not got: baked between frames
    clock = imgui.get_time()
    assert manager.flush_pending()
    assert sum(hinted for hinted, _ in manager.hint_stats.values()) > 100       # the bake hinted
    assert imgui.get_time() == clock and imgui.get_io().display_size == io.display_size
    before = value[0]
    frame(120.0, True)
    assert active[-1] and value[0] > before
    io.mouse_down[0] = False


def test_a_styled_size_that_is_not_baked_stands_in_at_its_own_size_until_the_bake(io):
    """`style(font_size=...)` asks for sizes as a slider moves: until a size is baked a font of its own
    size stands in for it (the nearest baked font of the face, scaled), and the bake runs beside
    the frames. A face with nothing baked stands in with the UI font's letters at its own size."""
    manager = fonts.FontManager(io)
    manager.prewarm()
    manager.booting = False                 # the first frame is on screen: bakes run beside the frames
    family = fonts._FAMILY_OF[Font.DEJAVU_SANS_18]
    written = manager._handles[Font.DEJAVU_SANS_18]
    assert manager.sized(family, 18.0, 400.0) is written and not manager.waiting()
    standing = manager.sized(family, 21.0, 400.0)
    assert standing is not None and standing is not written and standing.size == 21.0
    assert manager.sized(family, 21.0, 400.0) is standing and not manager.waiting()
    manager.dispatch()                      # after the frame: the bake starts beside the frames
    assert manager._baking.done.wait(10) and manager.flush_pending()
    larger = manager.sized(family, 21.0, 400.0)
    assert larger is not standing and larger.size == 21.0 and larger is manager.sized(family, 21.0, 400.0)
    mono = manager.sized(fonts._FAMILY_OF[Font.JETBRAINS_MONO_19], 12.0, 400.0)
    assert mono is not None and mono.size == 12.0


def test_an_atlas_uploaded_over_frames_asks_for_each_of_them(io, monkeypatch):
    """A renderer that uploads a bake over frames (`stage_font_texture`, 8 MB a frame): each frame
    that has not all of it up asks for the next, so an app gone idle takes the bake without
    waiting for input."""
    import threading
    from meltygui.core.windowing import glfw_utils
    asked = []
    monkeypatch.setattr(glfw_utils, 'request_render', lambda *args: asked.append(args)
                        if threading.current_thread() is threading.main_thread() else None)
    manager = fonts.FontManager(io)
    manager.prewarm()
    manager.booting = False
    manager.get(Font.DEJAVU_SANS_24)
    manager.dispatch()
    assert manager._baking.done.wait(10)
    stages = iter((False, False, True))
    impl = SimpleNamespace(stage_font_texture=lambda job: next(stages), take_font_texture=lambda job: None)
    del asked[:]
    assert not manager.flush_pending(impl) and len(asked) == 1
    assert not manager.flush_pending(impl) and len(asked) == 2
    assert manager.flush_pending(impl) and manager.peek(Font.DEJAVU_SANS_24) is not None


def test_a_bake_dropped_while_it_uploads_frees_its_texture(io):
    """A UI scale change while a bake is half uploaded (`stage_font_texture`): the scale's own bake
    replaces it, and the renderer frees what it uploaded of it (`drop_font_texture`)."""
    manager = fonts.FontManager(io)
    manager.prewarm()
    manager.booting = False
    manager.get(Font.DEJAVU_SANS_24)
    manager.dispatch()
    job = manager._baking
    assert job.done.wait(10)
    dropped = []
    impl = SimpleNamespace(stage_font_texture=lambda job: False, take_font_texture=lambda job: None,
                           drop_font_texture=dropped.append, refresh_font_texture=lambda: None)
    assert not manager.flush_pending(impl)                      # a part of it is up
    assert manager.rebuild(1.5, impl) and dropped == [job] and manager._baking is None


def test_a_manager_made_before_stand_ins_takes_them_when_hotswapped(io):
    """A FontManager the code before stand-ins made, hotswapped to this code while its app runs
    (no `booting`, `_stand_ins` or `_broken` of its own): a new size draws with a stand-in at once
    and bakes beside the frames."""
    manager = fonts.FontManager(io)
    manager.prewarm()
    for name in ('booting', '_stand_ins', '_broken'):
        vars(manager).pop(name, None)
    standing = manager.sized(fonts._FAMILY_OF[Font.DEJAVU_SANS_18], 21.0, 400.0)
    assert standing is not None and standing.size == 21.0
    manager.dispatch()
    assert manager._baking is not None and manager._baking.done.wait(10) and manager.flush_pending()


def test_a_native_frame_bakes_what_it_asked_for_after_it(io, monkeypatch):
    """A native host's frame (Melty.post_frame on Metal) starts the bake of the sizes it asked for
    when it ends, as a GLFW surface's frame does, not at the start of the next."""
    from meltygui.core.melty import Melty
    manager = fonts.FontManager(io)
    manager.prewarm()
    manager.booting = False
    monkeypatch.setattr(Melty, 'font_mgr', manager)
    monkeypatch.setattr(Melty, 'graphics_backend', SimpleNamespace())
    monkeypatch.setattr(Melty, '_post_native_frame', classmethod(lambda cls: None))
    manager.get(Font.DEJAVU_SANS_24)
    Melty.post_frame(None, None)
    assert manager._baking is not None and manager._baking.done.wait(10)


# --- families by name (`style(font=...)`) --------------------------------------
THIN = str(Path(fonts.__file__).parents[2] / 'resources' / 'dejavu' / 'DejaVuSans-ExtraLight.ttf')


def named(name):
    """The family `name`, its lookup answered and taken, as a frame finds it."""
    import time
    number = fonts.family(name)
    fonts.seek()
    family = fonts._NAMED[number - len(fonts._FAMILIES)]
    deadline = time.monotonic() + 5.0
    while family.faces is None and all(answered is not family for answered, _ in tuple(fonts._ANSWERS)):
        assert time.monotonic() < deadline, name
        time.sleep(0.0005)
    return number, family


def test_a_name_is_a_shipped_font_then_a_file_then_a_font_of_the_system():
    assert fonts.family('DejaVu Sans') == fonts._FAMILY_OF[Font.DEJAVU_SANS_18]
    assert fonts.family('JetBrains Mono') == fonts._FAMILY_OF[Font.JETBRAINS_MONO_16]
    assert fonts.lookup(THIN) == {400: THIN}
    assert fonts.lookup('No Such Font Of The Loading Tests') == {}
    assert fonts.family(THIN) == fonts.family(THIN) >= len(fonts._FAMILIES)     # a number of its own, given once
    # What fontconfig lists: one upright face of normal width per weight, a variable font at its default.
    listed = (b'/fonts/Serif-Italic.ttf\t80\t100\t100\t0\n/fonts/Serif.ttf\t80\t0\t100\t0\n'
              b'/fonts/SerifCondensed.ttf\t80\t0\t87\t0\n/fonts/Serif-Bold.otf\t200\t0\t100\t0\n'
              b'/fonts/Serif-Black.ttc\t210\t0\t100\t1\n/fonts/Serif.woff\t50\t0\t100\t0\n'
              b'/fonts/Serif[wght].ttf\t[40 205]\t0\t100\t65536\nnot a line\n')
    assert fonts.faces_of(listed) == {400: '/fonts/Serif.ttf', 700: '/fonts/Serif-Bold.otf'}
    assert fonts.faces_of(b'/fonts/Var[wght].ttf\t[0 205]\t0\t100\t0\n') == {400: '/fonts/Var[wght].ttf'}
    assert fonts.faces_of(b'/fonts/Only-Italic.ttf\t200\t100\t100\t0\n') == {700: '/fonts/Only-Italic.ttf'}
    assert [fonts._weight(fc) for fc in (0, 40, 50, 80, 100, 180, 200, 205, 210)] == [100, 200, 300, 400, 500, 600, 700, 800, 900]


@pytest.mark.skipif(not fonts.lookup('DejaVu Serif'), reason='the system has no DejaVu Serif')
def test_a_weight_of_a_system_family_is_its_nearest_installed_face(io):
    number, serif = named('DejaVu Serif')
    manager = fonts.FontManager(io)
    manager.prewarm()
    manager.flush_pending()
    assert set(serif.faces) == {400, 700}
    manager.sized(number, 22.0, 600.0), manager.sized(number, 22.0, 450.0)
    assert manager.flush_pending()
    drawn = {Path(font.path).name for font in baked(manager) if isinstance(font, fonts.FontSpec) and not font.merge}
    assert drawn == {'DejaVuSerif-Bold.ttf', 'DejaVuSerif.ttf'}


def test_a_family_by_name_is_baked_with_its_icons_and_kept_in_the_hint(io):
    number, thin = named(THIN)
    first = fonts.FontManager(io)
    first.prewarm()
    first.flush_pending()                                       # the lookup's answer is taken between frames
    assert first.sized(number, 32.0, 700.0) is None and first.waiting()
    assert first.flush_pending() and not first.waiting()
    handle = first.sized(number, 32.0, 700.0)
    assert handle is not None
    (variant,) = [font for font in baked(first) if isinstance(font, fonts.FontSpec) and not font.merge]
    assert (variant.path, variant.size) == (THIN, 32.0) and len(first._variant_groups[variant]) == 2     # its icons beside it
    # Told to the binding as its family, so a font pushed from it is found again.
    told = []
    first.tell(SimpleNamespace(set_style_fonts=lambda fonts, resolver, kin: told.extend(fonts)))
    assert (number, 32.0, 400) in [entry[1:] for entry in told]
    hint = first.asked()
    (token,) = [name for name in hint if name.startswith('face:')]
    assert ' ' not in token and token.endswith('@32@400@400=' + fonts._pack(THIN))
    # The next launch bakes it at boot from the hint alone: no lookup, no second bake, no frame held.
    thin.faces = thin.base = None
    boot = fonts.FontManager(io)
    boot.expect(hint)
    boot.prewarm()
    bakes = boot.bakes
    assert boot.sized(number, 32.0, 700.0) is not None and not boot.waiting() and boot.bakes == bakes
    assert thin.faces == {400: THIN}
    # A hint from before families by name, one that names a file that is gone, and one that is cut short.
    thin.faces = thin.base = None
    old = fonts.FontManager(io)
    old.expect(['DEJAVU_SANS_18@16@400', 'JETBRAINS_MONO_19', 'face:' + fonts._pack(THIN) + '@32@400@400=/no/such/file.ttf',
                'face:' + fonts._pack(THIN) + '@32', 'face:', 'face:x@1@2@3', 'face:DejaVu%20Sans@20@400@400=' + fonts._pack(THIN)])
    old.prewarm()
    assert thin.faces is None and {Font.JETBRAINS_MONO_19, Font.DEJAVU_SANS_18} <= baked(old)
    thin.take({400: THIN})
    assert old._baking.done.wait(10)  # its wake ends in this test, not the next


def test_a_name_with_no_font_is_asked_for_nothing(io, capsys):
    number, nothing = named('No Such Font Of The Loading Tests')
    manager = fonts.FontManager(io)
    manager.prewarm()
    manager.flush_pending()
    assert fonts.missing(number) and not fonts.missing(0)
    assert manager.sized(number, 20.0, 400.0) is None and not manager.waiting()
    assert not manager.flush_pending()


def lookups():
    """Every lookup that was started has ended."""
    import threading
    for thread in threading.enumerate():
        if thread.name == 'melty-font-lookup':
            thread.join(5.0)


def launch(monkeypatch, folder):
    """A new launch as far as names go: no lookup is let go yet. Answers the files of `folder` looked up from now on."""
    looked, listed = [], fonts.listed
    monkeypatch.setattr(fonts, 'listed', lambda name: looked.extend([name] * name.startswith(str(folder))) or listed(name))
    monkeypatch.setattr(fonts, '_SEEKING', [False])
    return looked


def hinted(path, size=32):
    """The hint of a first frame that drew the file `path`, named by its path, at `size`."""
    return f'face:{fonts._pack(path)}@{size}@400@400={fonts._pack(path)}'


def test_a_file_that_is_no_font_is_a_name_with_no_font(io, tmp_path, capsys):
    plain = tmp_path / 'plain-text.ttf'
    plain.write_text('not a font\n' * 40)
    assert fonts.lookup(str(plain)) == {} and fonts.lookup(THIN) == {400: THIN}
    number, family = named(str(plain))
    manager = fonts.FontManager(io)
    manager.prewarm()
    manager.flush_pending()
    assert fonts.missing(number)
    assert manager.sized(number, 20.0, 400.0) is None and not manager.waiting()
    assert not manager.flush_pending()
    assert capsys.readouterr().out.count(str(plain)) == 1       # said once


def test_a_font_file_cut_short_is_no_font(tmp_path):
    cut = tmp_path / 'cut-short.ttf'
    cut.write_bytes(Path(THIN).read_bytes()[:4096])             # the directory is whole, the tables are not
    assert fonts.readable(THIN) and not fonts.readable(str(cut))
    assert fonts.lookup(str(cut)) == {}


def test_a_hinted_file_that_is_no_font_any_more_is_looked_up_again(io, tmp_path, capsys, monkeypatch):
    path = str(tmp_path / 'Swapped.ttf')
    shutil.copy(THIN, path)
    hint = [hinted(path)]
    Path(path).write_text('no font any more\n' * 40)
    looked = launch(monkeypatch, tmp_path)
    number = fonts.family(path)
    boot = fonts.FontManager(io)
    boot.expect(hint)
    boot.prewarm()                                              # the boot bake is whole
    lookups()
    boot.flush_pending()
    assert looked == [path] and fonts.missing(number)
    assert boot.sized(number, 32.0, 400.0) is None and not boot.waiting()
    assert capsys.readouterr().out.count(path) == 1


def test_a_face_file_that_goes_while_the_app_runs_leaves_the_next_bake_whole(io, tmp_path, capsys):
    gone, swapped = str(tmp_path / 'Gone.ttf'), str(tmp_path / 'Swapped.ttf')
    shutil.copy(THIN, gone), shutil.copy(THIN, swapped)
    (first, _), (second, _) = named(gone), named(swapped)
    manager = fonts.FontManager(io)
    manager.prewarm()
    manager.flush_pending()
    manager.sized(first, 32.0, 400.0), manager.sized(second, 32.0, 400.0)
    assert manager.flush_pending()
    assert manager.sized(first, 32.0, 400.0) is not None and manager.sized(second, 32.0, 400.0) is not None
    os.remove(gone)
    Path(swapped).write_text('no font any more\n' * 40)
    assert manager.get(Font.JETBRAINS_MONO_19) is None          # another face is asked for: the next bake
    assert manager.flush_pending()
    assert manager.get(Font.JETBRAINS_MONO_19) is not None
    # Both names are looked up again, and are names with no font from then on.
    assert manager.sized(first, 32.0, 400.0) is None and manager.sized(second, 32.0, 400.0) is None
    lookups()
    manager.flush_pending()
    assert fonts.missing(first) and fonts.missing(second) and not manager.waiting()
    said = capsys.readouterr().out
    assert said.count(f'no font named {gone!r}') == 1 and said.count(f'no font named {swapped!r}') == 1
    assert not manager.flush_pending()


def test_a_font_file_replaced_while_the_app_runs_bakes_with_its_new_bytes(tmp_path):
    """The bytes a bake and a stand-in are handed (`_font_bytes`) are read again when the file
    changes, as `readable` checks it, not kept from the first read until a restart."""
    path = tmp_path / 'face.ttf'
    path.write_bytes(Path(THIN).read_bytes())
    assert fonts._font_bytes(str(path)) == Path(THIN).read_bytes()
    bold = Path(THIN).with_name('DejaVuSans-Bold.ttf').read_bytes()
    path.write_bytes(bold)
    os.utime(path, ns=(path.stat().st_atime_ns, path.stat().st_mtime_ns + 10 ** 9))
    assert fonts._font_bytes(str(path)) == bold


def test_a_warm_launch_looks_up_no_name_whose_hinted_files_are_there(io, tmp_path, monkeypatch):
    kept, gone, new = (str(tmp_path / name) for name in ('Kept.ttf', 'Gone.ttf', 'New.ttf'))
    for path in (kept, gone, new):
        shutil.copy(THIN, path)
    hint = [hinted(kept), hinted(gone)]
    os.remove(gone)
    looked = launch(monkeypatch, tmp_path)
    numbers = [fonts.family(path) for path in (kept, gone, new)]    # the styles, made as the app is imported
    boot = fonts.FontManager(io)
    boot.expect(hint)
    boot.prewarm()
    lookups()
    # Looked up: the name whose hinted file is gone, and the one the hint does not name.
    assert sorted(looked) == sorted([gone, new])
    assert boot.sized(numbers[0], 32.0, 400.0) is not None and not boot.waiting()
    # With no hint at all every name is looked up, from the boot bake on.
    cold = [str(tmp_path / 'Cold.ttf')]
    shutil.copy(THIN, cold[0])
    looked = launch(monkeypatch, tmp_path)
    fonts.family(cold[0])
    lookups()
    assert looked == []
    fonts.FontManager(io).prewarm()
    lookups()
    assert looked == cold
    # A style made once the app runs is looked up at once.
    late = str(tmp_path / 'Late.ttf')
    shutil.copy(THIN, late)
    fonts.family(late)
    lookups()
    assert looked == cold + [late]


def scrub(io, monkeypatch):
    """A manager past boot on a clock the test moves, with the wakes it asks for."""
    clock, wakes = [100.0], []
    monkeypatch.setattr(fonts.FontManager, 'BAKE_AFTER', 0.3)
    monkeypatch.setattr(fonts, '_now', lambda: clock[0])
    monkeypatch.setattr(fonts.FontManager, '_wake_in', lambda self, seconds: wakes.append(seconds))
    manager = fonts.FontManager(io)
    manager.prewarm()
    manager.booting = False
    return manager, clock, wakes


def baking(manager):
    return {fonts._spec(font).size for font in manager._baking.include if not fonts._spec(font).merge}


def test_a_scrubbed_size_bakes_after_a_pause_with_what_is_on_screen(io, monkeypatch):
    """Lukas (12-10): scrubbing a font size took "a long time to chug through the font atlas
    imports"; it "should really wait for a break in the input changes to load the font atlas".
    A size asked for after a quiet spell bakes at once; sizes that follow it frame after frame
    stand in until none was new for BAKE_AFTER. Before a bake every view runs once and asks for
    its fonts anew (relative_style.EDITS, and the binding is told them again), and the bake takes
    what that frame asked for: what is on screen, not the sizes passed."""
    from meltygui.core.styling import relative_style
    manager, clock, wakes = scrub(io, monkeypatch)
    family = fonts._FAMILY_OF[Font.DEJAVU_SANS_18]

    def frame(*sizes):
        for size in sizes:
            assert manager.sized(family, size, 400.0) is not None      # baked, or a stand-in draws it
        manager.dispatch()

    edits = relative_style.EDITS[0]
    frame(20.0)                                 # a new size after a quiet spell: a census at once
    assert manager._baking is None and relative_style.EDITS[0] == edits + 1 and fonts._TOLD[1] == -1
    frame(20.0)                                 # every view ran and asked: it bakes
    first = manager._baking
    assert first is not None and 20.0 in baking(manager)
    for size in (21.0, 22.0, 23.0):             # the scrub goes on, a frame each, 50 ms apart
        clock[0] += 0.05
        frame(size)
    assert first.done.wait(10) and manager.flush_pending()
    manager.dispatch()
    assert manager._baking is None and wakes and wakes[-1] <= manager.BAKE_AFTER   # an idle app is woken
    clock[0] += manager.BAKE_AFTER
    frame()                                     # the frame that wake brings: the census
    assert manager._baking is None
    frame(23.0)                                 # what is on screen
    assert baking(manager) & {20.0, 21.0, 22.0, 23.0} == {23.0}
    assert manager._baking.done.wait(10)


def test_a_continuous_drag_reuses_native_ink_and_retires_old_sizes(io, monkeypatch):
    """Allow any small preview cache and different glyph boxes at settlement."""
    manager, clock, _ = scrub(io, monkeypatch)
    manager.asked()
    family = fonts._FAMILY_OF[Font.DEJAVU_SANS_18]
    base = manager.get(Font.DEJAVU_SANS_18)
    pinned = manager.sized(family, 18.375, 400.)
    manager.dispatch()
    for step in range(1, 121):
        clock[0] += .005
        size = 18 + step / 128
        font = manager.sized(family, size, 400.)
        assert font.size == size
        advance, x0, y0, x1, y1, u0, v0, u1, v1, visible = font.glyph(ord('H'))
        assert visible and (u1 - u0) * io.fonts.texture_width == pytest.approx(3 * (x1 - x0), abs=.001)
        assert (v1 - v0) * io.fonts.texture_height == pytest.approx(y1 - y0, abs=.001)
        manager.dispatch()
        assert manager._baking is None
    assert io.fonts.stand_ins < 60
    assert base.size == 18 and pinned.size == 18.375
    clock[0] += manager.BAKE_AFTER
    manager.dispatch()
    manager.sized(family, size, 400.)
    manager.dispatch()
    assert manager._baking.done.wait(3) and manager.flush_pending()
    assert manager.sized(family, size, 400.).glyph(ord('H'))[0] == pytest.approx(advance)
    assert io.fonts.stand_ins == 0


def test_one_edit_that_asks_for_sizes_in_one_frame_bakes_them_at_once(io, monkeypatch):
    """Found 12-10 in the theming lab: one Font factor edit asks for a size of each level in the
    same frame; the first is new after a quiet spell, and so is the frame, so none waits."""
    manager, clock, wakes = scrub(io, monkeypatch)
    family = fonts._FAMILY_OF[Font.DEJAVU_SANS_18]
    for _ in range(2):                          # the edit's frame, then the census frame
        for size in (20.0, 21.5, 23.0):
            manager.sized(family, size, 400.0)
        manager.dispatch()
    assert {20.0, 21.5, 23.0} <= baking(manager) and not wakes
    assert manager._baking.done.wait(10)
