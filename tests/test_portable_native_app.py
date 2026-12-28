"""A second ordinary app exercises the real shared frame with recorded GPU calls."""
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path


def test_portable_app_boots_draws_and_checkpoints_without_pro_or_desktop_graphics(tmp_path):
    # A desktop run can already have saved Counter.pkl next to the tool.
    source = Path(__file__).resolve().parents[1] / 'tools/portable_counter'
    application = tmp_path / 'portable_counter'
    application.mkdir()
    for name in ('main.py', 'pyproject.toml'):
        shutil.copyfile(source / name, application / name)
    program = textwrap.dedent('''
        import importlib.abc
        import json
        import os
        import pickle
        from pathlib import Path
        import sys
        from types import SimpleNamespace
        from meltygui.platforms.ios.compile_shaders import generate
        import meltygui

        sandbox, application = map(Path, sys.argv[1:])
        generate(Path(meltygui.__file__).parent, sandbox / 'shaders')
        manifest = (sandbox / 'shaders/metal-programs.json').read_text()
        class NoDesktopOrPro(importlib.abc.MetaPathFinder):
            def find_spec(self, fullname, path=None, target=None):
                if fullname.split('.')[0] in ('OpenGL', 'glfw', 'meltygui_pro'):
                    raise AssertionError('Unexpected platform/app dependency: ' + fullname)
        sys.meta_path.insert(0, NoDesktopOrPro())
        Path.home = classmethod(lambda cls: sandbox)
        os.chdir(application)
        sys.platform = 'ios'
        # The iOS host app provides _hub_files; stand in for it on desktop.
        sys.modules['_hub_files'] = SimpleNamespace(watch_paths=lambda callback: None,
                                                    remote_path=lambda path: None)
        from meltygui.core.runtime.native_app import start_native_application
        from meltygui.core.graphics.metal_renderer import MetalRenderer
        from meltygui.core.windowing import gui_titlebar, titlebar

        class GPU:
            next_texture = 0
            meshes = 0
            def program_manifest(self): return manifest
            def create_texture(self, *args):
                self.next_texture += 1
                return self.next_texture
            def delete_texture(self, *args): pass
            def clear_texture(self, *args): pass
            def upload_texture(self, *args): pass
            def quad(self, *args): pass
            def shape(self, *args): pass
            def set_scene(self, *args): pass
            def mesh(self, *args): self.meshes += 1

        gpu = GPU()
        host = SimpleNamespace(request_frame=lambda: None, set_safe_zone=lambda top, bottom: None,
                               set_keyboard_visible=lambda value: None)
        native = start_native_application({'entry_module': 'main'}, host,
                                          lambda: MetalRenderer(gpu))
        assert native.config['app_id'] == 'melty-portable-counter'
        paint_fps = gui_titlebar.paint_fps
        fps_calls = []
        def record_fps(bar, draw_list, right, counter, compact=False):
            fps_calls.append((counter.fps, compact))
            return paint_fps(bar, draw_list, right, counter, compact)
        gui_titlebar.paint_fps = record_fps
        for frame in range(5):
            info = dict(width=640, height=480, scale=1, now=10+frame/60,
                        presentation_time=10+(frame+1)/60, show_fps=frame >= 2)
            if frame >= 2:
                info['presentation'] = (1, frame+1, 10+frame/60)
            native.frame(info, [])
            native.presented()
        assert len(fps_calls) == 3 and all(compact for _, compact in fps_calls)
        assert fps_calls[0][0] == 0  # No presentation interval yet, rendered as a dash.
        assert all(abs(rate - 60) < .001 for rate, _ in fps_calls[1:])
        native.frame(dict(width=640, height=480, scale=1, now=10.1,
                          presentation_time=10.11, show_fps=False), [])
        assert len(fps_calls) == 3  # The native setting hides the real Melty overlay.
        assert gpu.meshes > 0
        import main
        before = main.Counter.count
        # The centre of the + button, from the app's own levers, below any top chrome.
        x = main.PAD + main.BUTTON / 2
        y = titlebar.top_inset() + main.PAD + main.BUTTON / 2
        for press in range(2):
            for index, kind in enumerate(('touch_begin', 'touch_end', None, None)):
                events = [dict(kind=kind, touch_id=1+press, x=x, y=y)] if kind else []
                now = 10.2 + (press*4 + index)/60
                native.frame(dict(width=640, height=480, scale=1, now=now,
                                  presentation_time=now+.01), events)
            assert main.Counter.count == before + press + 1, (press, main.Counter.count)
        native.suspend()
        state = sandbox / 'Library/Application Support/melty-portable-counter'
        assert (state / 'session.pkl').exists()
        # A fresh install's sources are read-only: the count is kept in the container.
        assert pickle.loads((state / 'Counter.pkl').read_bytes()) == {'count': before + 2}
        assert not (application / 'Counter.pkl').exists()
        native.close()
        assert not any(name.split('.')[0] in ('OpenGL', 'glfw', 'meltygui_pro') for name in sys.modules)
        print('portable app: frames, cache, checkpoint and cleanup passed')
    ''')
    result = subprocess.run([sys.executable, '-c', program, str(tmp_path), str(application)],
                            close_fds=False, text=True, capture_output=True, timeout=45)
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'portable app: frames' in result.stdout
    assert 'Exception in' not in result.stdout and 'Traceback' not in result.stderr, result.stdout + result.stderr
