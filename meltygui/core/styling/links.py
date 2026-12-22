"""Links: what is on screen that belongs together, joined by ribbons. A style says where.

    from meltygui import links, style

    with style(link=links.diff):            # two texts, or two dicts: their changes are joined
        draw_editor(old)
        draw_editor(new)

    with style(link=False):                 # nothing drawn in here is joined to anything
        draw_any(scratch)

With no style at all a part under the pointer (or at a caret) is joined to the other places
that show it (`DEFAULT`): `draw_editor(source)` beside `draw_any(source)` needs nothing.

What is where:
- A thing is `(root, path)`: an object with an identity and the keys that lead to a part of it,
  never an equal value. `rooted(value)` says what a view's value is a part of (`linked_as`
  registers a type: a `Scope` and a `Branch` are parts of their file). A number passed alone has
  no identity: the call says what it is (`passed`: `draw_int(input_value["height"])` shows the
  item "height" of its caller's value, `Links.thing`).
- A view of the graph is a place of its thing: the graph knows its value and where it is. A view
  that paints the parts of its value itself tells where they are with `Places`
  (`cache.links.put(node, Places(...))` in its body: the editor and `draw_collection` do).
- `Relation`: what `style(link=...)` takes. `same` joins the places of one thing, `diff` compares
  the views of its scope pairwise, `none` joins nothing. Call one for a variant: `same(show='always')`.
- `Links`: what one surface keeps. `present` runs after the views are placed, in every frame the
  surface draws, and keeps nothing of where a thing was: the graph is asked where each view is
  now and each `Places` where a part is in it, so a scroll, a divider drag or a resize that runs
  no body moves the ribbons with it. `wiring` is the same by hand: a middle click follows or
  pins a link, a middle drag joins two views; both are kept with the session (`Kept`).

To change what counts as the same thing: `rooted`, `linked_as`, `Links.thing`. What a comparison
finds: `text_hunks`, `key_hunks`. How a ribbon looks: `band`, `Links.paint` and the levers below.
Levers: `PALETTE` (the ribbon colours), `FILL`, `EDGE`, `WASH` (opacity), `STEPS` (curve
segments), `REACH` (how far a ribbon bends), `STRAND`, `STEM`, `WHOLE` (how large places are
joined), `BUDGET`, `DEPTH` (a keyed comparison), `MIDDLE`, `MARKED` (a text comparison), `TRACE`.
Cost: nothing while no link shows and none when no frame is drawn. A pointer move costs one
`graph.hits` and one `at`; each ribbon two `where` and about 2 * STEPS vertices. A view's first
declaration keeps where it was called from; that call's text is parsed once, when a link is
first looked for.
"""
import ast
import difflib
import inspect
import itertools
import linecache
import math
import os
import sys
import time

from meltygui.core.conversion.dict_conversion import DictConversion
from meltygui.core.rendering.keyed import keyed

# Lever: ribbon colours, extended sRGB with headroom above white for an HDR display.
PALETTE = {
    'same': (0.25, 0.66, 1.18),
    'replace': (0.74, 0.50, 1.22),
    'insert': (0.20, 1.05, 0.45),
    'delete': (1.18, 0.26, 0.30),
    'wire': (1.12, 0.78, 0.22),
}
FILL, EDGE, WASH = 0.055, 0.55, 0.035    # opacity of a ribbon, of its edges, of the wash over a joined place
STEPS = 20                              # segments of a ribbon's curve
COMPARED = 2.2                          # how much stronger a comparison's ribbons are than a joined thing's
TIP = 5.                                # size of the arrow where a ribbon leaves for a place out of sight
MARKED = 40                             # lines of one replaced block whose changed characters are marked
WHOLE = 60000.                          # a joined place larger than this (in square pixels) is outlined, not washed
STEM = 22.                              # width of the strand that leaves such a place
STRAND = 96.                            # widest a ribbon is between two places one above the other
REACH = 0.5                             # how far along the gap a ribbon's ends stay level
BUDGET = 4000                           # items a keyed comparison looks at before it stops
DEPTH = 48                              # levels a keyed comparison goes down
MIDDLE = 6000                           # changed lines (after the common ends) a text comparison takes in the frame
# Lever: a file that gets one line for every frame the links were looked at (time, button down, the thing
# under the pointer, ribbons drawn): what shows that a held drag keeps its link and that an idle app draws nothing.
TRACE = os.environ.get('MELTY_LINKS_TRACE')

SCALARS = (int, float, str, bool, bytes, complex, type(None), tuple, frozenset, range)
ROOTS = {}          # type -> root(value): (root, path below it), or None
ABSENT = inspect.Parameter.empty        # what a view is called with when no value is passed
MISSING = object()
FOUND = {}          # type -> its root function, resolved once


class Mark:
    """What a path may begin with that is no key of the value: a range of lines, a gap after an item."""
    __slots__ = ('name',)

    def __init__(self, name):
        self.name = name

    def __repr__(self):
        return self.name.upper()


LINES, AFTER, INSIDE = Mark('lines'), Mark('after'), Mark('inside')


def linked_as(*kinds, root):
    """Values of `kinds` are parts of something else: `root(value)` is `(root, path)`, the object
    they are a part of and the keys that lead to them in it."""
    for kind in kinds:
        ROOTS[kind] = root
    FOUND.clear()


def rooted(value):
    """(root, path) of the thing a value is, or None for a value with no identity of its own:
    a number, a string, a tuple, nothing passed."""
    if value is ABSENT:
        return None
    kind = value.__class__
    found = FOUND.get(kind, MISSING)
    if found is MISSING:
        found = None
        for base in kind.__mro__:
            if base in ROOTS:
                found = ROOTS[base]
                break
        else:
            if kind in SCALARS:
                found = False
        FOUND[kind] = found
    if found is False:
        return None
    if found is None:
        return value, ()
    return found(value)


# --- What a call passes: read off the code --------------------------------------------------------------
# `draw_int(input_value["height"])` passes a number, which has no identity. The call says what it is
# all the same: the item "height" of the value of the view that calls. A view's first declaration
# keeps where it was called from (`Links.site`: the code and the instruction, nothing is read
# there); when a link is first looked for, the call's first argument is read off the source once.

# Frames that are no caller's: meltygui/core/, and the dispatcher a style puts in a view's place (core/runtime/dispatch.py).
FRAMEWORK = (os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + os.sep, '<dispatcher')
PASSED = {}         # (code, instruction) -> (name, keys) or None: `name[key].attribute` as the call's first argument


def chain(expression):
    """(name, keys) of an expression written `name[key].attribute...` with literal keys, else None."""
    keys = []
    while True:
        kind = expression.__class__
        if kind is ast.Name:
            return expression.id, tuple(reversed(keys))
        if kind is ast.Attribute:
            keys.append(expression.attr)
        elif kind is ast.Subscript and expression.slice.__class__ is ast.Constant:
            keys.append(expression.slice.value)
        else:
            return None
        expression = expression.value


def passed(code, instruction):
    """What the call at `instruction` of `code` passes first, as `chain` reads it, or None. Only the
    text of that one call is parsed (the code object says where it stands), once a call site."""
    key = code, instruction
    found = PASSED.get(key, MISSING)
    if found is MISSING:
        found = None
        position = next(itertools.islice(code.co_positions(), instruction // 2, None), None)
        if position is not None and None not in position:
            line, last, column, end = position
            linecache.checkcache(code.co_filename)
            lines = linecache.getlines(code.co_filename)
            if 0 < line <= last <= len(lines):
                # (Columns count bytes of the line as UTF-8.)
                rows = [row.encode() for row in lines[line - 1:last]]
                rows[-1] = rows[-1][:end]
                rows[0] = rows[0][column:]
                try:
                    call = ast.parse(b''.join(rows).decode(), mode='eval').body
                except (SyntaxError, ValueError):
                    call = None
                if call.__class__ is ast.Call and call.args:
                    found = chain(call.args[0])
        PASSED[key] = found
    return found


def reach(value, keys):
    """The item of `value` under `keys`, as a collection reads it (keyed.py) or as attributes; MISSING when there is none."""
    for key in keys:
        read = keyed(value.__class__) if not isinstance(value, type) else None
        try:
            value = read.get(value, key) if read is not None else getattr(value, key)
        except (LookupError, AttributeError, TypeError):
            return MISSING
    return value


# --- What a style takes ---------------------------------------------------------------------------------

VARIANTS = {}


class Relation:
    """What `style(link=...)` takes: which places are joined (`kind`), when (`show`: 'hover' for the
    thing under the pointer, 'always' for all in view) and in which `color` (None: `PALETTE`).
    `whole`: a view that tells nothing of its parts is joined as one piece to the other views of
    its value; without it only parts are joined. `group` tells two comparisons in one body apart.
    Calling one gives the variant with other values, the same object for the same values."""
    __slots__ = ('kind', 'show', 'color', 'group', 'whole', '__weakref__')

    def __init__(self, kind, show, color=None, group=None, whole=True):
        self.kind, self.show, self.color, self.group, self.whole = kind, show, color, group, whole

    def __call__(self, **given):
        values = {'show': self.show, 'color': self.color, 'group': self.group, 'whole': self.whole}
        for name, value in given.items():
            if name not in values:
                raise TypeError(f'links.{self.kind}() takes show, color, group and whole: {name!r} is none of them')
            values[name] = value
        if values['show'] not in ('hover', 'always'):
            raise TypeError(f"links.{self.kind}(show=...) is 'hover' or 'always', not {values['show']!r}")
        if values['color'] is not None:
            values['color'] = tuple(float(part) for part in values['color'])
        values['whole'] = bool(values['whole'])
        key = self.kind, values['show'], values['color'], values['group'], values['whole']
        found = VARIANTS.get(key)
        if found is None:
            found = VARIANTS[key] = Relation(self.kind, **values)
        return found

    def __repr__(self):
        return f'links.{self.kind}(show={self.show!r})'


same = VARIANTS['same', 'hover', None, None, True] = Relation('same', 'hover')
diff = VARIANTS['diff', 'always', None, None, True] = Relation('diff', 'always')
none = VARIANTS['none', 'hover', None, None, True] = Relation('none', 'hover')
# With no style: the parts of a thing are joined under the pointer, whole views are left alone.
DEFAULT = same(whole=False)
NAMED = {'same': same, 'diff': diff, 'none': none, 'hover': same, 'always': same(show='always')}


def linked(value):
    """A `link` as a layer keeps it: a Relation. True is `same`, False `none`, and a preset class
    may spell one as a word ('same', 'always', 'diff', 'none')."""
    if value.__class__ is Relation:
        return value
    if value is True:
        return same
    if value is False:
        return none
    if value.__class__ is str and value in NAMED:
        return NAMED[value]
    raise TypeError(f'style(link=...) takes links.same, links.diff, links.none, True or False, not {value!r}')


# --- What a view tells ----------------------------------------------------------------------------------

class Places:
    """What a view tells of the parts of its value that it paints itself. All coordinates are the
    view's own (its corner is 0, 0) as it is drawn now: read the scroll when asked, keep nothing.

        root, prefix    the thing the view shows (`rooted`): its paths are below `prefix`
        where(path)     (x0, y0, x1, y1, exact) of the part at `path`, or None. Not clipped: a part
                        out of sight is where it would be. `exact` False: a closed branch or a fold
                        stands in for it. A path may begin with a mark: (LINES, first, stop) is a
                        range of lines, (AFTER, *path) the gap below an item, (INSIDE, *path) the
                        gap at the top of a branch
        at(x, y)        the path of the part at a point, or None
        shown()         the paths in sight now (for `show='always'`)
        active()        the path being edited (a caret), or None
        clip            (x0, y0, x1, y1) of where parts are painted, when that is less than the view
        kind            what a comparison is made of: 'text' or 'keys'
        content()       for a comparison: (version, lines) of a text, (version, value) of keys
        reveal(path)    bring a part into sight
    """
    __slots__ = ('root', 'prefix', 'where', 'at', 'shown', 'active', 'clip', 'kind', 'content', 'reveal')

    def __init__(self, root, where, at=None, shown=None, active=None, clip=None, kind=None, content=None,
                 reveal=None, prefix=()):
        self.root, self.prefix, self.where, self.at, self.shown = root, tuple(prefix), where, at, shown
        self.active, self.clip, self.kind, self.content, self.reveal = active, clip, kind, content, reveal


# --- Comparisons ----------------------------------------------------------------------------------------

def text_hunks(old, new):
    """[(what, first, stop, first, stop)] of the lines that differ: 'replace', 'delete' or 'insert'.
    The lines both begin and end with are skipped first, so an edit costs its own lines."""
    head, limit = 0, min(len(old), len(new))
    while head < limit and old[head] == new[head]:
        head += 1
    tail = 0
    while tail < limit - head and old[-1 - tail] == new[-1 - tail]:
        tail += 1
    a, b = old[head:len(old) - tail], new[head:len(new) - tail]
    if not a and not b:
        return []
    if not a or not b or len(a) + len(b) > MIDDLE:
        what = 'insert' if not a else 'delete' if not b else 'replace'
        return [(what, head, head + len(a), head, head + len(b))]
    matcher = difflib.SequenceMatcher(None, a, b, autojunk=False)
    return [(what, head + a0, head + a1, head + b0, head + b1)
            for what, a0, a1, b0, b1 in matcher.get_opcodes() if what != 'equal']


def changed(old, new):
    """(first, end in old, end in new) of the characters two lines differ in: what both begin and end with is left out."""
    low, limit = 0, min(len(old), len(new))
    while low < limit and old[low] == new[low]:
        low += 1
    tail = 0
    while tail < limit - low and old[-1 - tail] == new[-1 - tail]:
        tail += 1
    return low, len(old) - tail, len(new) - tail


def differs(a, b):
    try:
        return bool(a != b)
    except Exception:
        return a is not b


def key_hunks(old, new, path=(), found=None, left=None, above=()):
    """[(what, path in old, path in new)] of the items that differ, by key. An item only one side
    has is joined to the gap where it would stand on the other: (AFTER, *path of the item before
    it) or (INSIDE, *path of the branch). It stops after BUDGET items, DEPTH levels and at a
    value that holds itself."""
    found = [] if found is None else found
    left = [BUDGET] if left is None else left
    pair = id(old), id(new)
    if pair in above or len(above) >= DEPTH:
        return found
    above += (pair,)
    read_old, read_new = keyed(old.__class__), keyed(new.__class__)
    keys_old, keys_new = list(read_old.keys(old)), list(read_new.keys(new))
    in_old, in_new = set(keys_old), set(keys_new)
    before = None
    for key in keys_old:
        if left[0] <= 0:
            break
        left[0] -= 1
        here = path + (key,)
        if key not in in_new:
            found.append(('delete', here, (INSIDE, *path) if before is None else (AFTER, *path, before)))
            continue
        before = key
        try:
            a, b = read_old.get(old, key), read_new.get(new, key)
        except (LookupError, AttributeError):
            continue
        if a is b:
            continue
        if type(a) not in SCALARS and type(b) not in SCALARS and keyed(a.__class__) and keyed(b.__class__):
            key_hunks(a, b, here, found, left, above)
        elif differs(a, b):
            found.append(('replace', here, here))
    before = None
    for key in keys_new:
        if key in in_old:
            before = key
        elif left[0] > 0:
            left[0] -= 1
            found.append(('insert', (INSIDE, *path) if before is None else (AFTER, *path, before), path + (key,)))
    return found


# --- Geometry -------------------------------------------------------------------------------------------

def clamp(rect, clip):
    """`rect` inside `clip`, and which way it is out of sight: (rect, across, down), each -1, 0 or 1."""
    x0, y0, x1, y1 = rect
    left, top, right, bottom = clip
    across = -1 if x1 <= left else 1 if x0 >= right else 0
    down = -1 if y1 <= top else 1 if y0 >= bottom else 0
    return ((min(max(x0, left), right), min(max(y0, top), bottom),
             min(max(x1, left), right), min(max(y1, top), bottom)), across, down)


def bezier(a, b, c, d, steps):
    """Points of the cubic a, b, c, d."""
    found = []
    for at in range(steps + 1):
        t = at / steps
        u = 1. - t
        w0, w1, w2, w3 = u * u * u, 3. * u * u * t, 3. * u * t * t, t * t * t
        found.append((w0 * a[0] + w1 * b[0] + w2 * c[0] + w3 * d[0], w0 * a[1] + w1 * b[1] + w2 * c[1] + w3 * d[1]))
    return found


def narrow(low, high, other_low, other_high, limit=None):
    """The part of the side `low .. high` a ribbon leaves from: no wider than a few times the
    other end (or than `limit`), nearest to it. A wide row above a short literal, and a whole
    view beside another one, are joined by a strand, not a funnel."""
    if limit is None:
        limit = max(3. * (other_high - other_low), 48.)
    if high - low <= limit:
        return low, high
    start = min(max(.5 * (other_low + other_high - limit), low), high - limit)
    return start, start + limit


def band(a, b):
    """The two edges of the ribbon between the rectangles `a` and `b`: (points, points), each from
    `a` to `b`. Side by side it leaves the facing sides, one above the other the facing ends.
    A place larger than WHOLE (a view joined as one piece) is left by a strand `STEM` wide."""
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    whole_a, whole_b = (ax1 - ax0) * (ay1 - ay0) > WHOLE, (bx1 - bx0) * (by1 - by0) > WHOLE
    if ax1 <= bx0 or bx1 <= ax0:
        if ax1 > bx0:
            (ax0, ay0, ax1, ay1), (bx0, by0, bx1, by1), whole_a, whole_b = b, a, whole_b, whole_a
        if whole_a:
            ay0, ay1 = narrow(ay0, ay1, by0, by1, STEM)
        if whole_b:
            by0, by1 = narrow(by0, by1, ay0, ay1, STEM)
        bend = (bx0 - ax1) * REACH
        first = bezier((ax1, ay0), (ax1 + bend, ay0), (bx0 - bend, by0), (bx0, by0), STEPS)
        second = bezier((ax1, ay1), (ax1 + bend, ay1), (bx0 - bend, by1), (bx0, by1), STEPS)
        return first, second
    if ay0 > by0:
        (ax0, ay0, ax1, ay1), (bx0, by0, bx1, by1) = b, a
    # One above the other: a strand, however wide the two places are (it runs over what lies between them).
    ax0, ax1 = narrow(ax0, ax1, bx0, bx1, min(max(3. * (bx1 - bx0), 48.), STRAND))
    bx0, bx1 = narrow(bx0, bx1, ax0, ax1, min(max(3. * (ax1 - ax0), 48.), STRAND))
    bend = (by0 - ay1) * REACH
    first = bezier((ax0, ay1), (ax0, ay1 + bend), (bx0, by0 - bend), (bx0, by0), STEPS)
    second = bezier((ax1, ay1), (ax1, ay1 + bend), (bx1, by0 - bend), (bx1, by0), STEPS)
    return first, second


def FIRST(function):
    """The name of a view's first parameter: what its body calls its value."""
    code = getattr(function, '__code__', None)
    return code.co_varnames[0] if code is not None and code.co_argcount + code.co_kwonlyargcount else None


class Kept(DictConversion):
    """What a middle click and a middle drag left, kept with the app's session:
    `wires` [[view unique, view unique]] and `pins` [[view unique, [key, ...]]]."""

    def __init__(self):
        super().__init__()
        self.wires = []
        self.pins = []


class Links:
    """The links of one surface (a RetainedGui): the `Places` its views told, what the pointer is
    on, the pins and wires made by hand, and the comparisons of the frame before."""

    def __init__(self, owner):
        self.owner = owner
        self.places = {}            # view -> Places
        self.hot = None             # (root, path, view) under the pointer, held while a button is down
        self.held = False           # a button was down in the last frame
        self.pins = []              # [(view unique, path)]: links that stay, toggled by a middle click
        self.wires = []             # [(view unique, view unique)]: views joined by a middle drag
        self.store = None           # the session's `Kept` (False: there is no session), read at the first frame
        self.pull = None            # (the view a middle press was on, where)
        self.compared = {}          # (view, view) -> (versions, hunks, marks)
        self.sites = {}             # view -> (code, instruction, globals) of the call that first declared it
        self.sited = {}             # view -> the keys its call passes below its caller's value, once they were checked
        self.index = None           # id of root -> [view], as of `seen`
        self.parts = set()          # the views among them whose call says they show a part (`thing`)
        self.seen = -1              # Executor.runs the index was made at
        self.drawn = 0              # ribbons in the last frame (for tests and the idle check)

    # --- what views tell ---
    def put(self, node, places):
        """The view `node` (`cache.current` in its body) paints the parts of its value itself."""
        self.places[node] = places
        self.index = None

    def site(self, node):
        """A view is declared for the first time (RetainedGui's wrapper): where the call is written.
        The first frame that is not the framework's: `draw_any(value["key"])` is the caller's call."""
        frame = sys._getframe(2)
        while frame is not None and frame.f_code.co_filename.startswith(FRAMEWORK):
            frame = frame.f_back
        if frame is not None:
            self.sites[node] = frame.f_code, frame.f_lasti, frame.f_globals

    def thing(self, node, value):
        """(root, path, part) of what the view `node` shows, or None. Its value says it when it
        has an identity. Else the call does, where its first argument is written as an item of
        the caller's own value or of a global: `part` is then true, the thing is a part of
        something larger."""
        site = self.sites.get(node)
        found = passed(site[0], site[1]) if site is not None else None
        if found is not None and found[1]:
            name, keys = found
            owner, base, whole = self.owner, None, MISSING
            parent = owner.graph.parent(node)
            record = owner.records.get(parent) if parent else None
            if record is not None and FIRST(record[2]) == name:
                call = owner.invocations.get(parent)
                if call is not None:
                    whole, base = call[0], self.thing(parent, call[0])
            elif name in site[2]:
                whole = site[2][name]
                base = rooted(whole) if whole.__class__ not in SCALARS else None
            if base is not None:
                if node not in self.sited:
                    # Checked once, against the value it was first called with: the call may pass something else under that spelling.
                    item = reach(whole, keys)
                    self.sited[node] = item is not MISSING and (item is value or not differs(item, value))
                if self.sited[node]:
                    return base[0], tuple(base[1]) + keys, True
        found = rooted(value)
        return None if found is None else (found[0], tuple(found[1]), False)

    def retire(self, node):
        self.sites.pop(node, None)
        self.sited.pop(node, None)
        if self.places.pop(node, None) is not None:
            self.index = None
        if self.compared:
            self.compared = {pair: kept for pair, kept in self.compared.items() if node not in pair}

    # --- what is kept between runs ---
    def kept(self):
        """The session's `Kept`, read once: the pins and wires of the last run are this run's."""
        if self.store is None:
            self.store = False
            try:
                from meltygui.core.runtime import app
                if app._state.get('app_id') and app._state.get('booted'):
                    self.store = app.persisted('meltygui.links', Kept)
                    self.wires = [tuple(wire) for wire in self.store.wires]
                    self.pins = [(unique, tuple(path)) for unique, path in self.store.pins]
            except Exception:
                self.store = False
        return self.store

    def keep(self):
        """A pin or a wire changed: the session has it."""
        if self.store:
            self.store.wires = [list(wire) for wire in self.wires]
            self.store.pins = [[unique, list(path)] for unique, path in self.pins
                               if all(part.__class__ in (str, int) for part in path)]

    # --- where things are ---
    def relation(self, node):
        """The Relation in force where `node` was called (its style context): `DEFAULT` with no style."""
        from meltygui.core.styling import relative_style
        found = self.owner.levels.contexts.get(node, relative_style.ROOT).link
        return DEFAULT if found is None else found

    def frame(self, node, origin):
        """(x, y, clip) of a view on the screen: its corner and the rectangle it is seen through."""
        graph = self.owner.graph
        x, y = graph.origin(node)
        left, top, right, bottom = graph.clip_rect(node)
        ox, oy = origin
        return x + ox, y + oy, (left + ox, top + oy, right + ox, bottom + oy)

    def spot(self, node, path, origin):
        """(rect, clip, exact) on the screen of the part `path` of the thing the view `node` shows,
        or None: asked of its Places, else the view itself for an empty path. Under a floating
        window it is out of sight: no ribbon is drawn over the window to what it covers."""
        owner = self.owner
        if node not in owner.records:
            return None
        x, y, clip = self.frame(node, origin)
        places = self.places.get(node)
        if places is None or not path:
            _, _, w, h = owner.graph.rect(node)
            rect, exact = (x, y, x + w, y + h), True
        else:
            try:
                found = places.where(path)
            except Exception:
                found = None
            if found is None:
                return None
            x0, y0, x1, y1, exact = found
            if places.clip is not None:
                left, top, right, bottom = places.clip
                clip = (max(clip[0], x + left), max(clip[1], y + top), min(clip[2], x + right), min(clip[3], y + bottom))
            rect = (x + x0, y + y0, x + x1, y + y1)
        if owner.graph.windows():
            (x0, y0, x1, y1), across, down = clamp(rect, clip)
            if not across and not down:
                _, hits = owner.graph.hits(.5 * (x0 + x1) - origin[0], min(.5 * (y0 + y1), y1 - .5) - origin[1])
                if all(hit != node for hit, _, _ in hits):
                    return None
        return rect, clip, exact

    def views(self):
        """id of root -> [(view, path of what it shows)] for every view whose value has an identity
        or that told its Places. Made again when a view ran."""
        owner = self.owner
        runs = owner.executor.runs
        if self.index is None or self.seen != runs:
            index, places, parts = {}, self.places, set()
            for node, (value, _) in owner.invocations.items():
                told = places.get(node)
                if told is not None:
                    index.setdefault(id(told.root), []).append((node, told.prefix))
                    continue
                thing = self.thing(node, value)
                if thing is not None:
                    index.setdefault(id(thing[0]), []).append((node, thing[1]))
                    if thing[2]:
                        parts.add(node)
            self.index, self.parts, self.seen = index, parts, runs
        return self.index

    def inside(self, node, others):
        """Whether `node` is drawn inside one of `others`."""
        parent = self.owner.graph.parent
        while node:
            node = parent(node)
            if node in others:
                return True
        return False

    def peers(self, root, path, source):
        """The views other than `source` that show the thing: [(view, path below what it shows)].
        A view that told its Places shows every part below its prefix; another one only the thing
        that is its value, where its style joins whole views. A view inside another one that
        shows the thing, or inside `source`, is that one's own business."""
        found = []
        for node, prefix in self.views().get(id(root), ()):
            if node == source or node not in self.owner.records:
                continue
            told = node in self.places
            if path[:len(prefix)] != prefix or (not told and len(path) != len(prefix)):
                continue
            relation = self.relation(node)
            if relation.kind == 'none' or (not relation.whole and (len(path) == len(prefix) if told else node not in self.parts)):
                continue
            found.append((node, path[len(prefix):]))
        nodes = {node for node, _ in found} | {source}
        return [(node, below) for node, below in found if not self.inside(node, nodes)]

    def under(self, x, y):
        """(root, path, view) of the thing at a point of the surface: the innermost view that told
        its Places decides; else the innermost one whose value has an identity, where its style
        joins whole views. None when there is none."""
        owner = self.owner
        _, hits = owner.graph.hits(x, y)
        places = self.places
        for node, left, top in hits:
            told = places.get(node)
            if told is not None:
                if told.at is None or self.relation(node).kind == 'none':
                    return None
                try:
                    path = told.at(x - left, y - top)
                except Exception:
                    path = None
                return None if path is None else (told.root, told.prefix + tuple(path), node)
        for node, _, _ in hits:
            relation = self.relation(node)
            if relation.kind == 'none':
                continue
            call = owner.invocations.get(node)
            thing = self.thing(node, call[0]) if call is not None else None
            if thing is not None and (thing[2] or relation.whole):
                return thing[0], thing[1], node
        return None

    def prefix(self, node):
        told = self.places.get(node)
        if told is not None:
            return told.prefix
        call = self.owner.invocations.get(node)
        thing = self.thing(node, call[0]) if call is not None else None
        return () if thing is None else thing[1]

    # --- one frame ---
    def present(self, dl, origin):
        """Draw the links of this frame over the views. Called once the frame's views are placed."""
        owner = self.owner
        imgui = owner.imgui
        self.drawn = 0
        if imgui is None or not owner.records:
            return
        began = time.perf_counter() if TRACE else 0.
        if self.store is None:
            self.kept()
        mouse = imgui.get_io().mouse_pos
        x, y = mouse[0] - origin[0], mouse[1] - origin[1]
        down = imgui.is_mouse_down(0) or imgui.is_mouse_down(1) or imgui.is_mouse_down(2)
        if not (down and self.held and self.hot is not None):
            # (Held through a drag: a value dragged past its control stays joined.)
            self.hot = self.under(x, y) if -1e6 < mouse[0] < 1e6 else None
        self.held = down
        self.wiring(imgui, x, y, origin)
        ribbons, seen = [], set()
        if self.hot is not None:
            self.join(ribbons, seen, *self.hot, origin, 1.0)
        for node, told in tuple(self.places.items()):
            if told.active is None or node not in owner.records or self.relation(node).kind == 'none':
                continue
            try:
                path = told.active()
            except Exception:
                path = None
            if path is not None:
                self.join(ribbons, seen, told.root, told.prefix + tuple(path), node, origin, 0.5)
        if self.pins or self.wires:
            nodes = {unique: node for node, unique in owner.uniques.items() if node in self.places}
            for unique, path in self.pins:
                node = nodes.get(unique)
                if node is not None:
                    told = self.places[node]
                    self.join(ribbons, seen, told.root, told.prefix + path, node, origin, 0.8, PALETTE['wire'])
            self.wired(ribbons, seen, origin, nodes)
        self.always(ribbons, seen, origin)
        self.compare(ribbons, origin)
        if ribbons or self.pull is not None:
            self.paint(dl, ribbons, origin, (x, y))
        self.drawn = len(ribbons)
        if TRACE:
            took = (time.perf_counter() - began) * 1e6
            with open(TRACE, 'a') as trace:
                trace.write(f'{time.monotonic():.3f} down={int(down)} hot={self.hot and self.hot[1]} ribbons={len(ribbons)} us={took:.0f}\n')

    def join(self, ribbons, seen, root, path, source, origin, weight, color=None):
        """The ribbons from the part `path` of `root` in the view `source` to each other view that shows it."""
        here = self.spot(source, path[len(self.prefix(source)):], origin)
        if here is None:
            return
        color = color or self.relation(source).color or PALETTE['same']
        found = [(source, here)]
        for node, below in self.peers(root, path, source):
            there = self.spot(node, below, origin)
            if there is not None:
                found.append((node, there))
        # From place to place across the window, not from `source` to each: no ribbon runs over a third place.
        found.sort(key=lambda place: (place[1][0][0] + place[1][0][2], place[1][0][1] + place[1][0][3]))
        for (first, a), (second, b) in zip(found, found[1:]):
            key = (id(root), path, min(first, second), max(first, second))
            if key not in seen:
                seen.add(key)
                ribbons.append((a, b, color, weight, True, True))

    def always(self, ribbons, seen, origin):
        """`same(show='always')`: every part in sight of a view under it is joined."""
        owner = self.owner
        for node, told in tuple(self.places.items()):
            if told.shown is None or node not in owner.records:
                continue
            relation = self.relation(node)
            if relation.kind != 'same' or relation.show != 'always':
                continue
            for path in told.shown():
                self.join(ribbons, seen, told.root, told.prefix + tuple(path), node, origin, 0.55, relation.color)

    def groups(self):
        """[(Relation, [view, ...])] of the views that told Places under a `diff`, left to right."""
        found, owner = {}, self.owner
        for node, told in self.places.items():
            if told.kind is None or told.content is None or node not in owner.records:
                continue
            relation = self.relation(node)
            if relation.kind == 'diff':
                found.setdefault(relation, []).append(node)
        origin = owner.graph.origin
        return [(relation, sorted(nodes, key=lambda node: origin(node))) for relation, nodes in found.items()]

    def hunks(self, first, second):
        """What differs between what the views `first` and `second` show: ([(what, path, path)],
        [(path, path)]), the changes and, for a text, the changed characters of each replaced line.
        Kept until either side is another version (keys have none: until a view runs)."""
        a, b = self.places[first], self.places[second]
        (version_a, content_a), (version_b, content_b) = a.content(), b.content()
        versions = (version_a, version_b, a.kind) if a.kind == 'text' else (self.owner.executor.runs, a.kind)
        kept = self.compared.get((first, second))
        if kept is not None and kept[0] == versions:
            return kept[1], kept[2]
        marks = []
        if a.kind == 'text':
            old, new = content_a(), content_b()
            found = []
            for what, a0, a1, b0, b1 in text_hunks(old, new):
                found.append((what, (LINES, a0, a1), (LINES, b0, b1)))
                if what == 'replace' and a1 - a0 == b1 - b0 <= MARKED:
                    for at in range(a1 - a0):
                        low, end_a, end_b = changed(old[a0 + at], new[b0 + at])
                        marks.append(((LINES, a0 + at, a0 + at + 1, low, end_a), (LINES, b0 + at, b0 + at + 1, low, end_b)))
        else:
            found = key_hunks(content_a, content_b)
        self.compared[first, second] = versions, found, marks
        return found, marks

    def differences(self, ribbons, first, second, origin, color=None):
        """The ribbons of what differs between the views `first` and `second`."""
        found, marks = self.hunks(first, second)
        for what, low, high in found:
            here, there = self.spot(first, low, origin), self.spot(second, high, origin)
            if here is None or there is None:
                continue
            if clamp(here[0], here[1])[2] and clamp(there[0], there[1])[2]:
                continue                # both ends out of sight
            ribbons.append((here, there, color or PALETTE[what], COMPARED, False, True))
        for low, high in marks:
            here, there = self.spot(first, low, origin), self.spot(second, high, origin)
            if here is not None and there is not None and here[2] and there[2]:
                ribbons.append((here, there, color or PALETTE['replace'], COMPARED * 2.5, False, False))

    def compare(self, ribbons, origin):
        """`diff`: each view of a group against the next one of its kind that shows another thing."""
        for relation, nodes in self.groups():
            for first, second in zip(nodes, nodes[1:]):
                a, b = self.places[first], self.places[second]
                if a.kind == b.kind and a.root is not b.root:
                    self.differences(ribbons, first, second, origin, relation.color)

    # --- by hand: what `link=` says, without the code ---
    def wiring(self, imgui, x, y, origin):
        """A middle click on a thing follows its link: an end that is out of sight (scrolled away,
        folded, in a closed branch) is brought into sight; with every end in sight the link is
        pinned, and let go by the next click. A middle drag from one view to another joins the
        two (the same thing: part by part; two things of a kind: compared), and parts them again."""
        owner = self.owner
        if imgui.is_mouse_clicked(2):
            _, hits = owner.graph.hits(x, y)
            self.pull = next((node for node, _, _ in hits if node in self.places), None), (x, y)
        if self.pull is not None and imgui.is_mouse_released(2):
            (source, (px, py)), self.pull = self.pull, None
            _, hits = owner.graph.hits(x, y)
            target = next((node for node, _, _ in hits if node in self.places), None)
            if source is not None and target is not None and target != source:
                uniques = owner.uniques
                wire = tuple(sorted((uniques[source], uniques[target])))
                if wire in self.wires:
                    self.wires.remove(wire)
                else:
                    self.wires.append(wire)
                self.keep()
            elif math.hypot(x - px, y - py) < 4. and self.hot is not None:
                self.follow(*self.hot, origin)
        if self.pull is not None and owner.request_frame:
            owner.request_frame()

    def follow(self, root, path, source, origin):
        """A middle click on the part `path` of `root` in the view `source`."""
        owner = self.owner
        brought = False
        for node, below in self.peers(root, path, source):
            told = self.places.get(node)
            if told is None or told.reveal is None or not below:
                continue
            there = self.spot(node, below, origin)
            if there is not None and there[2]:
                _, across, down = clamp(there[0], there[1])
                if not across and not down:
                    continue
            try:
                told.reveal(below)
                brought = True
            except Exception:
                pass
        if brought:
            if owner.request_frame:
                owner.request_frame()
            return
        told = self.places.get(source)
        if told is None:
            return
        pin = owner.uniques[source], path[len(told.prefix):]
        if pin in self.pins:
            self.pins.remove(pin)
        else:
            self.pins.append(pin)
        self.keep()

    def wired(self, ribbons, seen, origin, nodes):
        """The views joined by a middle drag: the same thing in both is joined part by part, two
        things of one kind are compared."""
        graph = self.owner.graph
        for wire in self.wires:
            first, second = nodes.get(wire[0]), nodes.get(wire[1])
            if first is None or second is None:
                continue
            a, b = self.places[first], self.places[second]
            if a.root is b.root:
                for source, told in ((first, a), (second, b)):
                    if told.shown is not None:
                        for path in told.shown():
                            self.join(ribbons, seen, told.root, told.prefix + tuple(path), source, origin, 0.55, PALETTE['wire'])
            elif a.kind == b.kind and a.content is not None and b.content is not None:
                if graph.origin(first) > graph.origin(second):
                    first, second = second, first
                self.differences(ribbons, first, second, origin)

    # --- paint ---
    def paint(self, dl, ribbons, origin, pointer):
        imgui = self.owner.imgui
        flags = dl.flags
        for (rect_a, clip_a, exact_a), (rect_b, clip_b, exact_b), color, weight, outline, joined in ribbons:
            a, across_a, down_a = clamp(rect_a, clip_a)
            b, across_b, down_b = clamp(rect_b, clip_b)
            if (down_a or across_a) and (down_b or across_b):
                continue
            r, g, blue = color[:3]
            fill, edge = (r, g, blue, min(FILL * weight, 1.)), (r, g, blue, min(EDGE * weight, 1.))
            wash = (r, g, blue, min(WASH * weight, 1.))
            for rect, other, across, down, exact in ((a, b, across_a, down_a, exact_a), (b, a, across_b, down_b, exact_b)):
                x0, y0, x1, y1 = rect
                if down and joined:
                    # Out of sight: an arrow at the edge it left through, on the side that faces the other end.
                    x = x1 - TIP if other[0] >= x1 else x0 + TIP if other[2] <= x0 else .5 * (x0 + x1)
                    dl.add_triangle_filled(x - TIP, y0 - down * TIP, x + TIP, y0 - down * TIP, x, y0, edge)
                if down or across:
                    continue
                if y1 - y0 >= 1.:
                    if not outline or (x1 - x0) * (y1 - y0) <= WHOLE:
                        dl.add_rect_filled(x0, y0, x1, y1, wash, 3. if outline else 0.)
                    if outline:
                        dl.add_rect(x0 - 1., y0 - 1., x1 + 1., y1 + 1., edge if exact else fill, 3., 0, 1.5 if exact else 1.)
                else:
                    dl.add_line(x0, y0, x1, y0, edge, 1.5)
            if not joined:
                continue
            first, second = band(a, b)
            # Filled without antialiasing (the quads share their edges), then edged with it.
            dl.flags = flags & ~imgui.DRAW_LIST_ANTI_ALIASED_FILL
            for at in range(len(first) - 1):
                (x0, y0), (x1, y1), (x2, y2), (x3, y3) = first[at], first[at + 1], second[at + 1], second[at]
                dl.add_quad_filled(x0, y0, x1, y1, x2, y2, x3, y3, fill)
            dl.flags = flags
            dl.add_polyline(first, edge, 0, 1.25)
            dl.add_polyline(second, edge, 0, 1.25)
        if self.pull is not None and self.pull[0] is not None:
            source, (px, py) = self.pull
            if source in self.owner.records and math.hypot(pointer[0] - px, pointer[1] - py) >= 4.:
                # A middle drag under way: the view it began on, and a line to the pointer.
                x, y, _ = self.frame(source, origin)
                _, _, w, h = self.owner.graph.rect(source)
                tone = (*PALETTE['wire'], 0.9)
                dl.add_rect(x + 1., y + 1., x + w - 1., y + h - 1., tone, 4., 0, 2.)
                dl.add_line(px + origin[0], py + origin[1], pointer[0] + origin[0], pointer[1] + origin[1], tone, 2.)

    def release(self):
        self.places.clear()
        self.compared.clear()
        self.sites.clear()
        self.index = self.hot = self.pull = None
        self.owner = None
