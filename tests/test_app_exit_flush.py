"""The exit contract of app.run (core/runtime/app.py): the ``finally`` that
stops the file watcher and writes the @save classes, the session, the
settings and the launch overrides (checkpoint). Nothing else runs it, and a
failure there is silent in a desktop-launched app (stderr goes nowhere), so
an edit made in the running app must be proven to land on disk here.

Run: .venv/bin/python -m pytest tests/test_app_exit_flush.py -q
"""
import os
import subprocess
import sys
import textwrap

import pytest


SOURCE = textwrap.dedent('''\
    from meltygui import save


    @save(to_code=True)
    class Settings:
        speed = 1.5
''')


APP = textwrap.dedent('''\
    import pathlib, sys
    import meltygui

    root = pathlib.Path(sys.argv[1])
    sys.path.insert(0, str(root))
    import exit_pkg.settings as settings

    @meltygui.glfw_window(name='Exit flush', app_id='exit-flush-test', width=320, height=200)
    def body():
        pass

    def edit():
        from meltygui.core.melty import FileWatch
        FileWatch.watch_dir(str(root))
        FileWatch.start()
        assert FileWatch.observer.is_alive()
        settings.Settings.speed = 2.25

    meltygui.after_first_frame(edit)
    meltygui.run()
    from meltygui.core.melty import FileWatch
    assert not FileWatch.observer.is_alive()
    assert not FileWatch.observer.emitters
    print('exit ok')
''')


@pytest.mark.skipif(sys.platform != 'darwin' and not (
                    os.environ.get('WAYLAND_DISPLAY') or os.environ.get('DISPLAY')),
                    reason='needs a display: drives a real window through app.run')
def test_run_exits_through_the_checkpoint_with_an_edit(tmp_path):
    """The whole exit path: a window, a first frame, an edit made from
    after_first_frame, MELTY_BENCH's exit after that frame. The finally
    block must write the edit, then the session and settings, and the
    process must exit cleanly (an exception in the block skips all of it
    and leaves a traceback nobody sees)."""
    package = tmp_path / 'exit_pkg'
    package.mkdir()
    (package / '__init__.py').write_text('')
    (package / 'settings.py').write_text(SOURCE)
    script = tmp_path / 'exit_app.py'
    script.write_text(APP)
    env = dict(os.environ, MELTY_BENCH='1',
               XDG_CACHE_HOME=str(tmp_path / 'cache'), XDG_STATE_HOME=str(tmp_path / 'state'),
               XDG_CONFIG_HOME=str(tmp_path / 'config'))
    result = subprocess.run([sys.executable, str(script), str(tmp_path)], env=env,
                            close_fds=False, capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr
    assert 'exit ok' in result.stdout
    text = (package / 'settings.py').read_text()
    assert 'speed = 2.25' in text and text != SOURCE
    assert (tmp_path / 'state' / 'exit-flush-test' / 'session.pkl').exists()
