"""`draw_collection`: a dict as rows of key and value, each value drawn by its default view.

    changed, settings = draw_collection(settings, name='settings', width=420, height=600)

It draws every value that is read by keys: a dict and whatever looks like one, a list, a tuple, a
dataclass, a `DictConversion`. Register a type's ordinary collection operations with
`keyed_as` (core/rendering/keyed.py). Inspect bindings also describe which fields can
change, their local overrides and the inputs available for an inverse edit. "Dict"
below stands for any such collection.

A dict among the values is a branch: its row has a chevron, a press on its key (`branch`) opens or
closes it and its entries follow, indented. Every other value is a leaf: the view `default_for`
picks (core/rendering/gui_any.py: by the key's name, the value's shape, its type) in the right
hand column. Keyed edits stop at the first in-place writer or return the new root to the caller.
Inspect sends edits to each binding's owner.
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

Rows start at the pitch of the deepest open box. Only editors that exceed it
need a measurement. Keep those offsets for scrolling past a tall editor.

Levers: the sizes below, `expand=` (levels open by default; opening one costs a pass over its values).
Not here yet: sets, add / delete / reorder, search, undo of an edit.
"""
from bisect import bisect_left, bisect_right
from itertools import accumulate

import meltygui_imgui as imgui

from meltygui.core.conversion.dict_conversion import DictConversion
from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.core_decoration import no_save_exclude
from meltygui.core.rendering.gui_any import default_for, is_default_for
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.gui_size import FILL_FROM
from meltygui.core.rendering.keyed import Branch, Keyed, KeyPath, LiveKeys, keyed
from meltygui.core.styling.relative_style import (
    NO_SIDES,
    collection_context,
    perimeter,
    select,
)
from meltygui.model.inspect_stack_model import Group
from meltygui.model.inspect_state_model import _Children, display, usage_label
from meltygui.model.source_binding_model import Bindings
from meltygui.view.common.class_view import draw_class, fields
from meltygui.view.common.function_locals_view import coded, draw_function_locals
from meltygui.view.common.value_view import PAD, box_row
from meltygui.view.common.value_view import ROW as FIELD
from meltygui.view.common.value_view import row as field

GAP = 2.                         # space above and below a row's value
ROW = FIELD + 2. * GAP           # what `pitch()` is at the UI font (18): a body asks `pitch()`, which follows the font
ARROW = 14.                      # width kept for a branch's chevron
SPLIT = .42                      # the label column's share of the width
NARROW = 90.                     # the label column's least width
BAR = 8.                         # width of the scroll thumb's lane
LABEL = 96                       # characters of a key that are drawn
SEPARATOR = '\x1f'               # between the keys of a row's identity
LOCKED = {'editable': False}      # what the values of a dict that cannot be written are drawn with
MISSING = object()


def pitch(inside=0):
    """Height of a row of a dict drawn at the font in force: the larger of its key's line and
    its value view's (`row()` of value_view.py, the value a view called in the dict), and GAP
    above and below. `inside=1` is a row of a dict called here, as a body that sizes one asks."""
    return max(field(inside), field(inside + 1), field(inside + 2)) + 2. * GAP


def _pitch(deepest):
    # One background per collection and one more for a field or a closed branch.
    # A list of fonts can peak anywhere between the outside and the deepest box.
    return max(box_row(n) for n in range(1, deepest + 3)) + 2 * GAP


def _row_key(key):
    # Python salts text hashes at launch. Preserve the hashes of already stable keys.
    if type(key) is str:
        return int.from_bytes(key.encode('utf-8', 'surrogatepass'), 'big')
    if type(key) is bytes:
        return int.from_bytes(key, 'big')
    if type(key) is tuple:
        return tuple(map(_row_key, key))
    return key


def named(name, key):
    """Keep the path readable and distinguish keys with identical representations."""
    if type(key) in (str, int):
        return f'{name}{SEPARATOR}{key!r}'
    identity = _row_key(key) if type(key) is tuple else key
    return f'{name}{SEPARATOR}{key!r}{SEPARATOR}{hash(identity)}'


def branch_keys(value, view):
    if view is draw_collection:
        return keyed(value.__class__)
    if view is draw_class:
        return fields(value)
    if view is draw_function_locals:
        return coded(value)
    return None


class Node(Branch):
    """One open dict: its keys in order, the open dicts among its values (`open`: entry index to Node)
    and the rows it shows (`rows`, its own row excluded). `order` and `starts` are the open entries
    and the row each one stands at, for `entry`. `path` is the keys from the top, `name` the same as
    the prefix of its rows' view identities."""
    __slots__ = ('context', 'deepest', 'depth', 'inherited', 'keys', 'live', 'name', 'open', 'order', 'path', 'rows', 'starts')

    def __init__(self, value, path, name, parent, context):
        self.context = context
        access = fields(value) if isinstance(value, type) else coded(value) or keyed(value.__class__)
        if access is None:
            raise TypeError(f'draw_collection cannot read a {value.__class__.__name__} by keys: see keyed_as (core/rendering/keyed.py)')
        self.keys, self.open = access.keys(value), {}
        self.live = (self.keys,) if isinstance(self.keys, LiveKeys) else ()
        self.path, self.name, self.depth = path, name, len(path)
        key = path[-1] if path else None
        replaces = access.replace is not None
        self.inherited = parent._base_item(key) if parent and (replaces or type(value) in (dict, list)) else None
        super().__init__(value, access, parent if replaces or self.inherited is not None else None, key)

    def resolve(self, value, key):
        view = default_for(value, key)
        selection = select(self.context, view, value, key) if self.context is not None else None
        drawn = selection[1] if selection and selection[1] is not None else view
        return view, drawn, selection

    def _base_item(self, key):
        """The same path in the base class, even under a partially edited override."""
        if isinstance(self.value, type):
            return next((vars(base)[key] for base in self.value.__mro__[1:] if key in vars(base)), None)
        if type(self.inherited) is type(self.value):
            try:
                return self.access.get(self.inherited, key)
            except (AttributeError, LookupError):
                pass
        return None

    def _editable(self, key, path=()):
        if isinstance(self.value, (Bindings, _Children)):
            return self.value._editable(key, path)
        return super()._editable(key, path)

    def put(self, key, value):
        # Detach only the shared containers on an inherited field's edited path.
        detach = self.value is self.inherited and self.access.put is not None
        self._edit(self.value.copy() if detach else self.value, key, value)

    __setitem__ = put

    def saved_index(self, key):
        # range.index scans the whole sequence for a non-integer.
        if isinstance(self.keys, range) and type(key) is not int:
            return None
        try:
            return self.keys.index(key)
        except ValueError:
            return None

    def item(self, key):
        """The value under `key`, or MISSING when the key is gone."""
        try:
            if isinstance(self.value, Bindings):
                return display(self.value, key)
            return self.access.get(self.value, key)
        except (LookupError, AttributeError):
            return MISSING

    def measure(self):
        """Count the rows again, after `open` or the rows of an open entry changed."""
        self.order, self.starts, below = sorted(self.open), [], 0
        self.deepest = self.depth
        # One reading covers all branches below a live root. A plain dict can hold several.
        live = isinstance(self.keys, LiveKeys)
        if not live:
            self.live = ()
        for index in self.order:
            self.starts.append(index + below)
            child = self.open[index]
            self.deepest = max(self.deepest, child.deepest)
            if not live and child.live:
                if not self.live:
                    self.live = []
                self.live.extend(child.live)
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


class Heights:
    """Sparse additions to the common pitch. Offscreen rows need no call or measurement."""

    def __init__(self):
        self.extra = {}
        self.indices, self.sums = [], [0.]
        self.dirty = False

    def before(self, row):
        return self.sums[bisect_left(self.indices, row)]

    def first(self, y, line, count):
        if not self.indices:
            return max(0, int(y // line) + 1)
        return bisect_right(range(count), y, key=lambda row: row * line + self.before(row + 1))

    def set(self, row, extra):
        if extra != self.extra.get(row, 0.):
            if extra:
                self.extra[row] = extra
            else:
                del self.extra[row]
            self.dirty = True

    def measure(self):
        self.indices = sorted(self.extra)
        self.sums = list(accumulate(map(self.extra.get, self.indices), initial=0.))
        self.dirty = False

    def shift(self, row, delta):
        if self.extra and delta:
            self.extra = {at if at <= row else at + delta: h for at, h in self.extra.items()
                          if at <= row or at + delta > row}
            self.measure()


class Rows:
    """The rows of one collection: the tree of its open dicts. Made for a dict, a number of levels
    open by default and the paths whose state is flipped; `window` lists rows, `flip` opens and closes."""

    def __init__(self, value, expand, flipped, context=None):
        self.value, self.expand, self.flipped = value, expand, set(flipped)
        self.heights = Heights()
        self.top = self.grow(value, (), '', context=context)

    count = property(lambda self: self.top.rows)

    def grow(self, value, path, name, parent=None, context=None):
        """The node of the open dict `value` at `path`, with the nodes of the dicts open below it."""
        node = Node(value, path, name, parent, context)
        expanded = value.expanded if isinstance(value, Group) else ()
        all_open = len(path) + 1 < self.expand
        if all_open or expanded:
            for index, key in enumerate(node.keys):
                if (all_open or key in expanded) != (path + (key,) in self.flipped):
                    self.open(node, index)
        elif self.flipped:
            depth, missing = len(path) + 1, set()
            for found in self.flipped:
                if len(found) != depth or found[:-1] != path:
                    continue
                index = node.saved_index(found[-1])
                if index is None:
                    missing.add(found)
                    continue
                self.open(node, index)
            # Live keys may still be loading. Otherwise forget the obsolete subtrees.
            if missing and not isinstance(node.keys, LiveKeys):
                self.flipped = {p for p in self.flipped if p[:depth] not in missing}
        node.measure()
        return node

    def open(self, node, index):
        key = node.keys[index]
        value = node.item(key)
        if value is MISSING:
            return False
        _, drawn, selection = node.resolve(value, key)
        if branch_keys(value, drawn) is None:
            value = node.value.detail(key) if isinstance(node.value, Group) else None
            if value is None:
                node.open.pop(index, None)
                return True
        context = selection[0].body() if selection else None
        child = node.open.get(index)
        if child is not None and child.value is value and child.context is context:
            node.open[index] = self.check(child)
        else:
            node.open[index] = self.grow(value, node.path + (key,), named(node.name, key), node, context)
        return True

    def check(self, node):
        """Follow the dicts where they changed under the tree: returns the node to use for `node`."""
        value = node.value
        if isinstance(node.keys, LiveKeys):
            changed = node.keys.changed()
        else:
            changed = node.access.count(value) != len(node.keys)
        previous = node.rows
        if changed or not all(self.open(node, index) for index in tuple(node.open)):
            node = self.grow(value, node.path, node.name, node.parent, node.context)
        else:
            node.measure()
        if node.rows != previous and self.heights.extra:
            self.heights = Heights()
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
        previous = self.count
        key = node.keys[index]
        if index in node.open:
            del node.open[index]
        else:
            self.open(node, index)
            if index not in node.open:
                return None
        self.flipped ^= {node.path + (key,)}
        self.settle(self.top)
        self.heights.shift(row, self.count - previous)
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
def branch(input_value: bool, label='', height=0.0, event=None):
    """Keep the chevron and label in the same view as their click target."""
    pressed = event.left_mouse_down()
    opened = input_value
    if pressed:
        opened = not opened
    draw_list = imgui.get_window_draw_list()
    middle, unit = height * .5, height / ROW
    arrow = (0.356529796640538, 0.411511726560832, 0.46459053755226, .45)
    if opened:
        draw_list.add_triangle_filled(0., middle - 3 * unit, 9 * unit, middle - 3 * unit, 4.5 * unit, middle + 4 * unit, arrow)
    else:
        draw_list.add_triangle_filled(unit, middle - 5 * unit, 8 * unit, middle, unit, middle + 5 * unit, arrow)
    ink = (0.709852430555556, 0.709852430555556, 0.709852430555556, 1.)
    draw_list.add_text(ARROW * unit, middle - imgui.core._box_text('', 0).y * .5, ink, label)
    return pressed, opened


def box(draw_list, left, top, right, bottom):
    """The background of one dict: the collection's own, and that of every dict among its rows."""
    draw_list.add_rect_filled(left, top, right, bottom, (0.225933159722222, 0.225933159722222, 0.225933159722222))
    draw_list.add_rect(left, top, right, bottom, (.2, .2, .2))


@is_default_for(Keyed)
@gui(scroll=True)
def draw_collection(input_value: object, tree: Tree = None, expand=1, editable=True, width=0.0, height=0.0,
                    scroll_offset=(0.0, 0.0), event=None, cache=None, max_width=None, max_height=None):
    """Draw and edit a dict, or any value that is read by keys (core/rendering/keyed.py). `expand` is
    how many levels are open before the user opens or closes any; `editable=False` shows the values
    read only."""
    return _collection(input_value, tree, expand, editable, width, height, scroll_offset, event, cache,
                       max_width, max_height)


class _Scopes:
    """Keep the open path to the visible row, including ancestors above the viewport."""

    def __init__(self, width, sides):
        self.parents = []
        self.start, self.end, self.sides = 0., width, sides

    def enter(self, node):
        imgui.push_id(node.name)
        self.parents.append((self.start, self.end, self.sides))
        left, _, right, _ = self.sides
        self.start += left
        self.end -= right
        self.sides = perimeter()

    def leave_to(self, depth):
        while len(self.parents) > depth:
            imgui.pop_id()
            self.start, self.end, self.sides = self.parents.pop()


def _collection(input_value, tree, expand, editable, width, height, scroll_offset, event, cache, max_width, max_height):
    # Wrapped axes receive the available space before the panel's limits.
    if max_width is not None:
        width = min(width, max_width)
    if max_height is not None:
        height = min(height, max_height)
    sides = perimeter()
    scopes = None if sides is NO_SIDES else _Scopes(width, sides)
    try:
        return _draw_rows(input_value, tree, expand, editable, width, height, scroll_offset, event, cache, scopes)
    finally:
        if scopes is not None:
            scopes.leave_to(0)


def _draw_rows(input_value, tree, expand, editable, width, height, scroll_offset, event, cache, scopes):
    # Asked on every run: a scroll then runs this view, which declares the rows that came into sight.
    scrolled = event.scrolled()
    rows = tree.rows
    context = collection_context()
    fresh = rows is None or rows.value is not input_value or rows.expand != expand or rows.top.context is not context
    if fresh:
        rows = tree.rows = Rows(input_value, expand, map(tuple, tree.flipped), context)
    elif not scrolled or (rows.top.live and any(keys.updated() for keys in rows.top.live)):
        # Live keys can change under a scroll, including while the first reading arrives.
        rows.top = rows.check(rows.top)
    top = scroll_offset[1]
    ink = (0.338671284468076, 0.518608859055178, 0.680463712195426, 1.)
    dim = (.270788, .368516, .4581, .45)
    draw_list = imgui.get_window_draw_list()
    box(draw_list, 0.77, 0., width, height)
    # An editor pushing the pane keeps all of the width it gained.
    left_growth, _, right_growth, _ = event.growth
    split = max((width - left_growth - right_growth) * SPLIT, NARROW)
    status = dim
    if isinstance(input_value, Bindings) and input_value._dependencies is not None:
        split = max(split, min(width / 2, 2 * NARROW + ARROW))
        status = (.270788, .368516, .4581, .78)
    wide = max(width - split - BAR - PAD, 1.)
    # The label and branch determine a row's minimum height.
    left, above, _, below_row = NO_SIDES if scopes is None else scopes.sides
    column, edge = split, width
    start = near = 0.0
    body = _pitch(rows.top.deepest)
    line = max(1., body + above + below_row)
    tall = body - 2. * GAP
    arrow = ARROW * body / ROW
    changed = False
    heights = rows.heights
    # On opening at a saved offset, include the preceding viewport for as-yet unmeasured editors.
    start_y = top - height if fresh and top > 0 else top
    first = heights.first(start_y - above - body, line, rows.count)
    extra = heights.before(first)
    count = max(0, int((top + height - above - extra) // line) + 2 - first)
    shown = rows.window(first, count)
    items = [node.item(node.keys[index]) for _, node, index in shown]
    if any(item is MISSING for item in items):
        # A key in view is gone: the dict changed outside.
        rows.top = rows.grow(rows.value, (), '', context=context)
        shown = rows.window(first, count)
        items = [node.item(node.keys[index]) for _, node, index in shown]
    save_flips = len(rows.flipped) != len(tree.flipped)
    # The dicts that began above the first row in view; one whose row is in view is boxed at that row.
    for row, node in rows.above(first):
        if scopes is not None:
            scopes.enter(node)
            near, edge = scopes.start, scopes.end
        stop = row + 1 + node.rows
        box(draw_list, near, row * line + heights.before(row) - top, edge, stop * line + heights.before(stop) - top)
    at = 0
    while at < len(shown):
        (row, node, index), value = shown[at], items[at]
        at += 1
        if value is MISSING:
            continue
        row_top = row * line + extra
        y = row_top + above - top
        if y > height + line:
            break
        key = node.keys[index]
        view, drawn, selection = node.resolve(value, key)
        inner = branch_keys(value, drawn)
        group = node.value if isinstance(node.value, Group) else None
        details = group.detail(key) if group is not None and inner is None else None
        label = group.title(key, index in node.open) if group is not None else str(key)[:LABEL]
        name = named(node.name, key)
        if scopes is not None:
            scopes.leave_to(node.depth)
            left, inset, right, _ = scopes.sides
            # Placement adds the current sides. Keep the label and value aligned.
            row_top += above - inset
            start = scopes.start
            near, edge = start + left, scopes.end - right
            split = start + column
            wide = max(edge - near - column - BAR - PAD, 1.)
        x = PAD + start
        if scopes is None and isinstance(input_value, Group):
            split, wide = column, max(width - column - BAR - PAD, 1.)
        usage = usage_label(node.value, key)
        label_right = split + left - PAD
        if usage:
            label_right -= imgui.core._box_text(usage).x + PAD
        if inner is not None or details is not None:
            size = imgui.core._box_text(label, node.depth + 2)
            text_y = (body - size.y) * .5
            if group is not None:
                reserve = 122 if details is not None else 88
                shift = max(0., min(arrow + size.x + 2 * PAD - (label_right - left - x), wide - reserve))
                split += shift
                label_right += shift
                wide -= shift
            wide_key = min(arrow + size.x + PAD, max(label_right - left - x, 1.))
            flipped, _ = branch(index in node.open, label=label, key=name, left=x, top=row_top,
                                width=wide_key, height=body)
            if flipped:
                # A flip moves only the rows below this one: they are read again, and this same
                # run declares them where they are now.
                rows.flip(row)
                if _pitch(rows.top.deepest) != body:
                    cache.wake_next(cache.current)
                save_flips = True
                shown = rows.window(first, count)
                items = [node.item(node.keys[index]) for _, node, index in shown]
            child = node.open.get(index)
            below = child.rows if child is not None else 0
            heights.set(row, 0.)
            stop = row + 1 + below
            box(draw_list, near, y - above, edge, stop * line + heights.before(stop) - top)
            if usage:
                draw_list.add_text(label_right + PAD, y + text_y, status, usage)
            if inner is not None:
                held = inner.count(value)
                caption = value.caption if isinstance(value, Group) else ''
                draw_list.add_text(split + left + PAD, y + text_y, ink if caption else dim,
                                   caption or f'{held} item{"s" * (held != 1)}')
                if scopes is not None and below and at < len(shown):
                    scopes.enter(child)
                continue
        else:
            # A leaf's key, painted here in view coordinates: the body runs for every scroll.
            text_y = (body - imgui.core._box_text('', node.depth + 1).y) * .5
            if usage:
                draw_list.add_text(label_right + PAD, y + text_y, status, usage)
            draw_list.push_clip_rect(0., y, label_right, y + body, True)
            draw_list.add_text(x + left + arrow, y + text_y, ink, label)
            draw_list.pop_clip_rect()
            if group is not None and not usage and (location := group.location(key)):
                hint = label_right - imgui.core._box_text(location).x
                shift = max(0., x + left + arrow + imgui.core._box_text(label).x + 2 * PAD - hint)
                if shift <= wide - 150:
                    split += shift
                    wide -= shift
                    draw_list.add_text(hint + shift, y + text_y, status, location)
        # (The identity as it always was, with the keys that lead to the value: keyed.py, KeyPath.)
        writable = editable and node._editable(key)
        room, via = wide, None
        if isinstance(node.value, Bindings):
            from meltygui.view.common.button_view import draw_button
            fields = node.value
            slot = fields._actions.get(key)
            kind = fields._types.get(key)
            inputs = fields._inputs(key) if writable and fields._host is not None else {}
            if editable and not writable and value is not None:
                size = imgui.core._box_text('Read only').x + 2 * PAD
                if wide > 2 * size:
                    room = wide - size
                    draw_list.add_text(split + left + room + PAD, y + text_y, dim, 'Read only')
            elif len(inputs) > 1 and editable:
                from meltygui.view.common.choice_view import draw_dropdown
                selected = getattr(tree, 'through', {}).get(name)
                result = fields._selection
                if result:
                    selected = result.choice(name, inputs, selected)
                elif selected not in inputs:
                    selected = 'Auto'
                size = min(100., wide * .46)
                room = max(1., wide - size - GAP)
                picked, selected = draw_dropdown(selected, choices=('Auto', *inputs), key=('through', name),
                                                 left=split + wide - size, top=row_top + GAP, width=size, height=tall)
                if picked:
                    if not hasattr(tree, 'through'):
                        tree.through = {}
                    tree.through[name] = result.choice(name, inputs, selected, picked=True) if result else selected
                via = inputs.get(selected)
            elif editable and ((slot is not None and (value is not None or slot.name in slot.owner._overrides()))
                               or (value is None and kind is not None and writable)):
                local = slot is not None and slot.name in slot.owner._overrides()
                action = 'Reset' if local else 'Set' if value is None else 'Local'
                size = min(wide * .42, imgui.core._box_text(action).x + 2 * PAD)
                room = max(1., wide - size - GAP)
                pressed, _ = draw_button(action, key=('local', name), left=split + wide - size,
                                         top=row_top + GAP, width=size, height=tall)
                if pressed:
                    if local:
                        del fields[key]
                    elif slot is None:
                        fields[key] = kind()
                    else:
                        fields._local(key, kind() if value is None else value)
                    changed = True
                    continue
        definition = getattr(drawn, '__gui_definition__', None)
        requested = definition[1].get('height', tall) if definition else tall
        if requested is not None and requested >= FILL_FROM:
            requested = tall
        edited, value = view(value, key=KeyPath(name, node.path + (key,), selection), left=split, top=row_top + GAP,
                             width=room, height=requested, **({} if writable else LOCKED))
        excess = max(0., imgui.get_item_rect_size().y - tall)
        heights.set(row, excess)
        extra += excess
        if details is not None and scopes is not None and below and at < len(shown):
            scopes.enter(child)
        if edited and writable:
            if via is not None:
                node.value._assign(key, value, via)
            else:
                node.put(key, value)
            changed = True
    if scopes is not None:
        scopes.leave_to(0)
    if save_flips:
        tree.flipped = sorted(rows.flipped, key=repr)
    if heights.dirty:
        heights.measure()
        if rows.top.open:
            cache.wake_next(cache.current)  # Repaint enclosing boxes drawn before the editor measured itself.
    last = max(rows.count - 1, 0) * line + heights.sums[-1]
    extent = body + max(0., below_row)
    end(None, name='end', left=0., top=last, width=1., height=extent)
    reach = last + above + extent - height
    if reach > 0:
        # The scroll thumb: where the rows in view are among all of them.
        size = max(height * height / (reach + height), 24.)
        at = (height - size) * min(top / reach, 1.)
        draw_list.add_rect_filled(width - BAR + 2, at, width - 2, at + size, (-.000348, -.000636, -.0009, 1.), 3.)
    rows.value = rows.top.value
    return changed, rows.value
