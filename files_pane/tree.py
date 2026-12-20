"""The files under a project folder, listed and kept current off the render thread.

    tree = listing(root)            # one per folder, shared by every view of it
    tree.dirs['']                   # (subfolders, files) of the root; keys are '/' relative paths
    tree.files                      # every file, relative, in walk order
    tree.read(cache, node)          # wake `node` when the listing changes; `leave` when it retires

A worker walks the folder breadth first and publishes every PUBLISH_S (spaced out as the listing
grows, see SPACING), so a big tree shows its top at once. On Linux one inotify descriptor watches the listed folders (the first WATCHES): the watcher thread
blocks in `select` (nothing runs while the folder is quiet) and relists only the folders an event
names. Elsewhere the listing is taken once. What is skipped is SKIP and SKIP_SUFFIX.
"""
import ctypes
import ctypes.util
import heapq
import os
import re
import select
import struct
import sys
import threading
import time
from collections import deque

SKIP = frozenset({'.git', '.hg', '.svn', '.venv', 'venv', '__pycache__', 'node_modules', '.mypy_cache',
                  '.pytest_cache', '.ruff_cache', '.tox', '.nox', '.idea', '.melty', '.cache', '.DS_Store',
                  '.ipynb_checkpoints', '.eggs'})
SKIP_SUFFIX = ('.pyc', '.pyo', '.egg-info', '.swp')
PUBLISH_S = 0.05        # how often a running walk shows what it has, at least
SPACING = 10            # and at most this share of its time: a publish costs its listing's size
CHUNK = 2000            # files per regex call of a search (well under a millisecond)
LIMIT = 2000            # matches a search ranks and returns
WATCHES = 8192          # folders one tree watches, the first listed (the top): the user's inotify budget is shared

_trees = globals().get('_trees', {})        # root -> Tree, while a view reads it
_lock = globals().get('_lock') or threading.Lock()


def skipped(name):
    return name in SKIP or name.endswith(SKIP_SUFFIX)


def order(name):
    return name.lower(), name


def listing(root):
    """The shared Tree of `root` (an absolute folder path)."""
    root = os.path.abspath(os.path.expanduser(root))
    with _lock:
        tree = _trees.get(root)
        if tree is None:
            tree = _trees[root] = Tree(root)
        return tree


class Tree:
    def __init__(self, root):
        self.root = root
        self.dirs = {}              # rel folder -> (subfolders, files), names sorted; replaced whole on publish
        self.files = ()             # every listed file, relative
        self.generation = 0         # bumped on every publish
        self.missing = not os.path.isdir(root)
        self.settled = threading.Event()    # set when the walk (or a relist) has been published
        self.readers = {}           # (id(cache), node) -> (cache, node)
        self.work = {}              # the worker's copy of dirs
        self.closed = False
        self.watch = Watch.open() if sys.platform.startswith('linux') and not self.missing else None
        self.thread = threading.Thread(target=self.run, name=f'files {os.path.basename(root)}', daemon=True)
        self.thread.start()

    # --- readers (render thread) ---------------------------------------------
    def read(self, cache, node):
        self.readers[(id(cache), node)] = (cache, node)

    def leave(self, cache, node):
        self.readers.pop((id(cache), node), None)
        if not self.readers:
            with _lock:
                if _trees.get(self.root) is self:
                    del _trees[self.root]
            self.close()

    def close(self):
        self.closed = True
        if self.watch is not None:
            self.watch.close()

    # --- the worker -----------------------------------------------------------
    def run(self):
        if self.missing:
            self.settled.set()
            return
        try:
            self.walk([''])
            self.publish()
            while self.watch is not None and not self.closed:
                changed = self.watch.wait()
                if changed is None:
                    return
                if '' in changed and not os.path.isdir(self.root):
                    self.missing = True
                    self.work.clear()
                    self.publish()
                    return
                self.relist(changed)
                self.publish()
        finally:
            if self.watch is not None:
                self.watch.release()

    def walk(self, queue):
        queue, due = deque(queue), time.monotonic() + PUBLISH_S
        while queue and not self.closed:
            rel = queue.popleft()
            path = os.path.join(self.root, rel)
            if rel and os.path.islink(path):
                real = os.path.realpath(path)
                if real == self.root or real.startswith(self.root + os.sep):
                    self.work[rel] = ((), ())       # a link back into the project: listed, not walked twice
                    continue
            subs = self.list(rel)
            queue.extend(f'{rel}/{name}' if rel else name for name in subs)
            if time.monotonic() > due:
                start = time.monotonic()
                self.publish(final=False)
                now = time.monotonic()
                due = now + max(PUBLISH_S, SPACING * (now - start))

    def list(self, rel):
        """List one folder into `work` and watch it. Returns its subfolders."""
        path = os.path.join(self.root, rel) if rel else self.root
        subs, files = [], []
        try:
            with os.scandir(path) as entries:
                for entry in entries:
                    if skipped(entry.name):
                        continue
                    try:
                        folder = entry.is_dir()     # a link to a folder is a folder
                    except OSError:
                        folder = False
                    (subs if folder else files).append(entry.name)
        except OSError:
            self.work.pop(rel, None)
            return ()
        subs.sort(key=order)
        files.sort(key=order)
        self.work[rel] = (tuple(subs), tuple(files))
        if self.watch is not None:
            self.watch.add(path, rel)
        return subs

    def relist(self, rels):
        """Relist the folders an event named; walk new subfolders, drop removed ones."""
        for rel in sorted(rels, key=len):
            if rel not in self.work and rel:
                continue                            # under a folder already dropped or not yet listed
            before = set(self.work.get(rel, ((), ()))[0])
            after = set(self.list(rel))
            for gone in before - after:
                self.drop(f'{rel}/{gone}' if rel else gone)
            self.walk([f'{rel}/{name}' if rel else name for name in sorted(after - before)])

    def drop(self, rel):
        prefix = rel + '/'
        for key in [key for key in self.work if key == rel or key.startswith(prefix)]:
            del self.work[key]

    def publish(self, final=True):
        work = self.work
        self.dirs = dict(work)
        self.files = tuple(f'{rel}/{name}' if rel else name for rel in work for name in work[rel][1])
        self.generation += 1
        if final:
            self.settled.set()
        for cache, node in list(self.readers.values()):
            cache.wake(node)


def search(files, query, current=None):
    """(best, count): the best LIMIT of the files whose path holds the letters of `query` in order,
    and how many do. Best first: a name that starts with them, holds them, holds the letters; then a
    path that holds them, holds the letters; shorter paths first within each. Case and spaces are
    ignored. The listing is read CHUNK files per regex call, so a worker gives the interpreter back
    between them; `current()` false there drops a search a newer one replaced (returns None)."""
    letters = query.replace(' ', '').lower()
    if not letters:
        return [], 0
    # Up to each letter, anything but it: a line is read once, never backtracked.
    escaped = [re.escape(letter) for letter in letters]
    find = re.compile('(?m)^' + ''.join(f'[^{e}\n]*{e}' for e in escaped) + '.*$').findall
    name_has = re.compile(''.join(f'[^{e}]*{e}' for e in escaped)).match

    def rank(path, chunk):
        name = path[path.rfind('/') + 1:]
        tier = (0 if name.startswith(letters) else 1 if letters in name else 2 if name_has(name)
                else 3 if letters in path else 4)
        return tier, len(path), path, chunk
    index = Index.of(files)
    best, count = [], 0
    for chunk, text in enumerate(index.lowered):
        if current is not None and not current():
            return None
        found = find(text)
        count += len(found)
        best = heapq.nsmallest(LIMIT, best + [rank(path, chunk) for path in found])
    picked = dict.fromkeys((low, chunk) for _, _, low, chunk in best)   # paths differing only in case share one
    return [path for low, chunk in picked for path in index.original(low, chunk)], count


def marks(path, query):
    """Where the letters of `query` fall in `path`, as indices: in the name when it holds them all."""
    letters = query.replace(' ', '').lower()
    low = path.lower()
    start = low.rfind('/') + 1
    for begin in (start, 0):
        at, found = begin, []
        for letter in letters:
            at = low.find(letter, at)
            if at < 0:
                break
            found.append(at)
            at += 1
        else:
            return found
    return []


class Index:
    """A listing as a search reads it: lower case texts of CHUNK files each, and the way back to the
    files' own case. Kept for the last few listings searched, from any thread."""
    kept = {}
    lock = threading.Lock()

    @classmethod
    def of(cls, files):
        with cls.lock:
            index = cls.kept.get(id(files))
            if index is None or index.files is not files:
                if len(cls.kept) > 3:
                    cls.kept.clear()
                index = cls.kept[id(files)] = cls(files)
            return index

    def __init__(self, files):
        self.files = files
        self.size = CHUNK
        self.lowered = ['\n'.join(files[at:at + CHUNK]).lower() for at in range(0, len(files), CHUNK)]
        self.cases = {}             # chunk -> {lower case path: path}, made for the chunks a result is in

    def original(self, low, chunk):
        """The files of `chunk` whose lower case path is `low`: one, or a few that differ only in case."""
        cases = self.cases.get(chunk)
        if cases is None:
            paths = self.files[chunk * self.size:(chunk + 1) * self.size]
            cases = self.cases[chunk] = {path.lower(): path for path in paths}
            if len(cases) < len(paths):
                cases['', 'twins'] = paths          # some differ only in case: look those up by scanning
        twins = cases.get(('', 'twins'))
        if twins is not None:
            return [path for path in twins if path.lower() == low]
        return (cases[low],)


class Watch:
    """One inotify descriptor over the listed folders; `wait` blocks until one changes."""
    MASK = 0x100 | 0x200 | 0x40 | 0x80 | 0x400 | 0x800    # create, delete, moved from/to, delete/move self
    OVERFLOW = 0x4000
    HEAD = struct.Struct('iIII')
    libc = None

    @classmethod
    def open(cls):
        if cls.libc is None:
            cls.libc = ctypes.CDLL(ctypes.util.find_library('c'), use_errno=True)
            cls.libc.inotify_add_watch.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_uint32)
        fd = cls.libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
        return cls(fd) if fd >= 0 else None

    def __init__(self, fd):
        self.fd = fd
        self.stop_read, self.stop_write = os.pipe()
        self.folders = {}           # watch descriptor -> rel
        self.full = False           # the kernel's watch limit was reached

    def add(self, path, rel):
        if self.full or len(self.folders) >= WATCHES:
            return
        wd = self.libc.inotify_add_watch(self.fd, os.fsencode(path), self.MASK)
        if wd >= 0:
            self.folders[wd] = rel
        elif ctypes.get_errno() == 28:      # ENOSPC: fs.inotify.max_user_watches
            self.full = True

    def wait(self):
        """The rel folders that changed since the last wait, or None once closed."""
        ready, _, _ = select.select((self.fd, self.stop_read), (), ())
        if self.stop_read in ready:
            return None
        changed = set()
        while True:
            try:
                data = os.read(self.fd, 65536)
            except BlockingIOError:
                return changed
            except OSError:
                return None
            at = 0
            while at < len(data):
                wd, mask, _, size = self.HEAD.unpack_from(data, at)
                at += self.HEAD.size + size
                if mask & self.OVERFLOW:
                    changed.update(self.folders.values())
                rel = self.folders.get(wd)
                if rel is None:
                    continue
                if mask & (0x400 | 0x800):          # the watched folder itself went
                    changed.add(rel.rpartition('/')[0] if rel else '')
                    del self.folders[wd]
                else:
                    changed.add(rel)

    def close(self):
        """Wake the worker out of `select`; it releases the descriptors as it leaves."""
        try:
            os.write(self.stop_write, b'x')
        except OSError:
            pass

    def release(self):
        for fd in (self.fd, self.stop_read, self.stop_write):
            try:
                os.close(fd)
            except OSError:
                pass
