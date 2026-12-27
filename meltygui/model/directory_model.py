"""One folder listing per browser, read off the render thread."""

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote, urlsplit


def _favorites():
    home = Path.home()
    config = Path(os.environ.get('XDG_CONFIG_HOME') or home / '.config')
    for source in (config / 'gtk-3.0' / 'bookmarks', home / '.gtk-bookmarks'):
        try:
            lines = source.read_text(encoding='utf-8', errors='replace').splitlines()
            break
        except FileNotFoundError:
            continue
        except OSError:
            return {}
    else:
        return {}

    favorites = {}
    for line in lines:
        uri, _, label = line.partition(' ')
        try:
            parts = urlsplit(uri)
        except ValueError:
            continue
        path = unquote(parts.path)
        if '\0' in path or '\0' in uri:
            continue
        if parts.scheme == 'file' and parts.netloc.lower() in ('', 'localhost') and path.startswith('/'):
            target = str(Path(path))
            name = Path(path).name or '/'
        elif parts.scheme and parts.netloc and parts.scheme != 'file':
            target = uri
            name = Path(path).name or parts.hostname or uri
        else:
            continue
        favorites.setdefault(target, label.strip() or name)
    return favorites


def _mounted_path(uri, connect):
    """Only the Connect button requests a new desktop mount."""
    import shutil
    import subprocess

    gio = shutil.which('gio')
    if not gio:
        return None
    try:
        if connect:
            subprocess.run([gio, 'mount', uri], stdin=subprocess.DEVNULL, capture_output=True,
                           check=False, close_fds=False, timeout=8)
        info = subprocess.run(
            [gio, 'info', '-a', 'standard::type', uri], capture_output=True, check=True,
            env=dict(os.environ, LC_ALL='C.UTF-8'), close_fds=False, timeout=4,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    for line in info.stdout.splitlines():
        if line.startswith(b'local path: /'):
            return Path(os.fsdecode(line.removeprefix(b'local path: ')))


class Listing:
    def __init__(self, path, *, connect=False):
        self.favorites = _favorites()
        self.entries = []
        self.error = ''
        if path in self.favorites and not os.path.isabs(path):
            folder = _mounted_path(path, connect)
            if folder is None:
                self.folder = None
                self.parents = {}
                name = self.favorites[path]
                self.error = f'Open {name} in Files to sign in' if connect else f'{name} is not connected'
                return
        else:
            folder = Path(path or '.').absolute()
        try:
            if folder.is_file():
                folder = folder.parent
            with os.scandir(folder) as items:
                self.entries = [(item.name, item.is_dir()) for item in items]
            self.entries.sort(key=lambda item: (not item[1], item[0].casefold()))
        except OSError as error:
            self.error = error.strerror

        self.folder = folder
        self.parents = {folder.name or str(folder): str(folder)}
        self.parents.update({str(parent): str(parent) for parent in folder.parents})


class Directory:
    def __init__(self):
        self.target = None
        self.worker = None
        self.pending = None

    def read(self, path, cache):
        listing = self.pending.result() if self.pending and self.pending.done() else None
        if path == self.target or (listing and path == str(listing.folder)):
            return listing
        self.open(path, cache)

    def open(self, path, cache, *, connect=False):
        if self.worker is None:
            self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix='directory')
            cache.on_retire(cache.current, self.close)
        if self.pending:
            self.pending.cancel()
        node = cache.current

        def ready(result):
            if result is self.pending and not result.cancelled():
                cache.wake(node)

        self.target = path
        self.pending = self.worker.submit(Listing, path, connect=connect)
        self.pending.add_done_callback(ready)

    def close(self):
        self.target = self.pending = None
        self.worker.shutdown(wait=False, cancel_futures=True)
        self.worker = None
