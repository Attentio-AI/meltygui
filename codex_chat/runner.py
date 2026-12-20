"""The project's tests, run from the chat: `<python> -m pytest -q` over a folder, its output
streamed line by line into a tool message. A backend in shape (`reply(history, attached,
stream)`), so stream.py runs it on its worker and Stop ends the process."""
import atexit
import os
import subprocess
import sys
import weakref

RUNNING = weakref.WeakSet()             # processes still going: ended at exit
# In the child: work from the project's folder, so pytest's paths read from there; the folder
# comes as the first argument, pytest's arguments after it.
BOOT = ('import os, sys; os.chdir(sys.argv[1]); sys.path.insert(0, sys.argv[1]); import pytest; '
        'raise SystemExit(pytest.main(sys.argv[2:]))')
# A project's own pytest configuration, in pytest's order: (file, the section that makes it one).
CONFIGS = (('pytest.toml', ''), ('.pytest.toml', ''), ('pytest.ini', ''), ('.pytest.ini', ''),
           ('pyproject.toml', '[tool.pytest'), ('tox.ini', '[pytest]'), ('setup.cfg', '[tool:pytest]'))


def config(root):
    """The project's own pytest config, or an empty one: never a folder's above it."""
    for name, section in CONFIGS:
        path = os.path.join(root, name)
        if os.path.isfile(path):
            if not section:
                return path
            try:
                with open(path, encoding='utf-8') as handle:
                    if section in handle.read():
                        return path
            except (OSError, UnicodeDecodeError):
                continue
    return os.devnull


class Tests:
    """pytest over `root` and nothing around it: its rootdir, its own config (or none) and its
    conftests only, run from `root`. `command` replaces the call (tests use small scripts).
    The exit code lands on `stream.exit`."""
    name = 'tests'
    __test__ = False                    # not a pytest class

    def __init__(self, root, command=None):
        self.root = os.path.abspath(root)
        self.pytest = command is None
        self.command = command or [sys.executable, '-c', BOOT, self.root, '-q', '--tb=short', '--color=no',
                                   '-p', 'no:cacheprovider', '--rootdir', self.root, '--confcutdir', self.root,
                                   '-c', config(self.root), self.root]

    @property
    def label(self):
        return 'pytest -q' if self.pytest else os.path.basename(self.command[-1])

    def reply(self, history, attached, stream):
        # posix_spawn (CONTRIBUTING): a full path, close_fds=False, no cwd; the folder comes
        # in by argument and PYTHONPATH, so its packages import as they do from its root.
        path = os.environ.get('PYTHONPATH')
        env = dict(os.environ, PYTHONPATH=self.root + (os.pathsep + path if path else ''), PYTHONUNBUFFERED='1')
        process = subprocess.Popen(self.command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, close_fds=False, env=env, text=True,
                                   encoding='utf-8', errors='replace', bufsize=1)
        RUNNING.add(process)
        stream.on_stop(lambda: process.poll() is None and process.terminate())
        try:
            for line in process.stdout:
                yield line
        finally:
            if process.poll() is None:
                process.terminate()
            stream.exit = process.wait()
            process.stdout.close()
            RUNNING.discard(process)


@atexit.register
def end():
    for process in list(RUNNING):
        if process.poll() is None:
            process.kill()
