"""One folder listing per browser, read off the render thread."""

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


class Listing:
    def __init__(self, path):
        folder = Path(path or '.').absolute()
        self.entries = []
        self.error = ''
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

    def open(self, path, cache):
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
        self.pending = self.worker.submit(Listing, path)
        self.pending.add_done_callback(ready)

    def close(self):
        self.target = self.pending = None
        self.worker.shutdown(wait=False, cancel_futures=True)
        self.worker = None
