"""Scope: the code of a class, a function or a module. What `Source(thing)` returns.

    toggles = Source(Toggles)            # a class, a function, a method, a module, or a `Path`
    notes = Source('~/desktop/file.py')  # a str that names a file is that file (`named`: best effort)
    draw_any(toggles.tree)               # its code as keys and values: a class's body, a function's
                                         # `parameters` and `locals`, a module's names
    toggles.tree['show_fps'] = False     # the file on disk says so from here on
    toggles.text                         # its source text; set it and the file is changed
    toggles.file                         # the whole file's `Source`: draw_editor(toggles.file, ...)
    toggles.jump(120, 4)                 # the editors on its file go to file line 120, column 4

    Source(Toggles, at='launch')         # the code as it was when the app started
    Source(Toggles, at='HEAD~1')         # at a git commit

A scope is the code: there is nothing to load, save or keep in step. It is a light handle on
the one text of its file (`file`, model/source_file_model.py: the io that makes this fast), so a
class and the module that defines it are the same text and an edit through either shows in both.
A version that is not the file (`at`) is read only: a write to it is ignored.

What `where` takes: a module is its file, a class or a function the path of its qualified name in
that file's tree (`Knobs.scale`, a nested function under its parent's `locals`). A wrapped or
decorated function is the function it wraps (`__wrapped__`), a bound method its function, a
property its getter. Where a name is defined twice the last definition is meant. Something
without a Python source file (built in, typed at a prompt) raises TypeError.

Levers: `where` (what can be passed), `named` (which str is a path), `Scope.__init__` (`at`: the spelling of versions; the
versions themselves are model/source_version_model.py).
Not there: a definition under an `if` or `try` (its tree path holds the block, its qualified name
does not); the decorators above a definition are not part of its `text`.
Tests: tests/test_source_scope.py.
"""
import os
import sys
import types
from bisect import bisect_left
from typing import TYPE_CHECKING

from meltygui.model.source_model import _SourceMapping

if TYPE_CHECKING:
    from meltygui.model.source_file_model import File
    from meltygui.model.tree_model import Branch

# Lever: how many `__wrapped__` are followed (a decorator that wraps itself would never end).
WRAPS = 32
# Lever: what a str starts with to be a path whether or not a file is there. Anything else
# (`file.py`, `$HOME/file.py`, `~name/file.py`) is a path only when a file is there.
ROOTED = ('~/', '/', './', '../')


def fold(path):
    """`path` with every part that is not there replaced by the one name in its folder that
    differs only in case (`~/desktop` for `~/Desktop`). A part with no such name, or with two, stays."""
    if os.path.exists(path):
        return path
    above, name = os.path.split(path)
    if not name or above == path:
        return path
    above = fold(above)
    try:
        alike = [found for found in os.listdir(above) if found.casefold() == name.casefold()]
    except OSError:
        alike = ()
    return os.path.join(above, alike[0] if len(alike) == 1 else name)


def named(text):
    """The file a str names, or None when it is a text: `Source('~/desktop/file.py')`.
    Best effort: blanks, quotes and `file://` around it go, `~` and `$VARS` are filled in, a
    relative name is under the working folder, and the case of a part that is not there is
    taken from the folder. Nothing raises: a `ROOTED` str without a file is said on stderr and
    is that file from its first edit on, like a `Path`; any other str without a file is a text."""
    name = text.strip()
    if len(name) > 1 and name[0] == name[-1] and name[0] in '\'"':
        name = name[1:-1]
    name = name.removeprefix('file://')
    if not name or '\n' in name or '\0' in name:
        return None
    rooted = name.startswith(ROOTED)
    if '$' in name:
        name = os.path.expandvars(name)
    if name[0] == '~':
        name = os.path.expanduser(name)
    if not rooted:
        # (A text of one line costs one look at the disk here, and nothing else.)
        return os.path.abspath(name) if os.path.isfile(name) else None
    path = fold(os.path.abspath(name))
    if os.path.isfile(path):
        return path
    what = 'is a folder, not a file' if os.path.isdir(path) else 'is not there yet: the first edit creates it'
    print(f'meltygui: Source({text!r}): {path} {what}', file=sys.stderr)
    return path


def where(thing):
    """(file, key path) of the code of `thing`: the file it is written in and where it stands in
    that file's tree. To take another kind of object, unwrap it to a function or a class here."""
    from meltygui.core.runtime.paths import module_file
    from meltygui.model.tree_model import keys_of
    if isinstance(thing, (str, os.PathLike)):          # (a str: a path `named` made of it)
        return os.path.abspath(thing), ()
    module = isinstance(thing, types.ModuleType)
    if not module and not isinstance(thing, type):
        for _ in range(WRAPS):
            inner = getattr(thing, '__wrapped__', None) or getattr(thing, '__func__', None) or getattr(thing, 'fget', None)
            if inner is None:
                break
            thing = inner
    path = module_file(thing)
    name = getattr(thing, '__qualname__', None)
    if path is None or not path.endswith(('.py', '.pyw')) or not (module or name):
        raise TypeError(f'Source({thing!r}): a class, a function or a module written in a Python file has code; this has none')
    return path, () if module else keys_of(name)


class Scope(_SourceMapping):
    """Edit this definition by key or through .text. Its .file holds the entire source."""
    __slots__ = ('_blob', '_commit', '_file', '_history', '_old', '_span', 'at', 'key_path', 'path')

    def __init__(self, thing, at=None):
        self.path, self.key_path = where(thing)
        self.at = at
        self._history = self._file = self._commit = self._old = None
        self._blob = self._span = None
        file = self.file
        if isinstance(thing, type) and not file.fixed:
            file.classes[self.key_path] = thing

    def _revision(self, at, commit=None, old=None, blob=None, span=None, path=None):
        """Carry the qualified name across versions without opening every file in a log."""
        other = object.__new__(Scope)
        other.path, other.key_path, other.at = path or self.path, self.key_path, at
        other._history = other._file = None
        other._commit, other._old, other._blob = commit, old, blob
        other._span = span
        return other

    @property
    def file(self) -> 'File':
        if self._file is None:
            from meltygui.model.source_file_model import opened
            from meltygui.model.source_version_model import capture, version
            capture(self.path)
            self._file = (opened(self.path) if self.at in (None, 'disk') else
                          version(self.path, self.at, self._blob, self._commit))
        return self._file

    @property
    def history(self):
        if self._history is None:
            from meltygui.model.source_history_model import History
            if self.at in (None, 'disk'):
                # A view can construct Source(f) each time it runs. Share the answer with the file.
                histories = self.file.__dict__.setdefault('_histories', {})
                self._history = histories.get(self.key_path)
                if self._history is None:
                    self._history = histories[self.key_path] = History(self)
            else:
                self._history = History(self)
        return self._history

    @property
    def commit(self):
        if self._commit is not None or self.at in (None, 'disk', 'launch'):
            return self._commit
        self.file.ready()
        return self.file.commit

    @property
    def branches(self):
        refs = self.history._refs.get()
        return refs.branches if refs else {}

    @property
    def tags(self):
        refs = self.history._refs.get()
        return refs.tags if refs else {}

    @property
    def worktrees(self):
        refs = self.history._refs.get()
        return refs.worktrees if refs else {}

    @property
    def committed(self):
        refs = self.history._refs.get()
        return refs.head if refs else None

    @property
    def launch(self):
        return self._revision('launch')

    @property
    def tree(self) -> 'Branch':
        """The scope as keys and values (model/tree_model.py), read and written like a dict.
        The view that asks runs again when a reading lands: with other keys it is another object."""
        file = self.file
        file.tree
        grown = file.grown
        grown.note()
        return grown.under(self.key_path)

    def lines(self):
        """(first, last) line of the scope in the text as last read; None when the code has it no longer."""
        file = self.file
        span = self.tree.span
        if span is None:
            return None
        defs = file.defs
        at = bisect_left(defs, span[0], key=lambda found: found[2])
        return (span[0], defs[at][3]) if at < len(defs) and defs[at][2] == span[0] else None

    @property
    def text(self):
        """The source of the scope: the whole file for a module, else the lines of the definition
        (as last read, like the tree). Set it and the file changes: what differs is spliced."""
        file = self.file
        if not self.key_path:
            return file.text
        lines = self.lines()
        return '' if lines is None else file.native.span(*lines)

    @text.setter
    def text(self, text):
        file = self.file
        if file.fixed:
            return
        if not self.key_path:
            file.text = text
            return
        self.tree
        if file.grown.version != file.head:
            file.grown.read()          # its place is of the text as it is now
        lines = self.lines()
        if lines is None:
            raise KeyError(f'{self!r} is not in the code any more')
        native = file.native
        low, high = native.start(lines[0]), native.start(lines[1] + 1)
        old = native.slice(low, high)
        # What both start and end with stays: one splice of what differs.
        head = next((at for at, (a, b) in enumerate(zip(old, text)) if a != b), min(len(old), len(text)))
        most = min(len(old), len(text)) - head
        tail = next((at for at in range(most) if old[-1 - at] != text[-1 - at]), most)
        if head + tail < max(len(old), len(text)):
            file.splice(low + head, high - tail, text[head:len(text) - tail])

    def jump(self, line, column=0):
        """The editors on the file go to file line `line`, at `column` (`Source.jump`)."""
        self.file.jump(line, column)

    def __repr__(self):
        name = '.'.join(key for key in self.key_path if key != 'locals') or 'the module'
        return f'<Source of {name} in {self.path}{f" at {self.at}" if self.at else ""}>'
