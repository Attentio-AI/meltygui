"""Where an editor shows the values and the lines of its text, for the links between views
(core/rendering/gui_links.py), and what corresponds in two texts that were linked: their changed lines.

    located = Located(ed, cache)           # one per session, registered by the view on every run
    located.visible(margin)                # the values of the code on the lines in view: `Address(branch, key)`
    located.locate(Address(branch, key))   # where that value's text stands, in the pane's content
    located.locate(Address(source, Lines(4, 9)))

A value is found through the tree of the source (model/tree_model.py), and only once someone reads
that tree (a `draw_any(source)`): an editor alone grows none. Its text is placed by offsets brought
forward over the edits made since the reading (`Tree.where`), so a ribbon stays on its literal
while it is typed in or dragged.

`link(old, new)` on two Sources gives their changed lines (`changed`): one `difflib` pass over the
two texts whenever either moved. Lever: `LARGEST`, past which nothing is compared.
"""
import difflib

from meltygui.core.rendering.gui_links import ADDED, BUCKET, CHANGED, EPOCH, REMOVED, Address, Lines, corresponds
from meltygui.model.source_model import _SourceMapping
from meltygui.model.tree_model import LEAF, TUPLE, Branch

# Lever: lines of either text past which two linked texts are not compared (the pass runs on the render thread).
LARGEST = 20000
KINDS = {'replace': CHANGED, 'delete': REMOVED, 'insert': ADDED}


class Located:
    """The locator of one editor session."""

    def __init__(self, ed, cache):
        self.ed, self.cache = ed, cache
        self.node, self.width, self.height = 0, 0., 0.
        self.key, self.held = None, ()         # the stamp `held` was read at; [(Address, rect, low, high)]
        self.margin = 0.                       # pixels around the viewport `held` covers

    def grown(self):
        """The tree of the text, taken as it was last read, or None when nobody reads it."""
        grown = getattr(self.ed.source, 'grown', None)
        if grown is not None and not self.ed.standin:
            grown.sync()
            return grown
        return None

    def stamp(self):
        return (*self.layout(), self.width, self.margin, self.ed.inside, self.scroll()[1] // BUCKET)

    def layout(self):
        """Where the text stands, whatever it is scrolled to."""
        ed, grown = self.ed, self.grown()
        return (ed.doc.version, ed.rows.stamp, self.height, ed.gutter, ed.cw, ed.lh,
                grown.stamp if grown is not None else -1)

    def scroll(self):
        pane = self.ed.pane
        return self.ed.scroll_x, pane.scroll_offset[1] if pane is not None else 0.

    def reach(self):
        return max(self.ed.rows.count * self.ed.lh - self.height, 0.)

    def scroll_to(self, y):
        if self.ed.pane is not None:
            self.ed.pane.scroll_offset = (0., float(int(y)))
            self.cache.wake(self.node)

    def place(self, low, high):
        """(rectangle, exact) of the text `low .. high`: its first line, from where it starts to where it or
        the line ends. A line inside a fold is found at the fold's row, and is not exact."""
        ed, doc = self.ed, self.ed.doc
        line, column = doc.place(min(low, doc.size))
        last, end = doc.place(min(high, doc.size))
        row = ed.rows.row(line)
        if ed.rows.hidden(line):
            return (ed.gutter, row * ed.lh, ed.cw * 4., ed.lh), False
        if last != line:
            end = len(doc.line(line))
        x = ed.x(line, column)
        return (x, row * ed.lh, max(ed.x(line, end) - x, ed.cw), ed.lh), True

    def walk(self, branch, first, last, found):
        """Every entry of `branch` whose text is on lines `first .. last` of the reading, with the entries inside it."""
        tree = branch.tree
        native, node = tree.source.native, branch.entry()
        if node < 0:
            return
        count = native.tree_count(node)
        low, high = 0, count
        while low < high:
            # The first entry that ends on or after `first`: the entries stand in text order.
            middle = (low + high) // 2
            keys = native.tree_keys(node, middle, 1)
            entry = native.tree_find(node, keys[0]) if keys else None
            span = native.tree_span(entry[0]) if entry is not None else None
            if span is None or span[2] < first:
                low = middle + 1
            else:
                high = middle
        for key in native.tree_keys(node, low, count - low):
            item = native.tree_item(node, key)
            span = native.tree_span(item[0]) if item is not None else None
            if span is None:
                continue
            if span[0] > last:
                break
            where = tree.where(branch.path, key, item[0])
            if where is not None:
                found.append((Address(branch, key), where))
            if item[1] < LEAF and item[1] != TUPLE:
                kid = branch.kids.get(key)
                if kid is None:
                    kid = branch.kids[key] = Branch(tree, branch, key)
                self.walk(kid, first, last, found)

    def read(self):
        """[(Address, rectangle, low, high)] of the values on the lines in view and `MARGIN` around."""
        stamp = self.stamp()
        if stamp == self.key:
            return self.held
        self.key, self.held = stamp, []
        ed, grown = self.ed, self.grown()
        rows = ed.rows
        if grown is None or grown.shape is None or not rows.count:
            return self.held
        top = self.scroll()[1] // BUCKET * BUCKET
        first = rows.line(min(max(int((top - self.margin) // ed.lh), 0), rows.count - 1))
        last = rows.line(min(max(int((top + BUCKET + self.height + self.margin) // ed.lh), 0), rows.count - 1))
        found = []
        self.walk(grown.top, first, last, found)
        for address, (low, high) in found:
            rect, exact = self.place(low, high)
            if exact:
                self.held.append((address, rect, low, high))
        return self.held

    def visible(self, margin):
        if margin != self.margin:
            self.margin, self.key = margin, None
        return [(address, rect) for address, rect, _, _ in self.read()]

    def locate(self, address):
        ed, subject, key = self.ed, address.subject, address.key
        if key.__class__ is Lines:
            if subject is not ed.source:
                return None
            rows, lines = ed.rows, ed.doc.lines
            top = rows.row(min(key.first, lines - 1)) * ed.lh if key.first < lines else rows.count * ed.lh
            bottom = rows.row(key.stop) * ed.lh if key.stop < lines else rows.count * ed.lh
            return (ed.gutter, top, max(self.width - ed.gutter, 1.), max(bottom - top, 0.)), True
        if subject.__class__ is not Branch or subject.tree.source is not ed.source or self.grown() is None:
            return None
        node = subject.entry()
        found = subject.tree.source.native.tree_find(node, key) if node >= 0 else None
        where = subject.tree.where(subject.path, key, found[0]) if found is not None else None
        return self.place(*where) if where is not None else None

    def focus(self):
        """The innermost value the caret is in."""
        if not self.ed.focused:
            return None
        caret, best = self.ed.doc.caret, None
        for address, _, low, high in self.read():
            if low <= caret <= high and (best is None or high - low < best[1]):
                best = address, high - low
        return best[0] if best is not None else None


@corresponds(_SourceMapping, _SourceMapping)
def changed(a, b):
    """The changed lines of two linked texts, as pairs of line ranges: an added or removed run has an empty
    range on the other side, where it would stand. The same list while neither text moved."""
    a, b = getattr(a, 'file', a), getattr(b, 'file', b)
    versions = (a.head, b.head)
    # Kept on `b`, by the text it was compared with: the pairs name both, so `b` holds `a` and nothing
    # here holds `b`. Two texts their app let go of are gone.
    held = b.__dict__.get('compared')
    if held is None:
        held = b.compared = {}
    found = held.get(id(a))
    if found is not None and found[0] == versions and found[1] is a:
        return found[2]
    pairs = []
    if max(a.native.lines, b.native.lines) <= LARGEST:
        old, new = a.text.split('\n'), b.text.split('\n')
        for tag, low, high, first, stop in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
            if tag != 'equal':
                pairs.append((Address(a, Lines(low, high)), Address(b, Lines(first, stop)), KINDS[tag]))
    held[id(a)] = (versions, a, pairs)
    EPOCH[0] += 1
    return pairs
