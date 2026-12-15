"""`draw_collection`: a dict as rows of key and value, each value drawn by its default view.

    changed, settings = draw_collection(settings, name='settings', width=420, height=600)

It draws every value that is read by keys: a dict and whatever looks like one, a list, a tuple, a
dataclass, a `DictConversion`. How a type is read and written is its `Keyed`
(core/rendering/keyed.py: `keys`, `get`, `put`, `count`); this view asks for nothing else, so
another type is drawn here by a `keyed_as` registration, not by a change to this file. "Dict"
below stands for any such value.

A dict among the values is a branch: its row has a chevron, a press on its key (`branch`) opens or
closes it and its entries follow, indented. Every other value is a leaf: the view `default_for`
picks (core/rendering/gui_any.py: by the key's name, the value's shape, its type) in the right
hand column. An edit is written into the dict it came from (`Keyed.put`), so the dicts keep their
identity, and the view returns `(True, input_value)`. The values of a dict that cannot be written
(a mapping proxy, a frozen dataclass) are read only. Plain tuples rebuild up to the first writable
parent or return as the new top value.
`draw_any(a_dict)` comes here.

The pointer: this view asks about none of its buttons, so a left drag over a key, between the rows
or below them moves the window the dict is in, and a right drag resizes it, as over any content
(docs/WINDOW_COLLISION_COLUMNS.md, "Gestures"). Only the controls take the pointer, each over what
it draws: a branch's chevron and key, and the value views that use it. A view that is added here
must do the same: ask its `event` about a button only for a gesture of its own, and say with
`event.reach` when that is less than its box.

Cost: what is in view, never the size of the dict.
- The open dicts are a tree of `Node`s holding each dict's keys (`list(dict)`, at C speed; the
  `range` of a list, which costs nothing). The
  rows at a scroll position are found by a bisection per level (`Node.entry`); `Rows.window` lists them.
- The body runs for a scroll, a branch that was opened or closed and an edit of one of its values.
  It paints the keys of the rows in view and declares their views; a row that was not touched
  costs one unchanged declaration.
- A dict that changed outside is followed where it is looked at: a changed length, a key in view
  that is gone, another dict under an open branch. A dict whose keys were reordered in place with
  the same length shows the old order until it is passed anew.

The keys, nested boxes and child fields share a row height. Size it from the
open boxes, including the field inside the deepest one. The scroll range and
hit rectangles then use one pitch independent of which rows are on screen.

Levers: the sizes below, `expand=` (levels open by default; opening one costs a pass over its values).
Not here yet: rows of different heights, sets, add / delete / reorder, search, undo of an edit.
"""
from bisect import bisect_left, bisect_right

import meltygui_imgui as imgui

from meltygui.core.conversion.dict_conversion import DictConversion
from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.core_decoration import no_save_exclude
from meltygui.core.rendering.gui_any import default_for, is_default_for
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.keyed import KeyPath, Keyed, keyed
from meltygui.core.styling import style_calls
from meltygui.core.styling.style_structure import HIDDEN, plan
from meltygui.core.styling.style_table import EMPTY
from meltygui.view.common.value_view import PAD, ROW as FIELD, SLATE, box_row, look, row as field

GAP = 2.                         # space above and below a row's value
ROW = FIELD + 2. * GAP           # what `pitch()` is at the UI font (18): a body asks `pitch()`, which follows the font
INDENT = 0.                     # pixels a level is indented by
ARROW = 14.                      # width kept for a branch's chevron
SPLIT = .42                      # the label column's share of the width
NARROW = 90.                     # the label column's least width
BAR = 8.                         # width of the scroll thumb's lane
LABEL = 96                       # characters of a key that are drawn
SEPARATOR = '\x1f'               # between the keys of a row's identity
BACK = (0., 0., 0.)    # the fill behind every collection
EDGE = (.2, .2, .2)    # its outline
LOCKED = {'editable': False}      # what the values of a dict that cannot be written are drawn with
MISSING = object()
FOLD = object()                   # what a row holds that is the header of a branch a style made (`Node.held`)


def pitch(inside=0):
    """Height of a row of a dict drawn at the font in force: the larger of its key's line and
    its value view's (`row()` of value_view.py, the value a view called in the dict), and GAP
    above and below. `inside=1` is a row of a dict called here, as a body that sizes one asks."""
    return max(field(inside), field(inside + 1), field(inside + 2)) + 2. * GAP


def _pitch(deepest):
    # One background per collection and one more for a field or a closed branch.
    # A list of fonts can peak anywhere between the outside and the deepest box.
    return max(box_row(n) for n in range(1, deepest + 3)) + 2 * GAP


def named(name, key):
    """The view identity of the row `key` in the dict whose rows begin with `name`: the keys from the
    top. A str or an int is told by its repr; any other key by its hash too, as two keys of one dict
    may print alike."""
    kind = key.__class__
    if kind is str or kind is int:
        return f'{name}{SEPARATOR}{key!r}'
    return f'{name}{SEPARATOR}{key!r}{SEPARATOR}{hash(key)}'


def _has(get, value, key):
    try:
        get(value, key)
    except Exception:
        return False
    return True


def nests(value, key):
    """Whether `value` under `key` is a branch, drawn as rows of this view: its default view is this one."""
    return default_for(value, key) is draw_collection and keyed(value.__class__) is not None


class Node:
    """One open dict: its keys in order, the open dicts among its values (`open`: entry index to Node)
    and the rows it shows (`rows`, its own row excluded). `order` and `starts` are the open entries
    and the row each one stands at, for `entry`. `path` is its keys from the top, `name` the same as
    the prefix of its rows' view identities. `keyed` is how the dict is read and written.
    `depth` is how many boxes are around its rows: the dicts above it and the branches a style made.

    An entry is a row of its own: a key, in order. Under `style(hide=..., branches=...)`
    (core/styling/style_structure.py) a node whose children the style names has `slots`, and an
    entry is a slot: `(place in keys, the Fold it is in, the slot its run begins at)`, with
    place -1 for a branch's header. A hidden key has no slot, nor has a key of a branch that is
    shut. `ends` is the last slot of each run, `folds` the branches by label, `table` the style
    table in force inside the value (what its own children are laid out and styled by)."""
    __slots__ = ('value', 'keyed', 'keys', 'open', 'order', 'starts', 'rows', 'path', 'name', 'depth', 'deepest', 'parent',
                 'writable', 'table', 'slots', 'ends', 'folds', 'where', 'counts')

    def __init__(self, value, path, name, parent, depth=None, table=EMPTY):
        self.keyed = keyed(value.__class__)
        if self.keyed is None:
            raise TypeError(f'draw_collection cannot read a {value.__class__.__name__} by keys: see keyed_as (core/rendering/keyed.py)')
        self.value, self.keys, self.open = value, self.keyed.keys(value), {}
        self.path, self.name, self.depth = path, name, len(path) if depth is None else depth
        self.table, self.slots, self.ends, self.folds, self.where, self.counts = table, None, None, None, None, None
        self.parent = parent if type(value) is tuple else None
        self.writable = (parent is None or parent.writable) if type(value) is tuple else self.keyed.put is not None

    def put(self, key, value):
        node = self
        while type(node.value) is tuple:
            value = node.value = node.value[:key] + (value,) + node.value[key + 1:]
            if node.parent is None:
                return
            key, node = node.path[-1], node.parent
        node.keyed.put(node.value, key, value)

    def item(self, key):
        """The value under `key`, or MISSING when the key is gone."""
        try:
            return self.keyed.get(self.value, key)
        except (LookupError, AttributeError):
            return MISSING

    def has(self, key):
        """Whether the value has `key` now, for a key that may be none of its kind."""
        try:
            self.keyed.get(self.value, key)
        except Exception:
            return False
        return True

    def span(self):
        """How many entries it has: its keys, or its slots under a structure."""
        return len(self.keys) if self.slots is None else len(self.slots)

    def key(self, index):
        """The key of entry `index`, or FOLD for the header of a branch."""
        if self.slots is None:
            return self.keys[index]
        place = self.slots[index][0]
        return FOLD if place < 0 else self.keys[place]

    def held(self, index):
        """The value of entry `index`: MISSING when its key is gone, FOLD for a header."""
        key = self.key(index)
        return FOLD if key is FOLD else self.item(key)

    def entries(self):
        """(entry index, key) of each child that has a row, in order."""
        if self.slots is None:
            return enumerate(self.keys)
        keys = self.keys
        return [(index, keys[place]) for index, (place, _, _) in enumerate(self.slots) if place >= 0]

    def place(self, key):
        """The entry `key` has, or None: it is hidden, or in a branch that is shut."""
        if self.slots is None:
            return self.keys.index(key)
        if self.where is None:
            self.where = dict(map(reversed, self.entries()))
        return self.where.get(key)

    def row(self, index):
        """The row of entry `index`, counted from this node's first: a bisection."""
        at = bisect_left(self.order, index)
        if not at:
            return index
        last = self.order[at - 1]
        return self.starts[at - 1] + self.open[last].rows + index - last

    def reach(self, index):
        """The row after entry `index` and the rows of its open dict."""
        child = self.open.get(index)
        return self.row(index) + 1 + (child.rows if child is not None else 0)

    def measure(self):
        """Count the rows again, after `open` or the rows of an open entry changed."""
        self.order, self.starts, below = sorted(self.open), [], 0
        self.deepest = self.depth + bool(self.folds)
        for index in self.order:
            self.starts.append(index + below)
            child = self.open[index]
            self.deepest = max(self.deepest, child.deepest)
            below += child.rows
        self.rows = self.span() + below

    def entry(self, row):
        """(entry index, rows of that entry's open dict that come before `row`) for the row `row`
        of this node; -1 rows: `row` is the entry's own."""
        at = bisect_right(self.starts, row) - 1
        if at < 0:
            return row, -1
        index, inside = self.order[at], row - self.starts[at] - 1
        rows = self.open[index].rows
        return (index, inside) if inside < rows else (index + 1 + inside - rows, -1)


class Rows:
    """The rows of one collection: the tree of its open dicts. Made for a dict, a number of levels
    open by default and the paths whose state is flipped; `window` lists rows, `flip` opens and closes.
    `table` is the style table the collection is drawn under: where it holds a structure
    (`style(hide=..., branches=...)`), each node is laid out by it (`lay`), `shut` are the branches
    of it the user closed, as path + (label,), and `notes` says what did not fit as written."""

    def __init__(self, value, expand, flipped, table=EMPTY, shut=()):
        self.value, self.expand, self.flipped = value, expand, set(flipped)
        self.table, self.shut, self.notes = table, set(shut), []
        self.top = self.grow(value, (), '', None, 0, table)

    count = property(lambda self: self.top.rows)

    def grow(self, value, path, name, parent=None, depth=None, table=EMPTY):
        """The node of the open dict `value` at `path`, with the nodes of the dicts open below it."""
        node = Node(value, path, name, parent, depth, table)
        if table.structure is not None:
            self.lay(node, table.structure)
        if len(path) + 1 < self.expand:
            # Its dicts are open by default: every one that was not flipped shut.
            for index, key in node.entries():
                item = node.item(key)
                if item is not MISSING and nests(item, key) and path + (key,) not in self.flipped:
                    node.open[index] = self.below(node, index, key, item)
        else:
            for found in self.flipped:
                if len(found) == len(path) + 1 and found[:-1] == path:
                    key = found[-1]
                    item = node.item(key)
                    index = node.place(key) if item is not MISSING and nests(item, key) else None
                    if index is not None:
                        node.open[index] = self.below(node, index, key, item)
        node.measure()
        return node

    def below(self, node, index, key, item):
        """The node of the open dict `item`, entry `index` of `node` under `key`: one box
        further in, two inside a branch a style made, and under the table in force inside it."""
        table, slots = node.table, node.slots
        depth = node.depth + 1 + (slots is not None and slots[index][1] is not None)
        return self.grow(item, node.path + (key,), named(node.name, key), node, depth,
                         table if table is EMPTY else style_calls.inside_value(table, item, key))

    def lay(self, node, described):
        """Lay the children of `node` out as the structure in force says (style_structure.py:
        `plan`). A node it names no child of stays as it is, an entry a key: for names that
        costs a lookup each, for types a pass over the values."""
        if not described.kinds and not any(map(node.has, described.names)):
            return
        path = node.path
        shut = {found[-1] for found in self.shut if found[:-1] == path}
        slots, ends, folds, notes = plan(described, node.keys, node.item, shut)
        if folds or len(slots) != len(node.keys):
            node.slots, node.ends, node.folds = slots, ends, folds
        self.notes += notes

    def regrow(self, node):
        return self.grow(node.value, node.path, node.name, node.parent, node.depth, node.table)

    def check(self, node):
        """Follow the dicts where they changed under the tree: returns the node to use for `node`."""
        value = node.value
        if node.keyed.count(value) != len(node.keys):
            return self.regrow(node)
        for index, child in list(node.open.items()):
            key = node.key(index)
            item = node.item(key)
            if item is MISSING:
                return self.regrow(node)
            if item is child.value:
                node.open[index] = self.check(child)
            elif nests(item, key):
                node.open[index] = self.below(node, index, key, item)
            else:
                del node.open[index]
        node.measure()
        return node

    def fold(self, node, label):
        """Open or shut the branch `label` that a style made of children of `node`. Returns the
        branches now shut. Every node is made again: a shut branch has no rows, and the entries
        after it are others."""
        self.shut ^= {node.path + (label,)}
        self.notes = []
        self.top = self.grow(self.value, (), '', None, 0, self.table)
        return self.shut

    def hidden(self, node, index, key, value, inner):
        """How many children of the dict `value`, entry `index` of `node`, the structure in force
        inside it hides: its row says how many it shows. Kept per entry while a type names them
        (a pass over the values), a lookup per name otherwise."""
        table = node.table
        if table is EMPTY:
            return 0
        described = style_calls.inside_value(table, value, key).structure
        if described is None or not (described.gone or described.gone_kinds):
            return 0
        if not described.gone_kinds:
            get = inner.get
            return sum(1 for name in described.gone if _has(get, value, name))
        held = inner.count(value)
        counts = node.counts
        if counts is None:
            counts = node.counts = {}
        kept = counts.get(index)
        if kept is None or kept[0] != held or kept[1] is not described:
            of, get = described.of, inner.get
            kept = counts[index] = held, described, sum(1 for name in inner.keys(value) if of(name, get(value, name)) is HIDDEN)
        return kept[2]

    def chain(self, first):
        """[(node, the row of its first entry, entry index)] from the top down to the entry
        that row `first` is: each but the last is an open dict whose rows reach `first`. What
        began above the rows in view is boxed from these: a bisection per level."""
        found, node, base = [], self.top, 0
        while True:
            index, inside = node.entry(first - base)
            if index >= node.span():
                break
            found.append((node, base, index))
            if inside < 0:
                break
            base += node.row(index) + 1
            node = node.open[index]
        return found

    def window(self, first, count):
        """[(row, node, entry index)] of up to `count` rows from row `first`."""
        found = []
        self.walk(self.top, first, first + count, first, found)
        return found

    def walk(self, node, first, stop, row, found):
        index, inside = node.entry(first)
        span, open = node.span(), node.open
        while row < stop and index < span:
            if inside < 0:
                found.append((row, node, index))
                row += 1
            child = open.get(index) if open else None
            if child is not None and row < stop:
                row = self.walk(child, max(inside, 0), stop, row, found)
            index, inside = index + 1, -1
        return row

    def above(self, first):
        """[(row, node)] of the open dicts whose own row is above row `first` and whose rows reach it,
        outermost first: a bisection per level."""
        found, node, base = [], self.top, 0
        while node.open:
            at = bisect_right(node.starts, first - base) - 1
            if at < 0:
                break
            child, row = node.open[node.order[at]], base + node.starts[at]
            if row == first or row + child.rows < first:
                break
            found.append((row, child))
            node, base = child, row + 1
        return found

    def flip(self, row):
        """Open or close the branch at `row`. Returns the paths now flipped, or None when the row is no branch."""
        found = self.window(row, 1)
        if not found:
            return None
        _, node, index = found[0]
        key = node.key(index)
        item = MISSING if key is FOLD else node.item(key)
        if item is MISSING or not nests(item, key):
            return None
        path = node.path + (key,)
        self.flipped ^= {path}
        if index in node.open:
            del node.open[index]
        else:
            node.open[index] = self.below(node, index, key, item)
        self.settle(self.top)
        return self.flipped

    def settle(self, node):
        for child in node.open.values():
            self.settle(child)
        node.measure()


@no_save_exclude('rows')
class Tree(DictConversion):
    """Which branches of one collection are open: `flipped` holds the paths (tuples of keys) whose
    state is not the default one. `folded` holds the branches a style made that the user shut, each
    the path of its parent and its label: a choice of this view, kept apart from the dict and
    from `flipped`, and still there when the style is gone and back. `rows` is the running `Rows`."""

    def __init__(self):
        super().__init__()
        self.flipped = []
        self.folded = []
        self.rows = None


@gui(listen=())
def end(input_value):
    """Nothing: its position is the last row, which gives the collection its scroll range."""


@gui(cursor=mouse_cursor.HAND)
def branch(input_value: bool, height=0.0, event=None):
    """The chevron of a dict's row, over its key. `input_value` is whether the dict is open; a
    press flips it. It is as wide as the chevron and the key, which the collection paints under
    it with the keys of the other rows: beside it the row is the window's to be moved by. The
    chevron is as large as the row makes it (`ROW` high: as drawn here)."""
    pressed = event.left_mouse_down()
    opened = input_value
    if pressed:
        opened = not opened
    draw_list = imgui.get_window_draw_list()
    middle, unit = height * 0.5, height / ROW
    if opened:
        draw_list.add_triangle_filled(0.0, middle - 3.0 * unit, 9.0 * unit, middle - 3.0 * unit, 4.5 * unit, middle + 4.0 * unit, look(SLATE).dim)
    else:
        draw_list.add_triangle_filled(unit, middle - 5.0 * unit, 8.0 * unit, middle, unit, middle + 5.0 * unit, look(SLATE).dim)
    return pressed, opened


def box(draw_list, left, top, right, bottom):
    """The background of one dict: the collection's own, and that of every dict among its rows."""
    draw_list.add_rect_filled(left, top, right, bottom, BACK)
    draw_list.add_rect(left, top, right, bottom, EDGE)


@is_default_for(Keyed)
@gui(scroll=True)
def draw_collection(input_value: object, tree: Tree = None, expand=1, editable=True, width=0.0, height=0.0,
                    scroll_offset=(0.0, 0.0), event=None, cache=None):
    """Draw and edit a dict, or any value that is read by keys (core/rendering/keyed.py). `expand` is
    how many levels are open before the user opens or closes any; `editable=False` shows the values
    read only."""
    # Asked on every run: a scroll then runs this view, which declares the rows that came into sight.
    scrolled = event.scrolled()
    rows = tree.rows
    # The table this run is under: its structure lays the rows out, so another one is other rows.
    around = style_calls.TABLE.get()
    if rows is None or rows.value is not input_value or rows.expand != expand or rows.table is not around:
        rows = tree.rows = Rows(input_value, expand, map(tuple, tree.flipped), around, map(tuple, getattr(tree, 'folded', ())))
    elif not scrolled:
        # No scroll brought this run: the dict may have changed outside.
        rows.top = rows.check(rows.top)
    top = scroll_offset[1]
    table, draw_list = look(SLATE), imgui.get_window_draw_list()
    box(draw_list, 0., 0., width, height)
    split = max(width * SPLIT, NARROW)
    wide = max(width - split - BAR - PAD, 1.)
    # A row, the value in it (a view of its own, at its own font) and a branch's chevron.
    line = _pitch(rows.top.deepest)
    tall = line - 2. * GAP
    arrow = ARROW * line / ROW
    changed = False
    first, count = int(top // line), int(height // line) + 2
    shown = rows.window(first, count)
    items = [node.held(index) for _, node, index in shown]
    if any(item is MISSING for item in items):
        # A key in view is gone: the dict changed outside.
        rows.notes = []
        rows.top = rows.grow(rows.value, (), '', None, 0, rows.table)
        shown = rows.window(first, count)
        items = [node.held(index) for _, node, index in shown]
    # What began above the first row in view and reaches it: the run of a branch a style made, then
    # the dict open among its rows. One whose own row is in view is boxed at that row.
    for node, base, index in rows.chain(first):
        if node.slots is not None:
            _, fold, begins = node.slots[index]
            if fold is not None and base + node.row(begins) < first:
                box(draw_list, node.depth * INDENT, (base + node.row(begins)) * line - top, width,
                    (base + node.reach(node.ends[begins])) * line - top)
        child, row = node.open.get(index), base + node.row(index)
        if child is not None and row < first:
            box(draw_list, (child.depth - 1) * INDENT, row * line - top, width, (row + 1 + child.rows) * line - top)
    at = 0
    while at < len(shown):
        (row, node, index), value = shown[at], items[at]
        at += 1
        if value is MISSING:
            continue
        y, depth = row * line - top, node.depth
        if node.slots is None:
            key = node.keys[index]
        else:
            place, fold, begins = node.slots[index]
            x = PAD + depth * INDENT
            if value is FOLD:
                # The header of a branch a style made: the chevron of a dict's row, over a label
                # that is no key. Its children follow as the rows they were, a box further in.
                label = fold.label[:LABEL]
                size = imgui.core._box_text(label, depth + 2)
                text_y = (line - size.y) * .5
                wide_key = min(arrow + size.x + PAD, max(split - PAD - x, 1.))
                flipped, _ = branch(fold.open, key=f'{node.name}{SEPARATOR}{SEPARATOR}{fold.label}', left=x, top=row * line,
                                    width=wide_key, height=line)
                if flipped:
                    # The rows above this one are as they were: the same header is at `at - 1` of the rows read again.
                    tree.folded = sorted(rows.fold(node, fold.label), key=repr)
                    if _pitch(rows.top.deepest) != line:
                        cache.wake_next(cache.current)
                    shown = rows.window(first, count)
                    items = [node.held(index) for _, node, index in shown]
                    _, node, index = shown[at - 1]
                    fold = node.slots[index][1]
                box(draw_list, depth * INDENT, y, width, y + (node.reach(node.ends[index]) - node.row(index)) * line)
                draw_list.push_clip_rect(0., y, x + wide_key, y + line, True)
                draw_list.add_text(x + arrow, y + text_y, table.text, label)
                draw_list.pop_clip_rect()
                # To say more of a branch in its row (or less), change this text.
                apart = '' if fold.split is None else f', split by {str(fold.split)[:LABEL]}'
                draw_list.add_text(split + PAD, y + text_y, table.dim, f'{fold.holds} item{"s" * (fold.holds != 1)}{apart}')
                continue
            if fold is not None:
                if begins == index:
                    # A later run of a branch whose header is further up: rows that are no part of it stand between.
                    box(draw_list, depth * INDENT, y, width, y + (node.reach(node.ends[index]) - node.row(index)) * line)
                depth += 1
            key = node.keys[place]
        view = default_for(value, key)
        inner = keyed(value.__class__) if view is draw_collection else None
        label, name = str(key)[:LABEL], named(node.name, key)
        x = PAD + depth * INDENT
        if inner is not None:
            # A branch: its chevron is a view over its key that a press flips, no wider than they are.
            size = imgui.core._box_text(label, depth + 2)
            text_y = (line - size.y) * .5
            wide_key = min(arrow + size.x + PAD, max(split - PAD - x, 1.))
            flipped, _ = branch(index in node.open, key=name, left=x, top=row * line, width=wide_key, height=line)
            if flipped:
                # A flip moves only the rows below this one: they are read again, and this same
                # run declares them where they are now.
                rows.flip(row)
                if _pitch(rows.top.deepest) != line:
                    cache.wake_next(cache.current)
                tree.flipped = sorted(rows.flipped, key=repr)
                shown = rows.window(first, count)
                items = [node.held(index) for _, node, index in shown]
            # Its box, around its own row and its open rows, which are painted after it. To inset
            # the boxes, change the left and right here and in the loop above.
            below = node.open[index].rows if index in node.open else 0
            box(draw_list, depth * INDENT, y, width, y + (1 + below) * line)
            draw_list.push_clip_rect(0., y, x + wide_key, y + line, True)
            draw_list.add_text(x + arrow, y + text_y, table.text, label)
            draw_list.pop_clip_rect()
            # (What a style hides of it is not counted: the row says what opening it shows.)
            held = inner.count(value) - rows.hidden(node, index, key, value, inner)
            draw_list.add_text(split + PAD, y + text_y, table.dim, f'{held} item{"s" * (held != 1)}')
            continue
        # A leaf's key, painted here in view coordinates: the body runs for every scroll.
        text_y = (line - imgui.core._box_text('', depth + 1).y) * .5
        draw_list.push_clip_rect(0., y, split - PAD, y + line, True)
        draw_list.add_text(x + arrow, y + text_y, table.text, label)
        draw_list.pop_clip_rect()
        # (The identity as it always was, with the keys that lead to the value: keyed.py, KeyPath.)
        edited, value = view(value, key=KeyPath(name, node.path + (key,)), left=split, top=row * line + GAP, width=wide, height=tall,
                             **({} if editable and node.writable else LOCKED))
        if edited and editable and node.writable:
            node.put(key, value)
            changed = True
    end(None, name='end', left=0., top=max(rows.count - 1, 0) * line, width=1., height=line)
    reach = rows.count * line - height
    if reach > 0:
        # The scroll thumb: where the rows in view are among all of them.
        size = max(height * height / (reach + height), 24.)
        at = (height - size) * min(top / reach, 1.)
        draw_list.add_rect_filled(width - BAR + 2, at, width - 2, at + size, table.outline, 3.)
    rows.value = rows.top.value
    return changed, rows.value


# Its rows are the children a structure names: the calls of its body are its own parts (style_calls.py: `owns`).
style_calls.owns(draw_collection)
