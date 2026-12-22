"""Reference only: the 662-line prototype's comparison model, kept verbatim for examples/links_cost_diff.py.

    comparison = Comparison(Source(path, at='HEAD'), Source(path))   # keep it: the sources hold it weakly
    for kind, before, after in comparison.changes(cache):            # in a view's body, on every run
        ...                                                          # kind: 'add', 'delete' or 'change'

A range is (line, column, end line, end column): file lines from 1, columns from 0, the end
exclusive. One line that became one line is told by the characters that differ, anything else by
whole lines, which end where the next line starts. An empty side is the place the text would go.

An edit of either source runs the reading view again. The view that asks starts the worker, which
ends with its answer. Levers: `SLICE`, `LIMIT`, `spans` (how lines are matched).
"""
import threading
from bisect import bisect_left
from difflib import SequenceMatcher

from meltygui.core.rendering.gui_readers import Readers
from meltygui.core.windowing.glfw_utils import park

# Lever: lines handled before the worker looks for a frame to give way to.
SLICE = 500
# Lever: a block without unique common lines is matched line by line up to this many pairs, else it is one change.
LIMIT = 250_000


class Comparison:
    def __init__(self, before, after):
        self.files = tuple(getattr(source, 'file', source) for source in (before, after))
        self.readers = Readers()
        self.found = (None, ())        # (the versions compared, their changes)
        self.told = self.versions      # what the readers last heard of
        self.busy = False
        self.lock = threading.Lock()
        for file in self.files:
            file.models.add(self)

    @property
    def versions(self):
        return tuple(file.native.version for file in self.files)

    def changes(self, cache):
        """((kind, before, after), ..) of the texts as they are now, () until they are compared."""
        self.readers.note()
        for file in self.files:
            if hasattr(file, 'ready'):
                file.ready()
        if not all(getattr(file, 'loaded', True) for file in self.files):
            return ()
        versions, changes = self.found
        if versions == self.versions:
            return changes
        with self.lock:
            start, self.busy = not self.busy, True
        if start:
            threading.Thread(target=self.work, name='source-comparison', daemon=True).start()
        return ()

    def feed(self):
        """A source moved on (`Source.tell`, any thread)."""
        versions = self.versions
        if versions != self.told:
            self.told = versions
            self.readers.wake()

    def work(self):
        try:
            while True:
                versions = self.versions
                texts = [read(file.native, version) for file, version in zip(self.files, versions)]
                if None in texts:
                    continue
                changes = compare(*texts)
                with self.lock:
                    if versions == self.versions:
                        self.found, self.busy = (versions, changes), False
                        break
        except BaseException:
            self.busy = False
            raise
        self.readers.wake()


def read(native, version):
    """The lines of the text at `version`, or None when it was edited meanwhile."""
    rows = []
    for first in range(0, native.lines, SLICE):
        rows += native.texts(first, SLICE)
        if native.version != version:
            return None
        park()
    return rows


def compare(a, b):
    """The changes between two texts, given as their lines."""
    # After a last line break stands an empty row that is no line: two of them are never matched with a blank line.
    end = -1 if a[-1] == b[-1] == '' else None
    return tuple(change(a, b, *span) for span in spans(a[:end], b[:end]))


def steady(items):
    """`items`, giving way to a frame between slices."""
    for at, item in enumerate(items, 1):
        yield item
        if at % SLICE == 0:
            park()


def common(a, b):
    """How many items `a` and `b` start with alike."""
    count = 0
    for old, new in steady(zip(a, b)):
        if old != new:
            break
        count += 1
    return count


def anchors(a, b):
    """The longest run of pairs (index in `a`, index in `b`), rising in both, of lines each has once."""
    def once(rows):
        places = {}
        for at, row in steady(enumerate(rows)):
            places[row] = -1 if row in places else at
        return places

    right, tops, piles = once(b), [], []
    for row, p in steady(once(a).items()):
        q = right.get(row, -1)
        if p < 0 or q < 0:
            continue
        at = bisect_left(tops, q)
        tops[at:at + 1] = [q]
        piles[at:at + 1] = [(p, q, piles[at - 1] if at else None)]
    found, last = [], piles[-1] if piles else None
    while last:
        found.append(last[:2])
        last = last[2]
    return found[::-1]


def spans(a, b, i=0, j=0):
    """(first, end, first, end) lines of every block that differs, in order; `i`, `j`: where `a` and `b` start."""
    head = common(a, b)
    a, b, i, j = a[head:], b[head:], i + head, j + head
    tail = common(reversed(a), reversed(b))
    a, b = a[:len(a) - tail], b[:len(b) - tail]
    if not a or not b:
        if a or b:
            yield i, i + len(a), j, j + len(b)
        return
    pairs = anchors(a, b)
    if pairs:
        x = y = 0
        for p, q in pairs + [(len(a), len(b))]:
            if p > x or q > y:
                yield from spans(a[x:p], b[y:q], i + x, j + y)
            x, y = p + 1, q + 1
    elif len(a) * len(b) > LIMIT:
        yield i, i + len(a), j, j + len(b)
    else:
        for kind, x, p, y, q in SequenceMatcher(None, a, b, False).get_opcodes():
            if kind != 'equal':
                yield i + x, i + p, j + y, j + q


def place(rows, line):
    """Where line index `line` starts, or the end of the text."""
    return (line + 1, 0) if line < len(rows) else (len(rows), len(rows[-1]))


def change(a, b, i, p, j, q):
    """(kind, before, after) of the lines `i .. p` of `a` that became `j .. q` of `b`."""
    if p - i == q - j == 1:
        old, new = a[i], b[j]
        head = common(old, new)
        tail = common(reversed(old[head:]), reversed(new[head:]))
        before, after = (p, head, p, len(old) - tail), (q, head, q, len(new) - tail)
    else:
        before, after = place(a, i) + place(a, p), place(b, j) + place(b, q)
        if before[:2] == before[2:] and after[:2] == after[2:]:
            # Only the text's last line break came or went.
            if p > i:
                before = (i, len(a[i - 1])) + before[2:]
            else:
                after = (j, len(b[j - 1])) + after[2:]
    kind = 'add' if before[:2] == before[2:] else 'delete' if after[:2] == after[2:] else 'change'
    return kind, before, after
