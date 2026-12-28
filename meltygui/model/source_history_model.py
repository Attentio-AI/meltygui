"""Read Git metadata on demand. A log entry opens its file only when somebody asks for code."""
import os
from collections.abc import Sequence
from datetime import datetime
from typing import NamedTuple

from meltygui.core.runtime.background import Background
from meltygui.model.source_file_model import framing
from meltygui.model.source_model import Native
from meltygui.model.source_version_model import git, root_of

FORMAT = '--format=%H%x00%P%x00%an%x00%aI%x00%B'
BATCH = 32  # Number of file changes whose blobs we inspect at once for a symbol.


class Commit(NamedTuple):
    id: str
    parents: tuple[str, ...]
    author: str
    date: datetime
    message: str


def metadata(fields):
    oid, parents, author, date, message = (part.decode(errors='replace') for part in fields)
    return Commit(oid, tuple(parents.split()), author, datetime.fromisoformat(date), message.rstrip('\n'))


def resolve(root, at):
    data = git(root, 'log', '-1', '--no-show-signature', FORMAT, '--end-of-options', at, '--')
    return metadata(data.split(b'\0', 4)) if data else None


def definition(blob, keys):
    """Match qualified names with Source's own definition ranges, including decorators."""
    code = Native(blob.decode(errors='replace'))
    code.ask(now=True, blocks=False, sites=[] if b'@' in blob else None)
    code.land()
    paths = []
    span = None
    for cls, name, first, last, _, parent in code.defs():
        path = (paths[parent] if parent >= 0 else ()) + (name,)
        paths.append(path if cls else path + ('locals',))
        if path == keys:
            span = first, last
    if span is None:
        return None, None
    first, last = span
    if b'@' in blob:
        for start, _, _, _, kind, path in reversed(code.sites()):
            if start >= first:
                continue
            if kind != 'decorator' or tuple(path[:-2]) != keys:
                break
            first = start
    return code.span(first, last), (first, last)


def matching(root, changes, keys):
    """Read each side of each change, even when consecutive entries come from different branches."""
    previous = {}
    for i in range(0, len(changes), BATCH):
        batch = changes[i:i + BATCH]
        ids = dict.fromkeys(oid for _, old, new in batch for oid in (old, new) if oid)
        values = {b'': (None, None)}
        missing = [oid for oid in ids if oid not in previous]
        if missing:
            data = git(root, 'cat-file', '--batch', input=b'\n'.join(missing) + b'\n')
            offset = 0
            for oid in missing:
                start = data.index(b'\n', offset) + 1
                _, kind, size = data[offset:start].split()
                if kind != b'blob':
                    raise LookupError('Expected a file in Git history')
                offset = start + int(size) + 1
                values[oid] = definition(data[start:offset - 1], keys)
        values.update((oid, previous[oid]) for oid in ids if oid in previous)
        for commit, old, new in batch:
            before, old_lines = values[old]
            after, lines = values[new]
            if before != after:
                yield commit, old, new, lines or old_lines
        previous = values


def log(source, root):
    if not root:
        return ()
    at = source.at
    if at in (None, 'disk', 'launch'):
        # A new repository can have branches without a commit on the current one.
        if not git(root, 'rev-parse', '--revs-only', 'HEAD').strip():
            return ()
        at = 'HEAD'
    elif source._file is not None and source._commit is None:
        source._file.native.wait(False)
        commit = source._file.commit
        if commit is None:
            raise LookupError(f'Unknown revision {at}')
        at = commit.id
    path = os.path.relpath(source.path, root).replace(os.sep, '/')
    raw = git(root, 'log', '--no-show-signature', '--no-renames', '--no-abbrev', '--raw',
              '--diff-merges=first-parent', '-z', FORMAT, '--end-of-options', at, '--', ':(literal)' + path)
    fields = raw.split(b'\0')
    changes = []
    i = 0
    while i < len(fields) - 1:
        commit = metadata(fields[i:i + 5])
        i += 5
        if fields[i].startswith(b'\n:'):
            _, _, old, new, status = fields[i].split()
            i += 2  # raw diff and pathname
            changes.append((commit, b'' if status == b'A' else old, b'' if status == b'D' else new))
    if source.key_path:
        changes = matching(root, changes, source.key_path)
    return tuple(source._revision(commit.id, commit, *change) for commit, *change in changes)


class References:
    def __init__(self, source, root):
        self.branches, self.tags, self.worktrees = {}, {}, {}
        self.head = None
        if not root:
            return
        refs = git(root, 'for-each-ref', '--format=%(refname) %(objectname) %(*objectname) %(symref)',
                   'refs/heads', 'refs/remotes', 'refs/tags')
        for row in refs.decode(errors='replace').splitlines():
            name, oid, target, symbolic = row.split(' ', 3)
            if symbolic:
                continue
            _, group, key = name.split('/', 2)
            table = self.tags if group == 'tags' else self.branches
            table.setdefault(key, source._revision(target or oid))
        relative = os.path.relpath(source.path, root)
        for entry in git(root, 'worktree', 'list', '--porcelain', '-z').split(b'\0\0'):
            if not entry or b'\0bare\0' in entry or b'\0prunable' in entry:
                continue
            folder, head, *_ = entry.split(b'\0')
            folder = os.fsdecode(folder.removeprefix(b'worktree '))
            name = os.path.basename(folder)
            path = os.path.join(folder, relative)
            self.worktrees[name if name not in self.worktrees else folder] = source._revision(None, path=path)
            if folder == root and head.startswith(b'HEAD ') and head[5:].strip(b'0'):
                self.head = source._revision(head[5:].decode())


class Query:
    """Ordinary Python waits. A frame subscribes before checking the result."""
    def __init__(self, read, source, root):
        self.args = read, source, root
        self.pending = self.readers = self.error = None

    def get(self):
        frame = framing()
        if frame:
            if self.readers is None:
                from meltygui.core.rendering.gui_readers import Readers
                self.readers = Readers()
            self.readers.note()
        if self.pending is None:
            self.pending = Background.submit_io(*self.args)
            self.pending.add_done_callback(self.done)
        if frame and not self.pending.done():
            return None
        try:
            return self.pending.result()
        except (LookupError, OSError, ValueError) as exc:
            self.error = str(exc)
            return None

    def done(self, task):
        if self.pending is task and self.readers is not None:
            self.readers.wake()

    def clear(self):
        task, self.pending, self.error = self.pending, None, None
        if task is not None:
            task.cancel()
        if self.readers is not None:
            self.readers.wake()


class History(Sequence):
    """Newest changes first. Index or slice to get read-only Sources."""
    def __init__(self, source):
        self.source = source
        self.root = root_of(source.path)
        self._log = Query(log, source, self.root)
        self._refs = Query(References, source, self.root)

    def __len__(self):
        return len(self._log.get() or ())

    def __getitem__(self, index):
        return (self._log.get() or ())[index]

    def __iter__(self):
        return iter(self._log.get() or ())

    @property
    def loading(self):
        return self._log.get() is None and not self.error

    @property
    def error(self):
        return self._log.error or self._refs.error

    def refresh(self):
        """Read new commits and names on the next access, leaving held revisions alone."""
        self._log.clear()
        self._refs.clear()
