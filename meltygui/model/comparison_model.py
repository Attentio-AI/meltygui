"""A comparison describes parts of two values. Neither side needs to be a view.

A tuple addresses a key path, a range a run of lines, a slice a span of
characters. Empty intervals name the seam at which their partner fits.
"""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Match:
    left: tuple | range | slice
    right: tuple | range | slice
    kind: str = 'link'
    parts: tuple = ()

    def at(self, line, side):
        """Zoom into a run of unchanged lines without expanding the whole file."""
        here = self.right if side else self.left
        if line not in here:
            return None
        index = line - here.start
        return Match(self.left[index:index + 1], self.right[index:index + 1], 'equal')


@dataclass
class Comparison:
    left: object
    right: object
    matches: tuple = ()

    def read(self, wake=None):
        return self.matches


def align(left, right):
    """A lossless partition of both strings by lines, with a finer partition of small replacements."""
    from difflib import SequenceMatcher
    a, b = left.splitlines(True), right.splitlines(True)
    x = y = 0
    for kind, i, j, k, l in SequenceMatcher(None, a, b).get_opcodes():
        size = sum(map(len, a[i:j]))
        other = sum(map(len, b[k:l]))
        parts = ()
        if kind == 'replace' and size + other <= 768:
            finer = SequenceMatcher(None, left[x:x + size], right[y:y + other], autojunk=False)
            parts = tuple(Match(slice(x + p, x + q), slice(y + s, y + t), tag)
                          for tag, p, q, s, t in finer.get_opcodes())
        yield Match(range(i, j), range(k, l), kind, parts)
        x += size
        y += other


class Difference(Comparison):
    """Keep only an alignment of the current pair of Source revisions. Coalesce edits during a long read."""
    revision = pending = None

    def read(self, wake=None):
        revision = self.left.head, self.right.head
        if self.pending is not None:
            if wake and not self.pending.done():
                return ()
            self.revision, self.matches = self.pending.result()
            self.pending = None
        if self.revision == revision:
            return self.matches
        a, b = self.left.native.text(), self.right.native.text()
        if not wake or len(a) + len(b) < 6000:
            self.revision, self.matches = revision, tuple(align(a, b))
            return self.matches
        from concurrent.futures import ThreadPoolExecutor
        worker = ThreadPoolExecutor(1)
        self.pending = worker.submit(lambda: (revision, tuple(align(a, b))))
        self.pending.add_done_callback(lambda _: wake())
        worker.shutdown(wait=False)
        return ()


def properties(value, paths):
    """The correspondence between an ordinary mapping of Source fields and their text."""
    from meltygui.model.source_model import Source
    from meltygui.model.source_scope_model import Scope
    from meltygui.model.tree_model import Branch
    if isinstance(value, (Source, Scope, Branch)):
        branch = value if isinstance(value, Branch) else value.tree
        matches = tuple(Match(span, path) for path in paths if (span := literal(branch.tree, branch.path + path)))
        yield branch.tree.source, matches


def literal(tree, path):
    """Resolve a collection key by identity, following pending splices without forcing a parse."""
    node = 0
    for key in path:
        found = tree.source.native.tree_find(node, key)
        if found is None:
            return
        node = found[0]
    span = tree.where(path[:-1], path[-1], node)
    if span and span[1] > span[0]:
        return slice(*span)
