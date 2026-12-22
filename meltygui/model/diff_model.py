"""Diff: the changed lines of two `Source`s as pairs of character ranges that follow both texts.

    diff = Diff(old, new)
    diff.pairs()                          # [(old low, old high, new low, new high, kind)] in text order, as the texts are now
    diff.across(old, low, high)           # (low, high, kind) of the same lines in the other text

`kind` is 'change', 'add' (lines only `b` has: the `a` range is empty, where they would go) or
'delete'. It is a `Relation` of core/rendering/places.py: two editors on the two sources get
ribbons between the pairs with nothing more said, and `relate(Diff(a, b))` asks for it by name.

Cost: an edit is carried over the pairs at once (`carry`), so a ribbon never points at where
its lines were. Texts up to `INLINE` characters are compared again in the same frame; longer
ones on a thread, which asks for a frame when it is through.

Levers: `INLINE`, `SIMILAR`, `SAMPLE`. Not here: pairs inside a line, moved blocks.
"""
import threading
from bisect import bisect_left, bisect_right
from collections import Counter
from difflib import SequenceMatcher
from itertools import accumulate

from meltygui.model.tree_model import carry

INLINE = 120000                  # characters of both texts compared in the frame that edits one
SIMILAR = .5                     # share of the smaller text's lines two texts must share to be paired unasked
SAMPLE = 20000                   # characters of each text that share is counted over
KIND = {'replace': 'change', 'insert': 'add', 'delete': 'delete'}


def compare(old, new):
    """[(old low, old high, new low, new high, kind)] of the lines that differ between two texts.
    The lines both have once are matched first (their longest run in order: `anchors`); only
    what lies between two of them and is not equal already is compared line by line, so the
    cost follows the size of the texts and not the product of what repeats in them."""
    a, b = old.splitlines(keepends=True), new.splitlines(keepends=True)
    # The lines both start and end with are not looked at: an edit costs its neighbourhood.
    most = min(len(a), len(b))
    head = next((at for at in range(most) if a[at] != b[at]), most)
    tail = next((at for at in range(most - head) if a[-1 - at] != b[-1 - at]), most - head)
    starts_a, starts_b = [0, *accumulate(map(len, a))], [0, *accumulate(map(len, b))]
    found = []
    i, j = head, head
    for stop_i, stop_j in (*anchors(a, b, head, len(a) - tail, len(b) - tail), (len(a) - tail, len(b) - tail)):
        if a[i:stop_i] != b[j:stop_j]:
            matcher = SequenceMatcher(None, a[i:stop_i], b[j:stop_j], autojunk=False)
            found.extend((starts_a[i + i1], starts_a[i + i2], starts_b[j + j1], starts_b[j + j2], KIND[tag])
                         for tag, i1, i2, j1, j2 in matcher.get_opcodes() if tag != 'equal')
        i, j = stop_i + 1, stop_j + 1
    return found


def anchors(a, b, head, end_a, end_b):
    """[(index in a, index in b)] of lines `head ..` that each text has exactly once, as the longest
    run in the order of both: where the two texts are known to be the same place."""
    once_a, once_b = Counter(a[head:end_a]), Counter(b[head:end_b])
    where = {line: at for at, line in enumerate(b[head:end_b], head) if once_b[line] == 1 and once_a.get(line) == 1}
    matched = [(at, where[line]) for at, line in enumerate(a[head:end_a], head) if line in where]
    # The longest increasing run of the b indexes (patience): tops[n] ends the best run of length n + 1.
    tops, ends, back = [], [], []
    for at, (_, other) in enumerate(matched):
        slot = bisect_left(tops, other)
        if slot == len(tops):
            tops.append(other)
            ends.append(at)
        else:
            tops[slot], ends[slot] = other, at
        back.append(ends[slot - 1] if slot else -1)
    run, at = [], ends[-1] if ends else -1
    while at >= 0:
        run.append(matched[at])
        at = back[at]
    return run[::-1]


class Diff:
    def __init__(self, a, b):
        self.a, self.b = a, b
        self.found = []            # the pairs, as of `read`
        self.read = None           # the versions (`Source.head`) of both texts `found` stands in
        self.fresh = None          # the versions it was last compared at
        self.busy = False          # a comparison is under way on a thread
        self.landed = None         # (versions, pairs) from that thread

    def pairs(self):
        a, b = self.a, self.b
        heads = a.head, b.head
        if self.landed is not None:
            self.read, self.found = self.landed
            self.fresh, self.landed = self.read, None
        if heads != self.read:
            if a.native.size + b.native.size <= INLINE:
                self.found, self.fresh = compare(a.text, b.text), heads
            else:
                self.follow(heads)
            self.read = heads
        if self.fresh != heads and not self.busy:
            self.ask(heads)
        return self.found

    def follow(self, heads):
        """Carry the pairs over the splices made since they were read."""
        if self.read is None:
            return
        moved = []
        for side, source in enumerate((self.a, self.b)):
            entries = source.since(self.read[side])
            if entries is None:
                self.found, self.fresh = [], None
                return
            moved.append(entries)
        self.found = [(*carry(moved[0], low, high), *carry(moved[1], start, end), kind)
                      for low, high, start, end, kind in self.found]

    def ask(self, heads):
        """Compare the texts as they are on a thread: the copies are taken here, the result lands in `pairs`."""
        self.busy = True
        old, new = self.a.text, self.b.text

        def work():
            try:
                self.landed = heads, compare(old, new)
            finally:
                self.busy = False
            from meltygui.core.windowing.glfw_utils import request_render
            request_render()
        threading.Thread(target=work, name='diff', daemon=True).start()

    def across(self, subject, low, high):
        """(low, high, kind) in the other text of the characters `low .. high` of `subject`: the pair
        that holds `low`, else the same lines (kind None), counted from the pair before."""
        found = self.pairs()
        here, there = (0, 2) if subject is self.a else (2, 0)
        at = bisect_right([pair[here] for pair in found], low) - 1
        if at < 0:
            return low, high, None
        pair = found[at]
        if low < pair[here + 1] or (pair[here] == pair[here + 1] == low):
            return pair[there], pair[there + 1], pair[4]
        shift = pair[there + 1] - pair[here + 1]
        return low + shift, high + shift, None


def similar(a, b):
    """The `Diff` of two texts that share most of their lines: two versions of one file, a copy that
    was edited. None for texts that share few, False while either is not here yet."""
    if a.native.size == 0 or b.native.size == 0:
        return False
    if getattr(a, 'loaded', True) is False or getattr(b, 'loaded', True) is False:
        return False
    lines = [set(filter(None, map(str.strip, source.native.slice(0, SAMPLE).splitlines()))) for source in (a, b)]
    least = min(map(len, lines))
    return Diff(a, b) if least and len(lines[0] & lines[1]) >= SIMILAR * least else None
