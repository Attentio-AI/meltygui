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

F11 trial: a style holds branches open or shut (`style(expanded=True)`, `False`): around the
collection for all of them, or by a row of its table for a dict among the values
(`style(inside={'Focus': style(expanded=False)})`). A held branch keeps its key, its place and its
chevron, drawn dim, and is no control: a press there moves the window as beside it. `Tree.flipped`
(what the user chose) is neither read for it nor written, so it is as it was when the style goes.
Levers: INHERIT (whether a held dict holds the dicts inside it), `Rows.lock`.

Levers: the sizes below, `expand=` (levels open by default; opening one costs a pass over its values).
Not here yet: rows of different heights, sets, add / delete / reorder, search, undo of an edit.
"""
import weakref
from bisect import bisect_right

import meltygui_imgui as imgui

from meltygui.core.conversion.dict_conversion import DictConversion
from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.core_decoration import no_save_exclude
from meltygui.core.rendering.gui_any import default_for, is_default_for
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.keyed import KeyPath, Keyed, keyed
from meltygui.core.styling import relative_style, style_calls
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
INHERIT = True                    # a dict a style holds open or shut holds the dicts inside it the same way
HOLDS = weakref.WeakKeyDictionary()     # table -> whether a row of it may hold a branch (`holds`)


def holds(table):
    """Whether a row of the table in force may hold a branch: it gives `expanded`, or a table inside."""
    found = HOLDS.get(table)
    if found is None:
        found = HOLDS[table] = any(row.style.expanded is not None or row.style.inside is not None for row, _ in table.rows)
    return found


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


def nests(value, key):
    """Whether `value` under `key` is a branch, drawn as rows of this view: its default view is this one."""
    return default_for(value, key) is draw_collection and keyed(value.__class__) is not None


class Node:
    """One open dict: its keys in order, the open dicts among its values (`open`: entry index to Node)
    and the rows it shows (`rows`, its own row excluded). `order` and `starts` are the open entries
    and the row each one stands at, for `entry`. `path` is its keys from the top, `name` the same as
    the prefix of its rows' view identities. `keyed` is how the dict is read and written.
    Under a style that holds branches (`Rows.force`): `locks` is the entries it holds (entry index to
    True open or False shut), `held` what holds the dicts inside this one and `table` the table there."""
    __slots__ = ('value', 'keyed', 'keys', 'open', 'order', 'starts', 'rows', 'path', 'name', 'depth', 'deepest', 'parent', 'writable',
                 'locks', 'held', 'table')

    def __init__(self, value, path, name, parent):
        self.keyed = keyed(value.__class__)
        if self.keyed is None:
            raise TypeError(f'draw_collection cannot read a {value.__class__.__name__} by keys: see keyed_as (core/rendering/keyed.py)')
        self.value, self.keys, self.open = value, self.keyed.keys(value), {}
        self.path, self.name, self.depth = path, name, len(path)
        self.locks = self.held = self.table = None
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

    def measure(self):
        """Count the rows again, after `open` or the rows of an open entry changed."""
        self.order, self.starts, below = sorted(self.open), [], 0
        self.deepest = self.depth
        for index in self.order:
            self.starts.append(index + below)
            child = self.open[index]
            self.deepest = max(self.deepest, child.deepest)
            below += child.rows
        self.rows = len(self.keys) + below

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
    `force` is None, or (what a style around the collection holds every branch at, the table in force
    there): then each dict is asked what holds it (`lock`), and `flipped` only decides the rest."""

    def __init__(self, value, expand, flipped, force=None):
        self.value, self.expand, self.flipped, self.force = value, expand, set(flipped), force
        self.top = self.grow(value, (), '', None, *(force or (None, None)))

    count = property(lambda self: self.top.rows)

    def lock(self, node, key, item):
        """The dict `item` under `key` of `node`: (what holds it, True open, False shut or None;
        what holds the dicts inside it; the table in force inside it)."""
        held, table = node.held, node.table
        if table is EMPTY:
            return held, held, table
        block, table = style_calls.inside(table, item, key)
        lock = held if block is None or block.expanded is None else block.expanded
        return lock, lock if INHERIT else held, table

    def grow(self, value, path, name, parent=None, held=None, table=None):
        """The node of the open dict `value` at `path`, with the nodes of the dicts open below it."""
        node = Node(value, path, name, parent)
        if self.force is not None:
            # A style may hold any dict among the values: each is asked (a pass over the values, as `expand` costs).
            node.held, node.table, locks = held, table, {}
            for index, key in enumerate(node.keys):
                item = node.item(key)
                if item is MISSING or not nests(item, key):
                    continue
                lock, inner, inside = self.lock(node, key, item)
                child = path + (key,)
                if lock is not None:
                    locks[index] = lock
                if (len(child) < self.expand) != (child in self.flipped) if lock is None else lock:
                    node.open[index] = self.grow(item, child, named(name, key), node, inner, inside)
            node.locks = locks or None
        elif len(path) + 1 < self.expand:
            # Its dicts are open by default: every one that was not flipped shut.
            for index, key in enumerate(node.keys):
                item = node.item(key)
                if item is not MISSING and nests(item, key) and path + (key,) not in self.flipped:
                    node.open[index] = self.grow(item, path + (key,), named(name, key), node)
        else:
            for found in self.flipped:
                if len(found) == len(path) + 1 and found[:-1] == path:
                    key = found[-1]
                    item = node.item(key)
                    if item is not MISSING and nests(item, key):
                        node.open[node.keys.index(key)] = self.grow(item, found, named(name, key), node)
        node.measure()
        return node

    def again(self, node):
        """`node` grown anew where its dict changed outside, under what held it."""
        return self.grow(node.value, node.path, node.name, node.parent, node.held, node.table)

    def check(self, node):
        """Follow the dicts where they changed under the tree: returns the node to use for `node`."""
        value = node.value
        if node.keyed.count(value) != len(node.keys):
            return self.again(node)
        for index, child in list(node.open.items()):
            key = node.keys[index]
            item = node.item(key)
            if item is MISSING:
                return self.again(node)
            if item is child.value:
                node.open[index] = self.check(child)
            elif nests(item, key):
                node.open[index] = self.grow(item, child.path, child.name, node, child.held, child.table)
            else:
                del node.open[index]
        node.measure()
        return node

    def window(self, first, count):
        """[(row, node, entry index)] of up to `count` rows from row `first`."""
        found = []
        self.walk(self.top, first, first + count, first, found)
        return found

    def walk(self, node, first, stop, row, found):
        index, inside = node.entry(first)
        keys, open = node.keys, node.open
        while row < stop and index < len(keys):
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
        key = node.keys[index]
        item = node.item(key)
        if item is MISSING or not nests(item, key) or (node.locks and index in node.locks):
            return None     # (a branch a style holds is not the user's to flip)
        path = node.path + (key,)
        self.flipped ^= {path}
        if index in node.open:
            del node.open[index]
        elif self.force is None:
            node.open[index] = self.grow(item, path, named(node.name, key), node)
        else:
            _, inner, inside = self.lock(node, key, item)
            node.open[index] = self.grow(item, path, named(node.name, key), node, inner, inside)
        self.settle(self.top)
        return self.flipped

    def settle(self, node):
        for child in node.open.values():
            self.settle(child)
        node.measure()


@no_save_exclude('rows')
class Tree(DictConversion):
    """Which branches of one collection are open: `flipped` holds the paths (tuples of keys) whose
    state is not the default one. `rows` is the running `Rows`, made from the dict."""

    def __init__(self):
        super().__init__()
        self.flipped = []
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
    chevron(imgui.get_window_draw_list(), 0.0, 0.0, height, opened, look(SLATE).dim)
    return pressed, opened


def chevron(draw_list, x, y, height, opened, colour):
    """A branch's chevron at (x, y) in a row `height` high: down when open, right when shut."""
    middle, unit = y + height * 0.5, height / ROW
    if opened:
        draw_list.add_triangle_filled(x, middle - 3.0 * unit, x + 9.0 * unit, middle - 3.0 * unit, x + 4.5 * unit, middle + 4.0 * unit, colour)
    else:
        draw_list.add_triangle_filled(x + unit, middle - 5.0 * unit, x + 8.0 * unit, middle, x + unit, middle + 5.0 * unit, colour)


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
    # What a style holds the branches at: around the collection, or by the table in force here.
    held, inside = relative_style.HELD[0], style_calls.TABLE.get()
    force = (held, inside) if held is not None or (inside is not EMPTY and holds(inside)) else None
    if rows is None or rows.value is not input_value or rows.expand != expand or rows.force != force:
        rows = tree.rows = Rows(input_value, expand, map(tuple, tree.flipped), force)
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
    items = [node.item(node.keys[index]) for _, node, index in shown]
    if any(item is MISSING for item in items):
        # A key in view is gone: the dict changed outside.
        rows.top = rows.grow(rows.value, (), '')
        shown = rows.window(first, count)
        items = [node.item(node.keys[index]) for _, node, index in shown]
    # The dicts that began above the first row in view; one whose row is in view is boxed at that row.
    for row, node in rows.above(first):
        box(draw_list, (node.depth - 1) * INDENT, row * line - top, width, (row + 1 + node.rows) * line - top)
    at = 0
    while at < len(shown):
        (row, node, index), value = shown[at], items[at]
        at += 1
        if value is MISSING:
            continue
        key = node.keys[index]
        view = default_for(value, key)
        inner = keyed(value.__class__) if view is draw_collection else None
        label, name = str(key)[:LABEL], named(node.name, key)
        y, x = row * line - top, PAD + node.depth * INDENT
        if inner is not None:
            # A branch: its chevron is a view over its key that a press flips, no wider than they are.
            size = imgui.core._box_text(label, node.depth + 2)
            text_y = (line - size.y) * .5
            wide_key = min(arrow + size.x + PAD, max(split - PAD - x, 1.))
            lock = node.locks.get(index) if node.locks else None
            if lock is not None:
                flipped = False     # held by a style: no view over its key, and its chevron is painted below
            else:
                flipped, _ = branch(index in node.open, key=name, left=x, top=row * line, width=wide_key, height=line)
            if flipped:
                # A flip moves only the rows below this one: they are read again, and this same
                # run declares them where they are now.
                rows.flip(row)
                if _pitch(rows.top.deepest) != line:
                    cache.wake_next(cache.current)
                tree.flipped = sorted(rows.flipped, key=repr)
                shown = rows.window(first, count)
                items = [node.item(node.keys[index]) for _, node, index in shown]
            # Its box, around its own row and its open rows, which are painted after it. To inset
            # the boxes, change the left and right here and in the loop above.
            below = node.open[index].rows if index in node.open else 0
            box(draw_list, node.depth * INDENT, y, width, y + (1 + below) * line)
            if lock is not None:
                # The same chevron in the same place, as what is read only is drawn (`dim`).
                chevron(draw_list, x, y, line, lock, table.dim)
            draw_list.push_clip_rect(0., y, x + wide_key, y + line, True)
            draw_list.add_text(x + arrow, y + text_y, table.text if lock is None else table.dim, label)
            draw_list.pop_clip_rect()
            held = inner.count(value)
            draw_list.add_text(split + PAD, y + text_y, table.dim, f'{held} item{"s" * (held != 1)}')
            continue
        # A leaf's key, painted here in view coordinates: the body runs for every scroll.
        text_y = (line - imgui.core._box_text('', node.depth + 1).y) * .5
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
