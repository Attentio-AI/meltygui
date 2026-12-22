"""Links: what is on screen that shows the same thing, joined by a ribbon.

Nothing is asked of an app. A `@gui` view shows its `input_value`, so two views called with the
same object show the same thing: rest the pointer on one and a ribbon runs to the other. A body
that gives a key of its value to a view (`draw_int(input_value['width'])`) is read for it
(`sites`), so that view is the place of that key, whatever else holds an equal number.

A view that draws many things in one body (an editor its code, a collection its rows) says
where they are with two functions beside the view. That is all a view ever adds:

    @parts(pane)
    class Code:
        def what(shown, x, y): ...     # the Part under a point of the view, or None
        def where(shown, part): ...    # [(left, top, right, bottom, exact)] of a Part, in the view
        def reveal(shown, part): ...   # optional: scroll, unfold or open until the Part is in view
        def sight(shown): ...          # optional: the Parts in view, for "every link at once"
        def shows(shown): ...          # optional: the thing whose parts it draws (a text)
        def lines(shown): ...          # optional: (first, last) line of that text in sight

A `Part` is a key of a container (an item of a dict, a field, the value a name is assigned in
code) or the container itself; a `Run` is a run of a text. Parts compare by the identity of the
container, so the float beside `gain` and the literal after `gain =` are one Part with two
places, and identical literals of two fields are two.

Two different things are related by a `Relation`, which pairs their parts and knows nothing of
views (`relate(old, new)`: two texts by their changed lines, two collections by their changed
keys). Two versions of one file on screen are related without being asked.

The ribbons are drawn after the views, by `RetainedGui.present`, from where the views are in
that frame: nothing is kept that a scroll, a fold or a resize could leave behind.

What a person does: rest the pointer on a thing to see where else it is. Hold Alt to see every
link in sight. Middle click (or Alt and click) to follow: the views that have the thing out of
sight scroll, unfold or open until it shows.

Levers: `ON` (False: nothing here runs), the colours and sizes below, `PARTS` (which
views answer for their parts), `ROOTS` (which values stand for another container),
`RELATIONS` (how two kinds of thing are compared).
"""

ON = True         # Lever: whether links are drawn at all
ALL = False       # Lever: every link in sight all the time, as while Alt is held
PARTS = {}        # view function -> its provider (`parts`)
SITES = {}        # code of a view -> what it gives each view it calls (`sites`)
ROOTS = {}        # type -> function of a value: the container it stands for (`stands_for`)
STANDS = {}       # type -> its function of ROOTS or None, by its bases: filled on demand
ROUTES = {}       # type of a container -> function (root, anchor): the keys between them (`routed`)
ELSEWHERE = object()   # what a route answers for a container that is not under the root asked about
RELATIONS = []    # (test, Relation class): how `relate` compares two things, last registered first
RELATED = []      # the Relations made by `relate`
SCALARS = (str, bytes, int, float, bool, complex, type(None))

# Lever: the look. Colours are float RGB with alpha as the draw list takes them: above white is kept.
INK = (1.35, 0.95, 0.25)          # the ribbon of what the pointer rests on
KINDS = {'changed': (0.35, 0.62, 1.25), 'added': (0.30, 1.05, 0.45), 'removed': (1.25, 0.32, 0.30)}
WASH, BAND, EDGE = 0.015, 0.08, 0.85    # alpha of a place's fill, of a relation's band, of outlines and curves
TINT = 0.04                       # alpha of the wash over the two places of a relation's pair
FAR = 0.45                        # how much fainter a band is whose other end is out of sight
LIT = 2.2                         # how much stronger the relation under the pointer is drawn
LINE = 1.6                        # ribbon thickness
ROUND = 3.                        # corner radius of a place's outline
STEPS = 18                        # segments of a band's curves
REACH = 0.5                       # how far a curve's handles reach, as a share of the distance
ARROW = 5.                        # half width of the mark of a place that is out of sight
LIMIT = 600                       # pairs of one relation looked at in a frame
MEMO = 4000                       # places kept between frames (`Links.asked`)
NARROW = 0.4                      # the share of its view's width under which a place is a word, left from a corner
WHOLE = 0.2                       # the share of the window a view may cover and still start a link to its value's other views


class Part:
    """`keys` of `anchor`: () is the anchor itself, (key,) its item, more keys reach into tuples."""
    __slots__ = ('anchor', 'keys', 'held')

    def __init__(self, anchor, keys=()):
        self.anchor, self.keys = anchor, tuple(keys)
        self.held = id(anchor), self.keys

    def __eq__(self, other):
        return other.__class__ is self.__class__ and other.held == self.held

    def __hash__(self):
        return hash(self.held)

    def __repr__(self):
        return f'{self.__class__.__name__}({self.anchor.__class__.__name__}, {self.keys!r})'

    def value(self):
        """What stands there now, or None."""
        from meltygui.core.rendering.keyed import keyed
        found = self.anchor
        try:
            for key in self.keys:
                found = keyed(found.__class__).get(found, key)
        except Exception:
            return None
        return found


class Run(Part):
    """A run of a text: lines `low` up to `high` of `anchor` (a Source), or characters when
    `lines` is off. An empty run is the place between two lines. Only views of that text answer."""
    __slots__ = ('low', 'high', 'lines')

    def __init__(self, anchor, low, high, lines=True):
        Part.__init__(self, anchor, ('lines' if lines else 'chars', low, high))
        self.low, self.high, self.lines = low, high, lines

    def value(self):
        return None


def stands_for(*kinds):
    """Register what a value of `kinds` is a handle on: `Source(Dusk)` is the top of its tree."""
    def register(function):
        for kind in kinds:
            ROOTS[kind] = function
        STANDS.clear()
        return function
    return register


def container(value):
    """The container `value` is, or stands for: what a Part is anchored to."""
    kind = value.__class__
    try:
        found = STANDS[kind]
    except KeyError:
        found = STANDS[kind] = next((ROOTS[base] for base in kind.__mro__ if base in ROOTS), None)
    return value if found is None else found(value)


def routed(*kinds):
    """Register how a container of `kinds` is reached from a container above it: a function of
    (root, anchor) that returns the keys between them, or ELSEWHERE when it is not under `root`.
    A collection then finds the row of a part by its keys. Without one it looks for the
    container itself among its rows."""
    def register(function):
        for kind in kinds:
            ROUTES[kind] = function
        return function
    return register


def route(root, anchor):
    """The keys from `root` down to `anchor`, ELSEWHERE, or None when nobody knows."""
    found = ROUTES.get(anchor.__class__)
    return None if found is None else found(root, anchor)


def whole(value):
    """The Part a view called with `value` shows, or None for a value without identity."""
    # (A text, a number or a tuple is a value: two views that hold equal ones do not show one thing.)
    if value is None or isinstance(value, SCALARS) or isinstance(value, tuple):
        return None
    return Part(container(value))


def sites(func):
    """What the body of a view gives each view it calls, read from its code: [keys or None] in the
    order of the text. `draw_int(input_value['width'])` is ('width',), `gain(knobs.gain)` after
    `knobs = input_value['Knobs']` is ('Knobs', 'gain'), anything else None. This is how a view
    written without a thought for links still says which of its controls shows which key."""
    code = getattr(func, '__code__', None)
    if code in SITES:
        return SITES[code]
    found = SITES[code] = []
    try:
        import ast
        import inspect
        import textwrap
        tree = ast.parse(textwrap.dedent(inspect.getsource(func)))
        body = next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == func.__name__)
        names = {body.args.args[0].arg: ()}
    except Exception:
        return found
    scope = {**getattr(func, '__globals__', {}), **(inspect.getclosurevars(func).nonlocals if code.co_freevars else {})}

    def path(node):
        if isinstance(node, ast.Name):
            return names.get(node.id)
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
            above = path(node.value)
            return None if above is None else above + (node.slice.value,)
        if isinstance(node, ast.Attribute):
            above = path(node.value)
            return None if above is None else above + (node.attr,)
        return None

    def view(node):
        """Whether a call's callee is a view: a name or a dotted name that is one here."""
        try:
            target = scope[node.id] if isinstance(node, ast.Name) else getattr(view(node.value) or scope[node.value.id], node.attr)
        except Exception:
            return None
        return target if isinstance(node, ast.Attribute) or callable(target) else None

    calls = sorted((node for node in ast.walk(body) if isinstance(node, (ast.Call, ast.Assign))),
                   key=lambda node: (node.lineno, node.col_offset, isinstance(node, ast.Assign)))
    for node in calls:
        if isinstance(node, ast.Assign):
            # `knobs = input_value['Knobs']`: the name stands for those keys from here on.
            if len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                keys = path(node.value)
                if keys is not None:
                    names[node.targets[0].id] = keys
                else:
                    names.pop(node.targets[0].id, None)
            continue
        target = view(node.func) if isinstance(node.func, (ast.Name, ast.Attribute)) else None
        if getattr(target, '__gui__', False) or getattr(target, '__name__', '') == 'draw_any':
            found.append(path(node.args[0]) if node.args else None)
    if not any(found):
        found.clear()               # nothing to learn from it
    return found


def part_at(root, keys):
    """The Part `keys` lead to from `root`: anchored to the last container on the way that is no tuple."""
    from meltygui.core.rendering.keyed import keyed
    held = anchor = container(root)
    tail = ()
    for key in keys[:-1]:
        held = keyed(held.__class__).get(held, key)
        if type(held) is tuple:
            tail += (key,)
        else:
            held = anchor = container(held)
            tail = ()
    return Part(anchor, tail + keys[-1:])


def parts(view):
    """Above a class with `what` and `where`: `view` answers for the parts its body draws."""
    def register(provider):
        PARTS[getattr(view, '__gui_definition__', (view,))[0]] = provider
        return provider
    return register


class Shown:
    """One view on screen, as its provider reads it: its value, state and geometry."""
    __slots__ = ('cache', 'node', 'value', 'arguments')

    def __init__(self, cache, node):
        self.cache, self.node = cache, node
        self.value, self.arguments = cache.invocations[node]

    @property
    def scroll(self):
        return self.cache.graph.state(self.node).scroll_offset

    @property
    def size(self):
        return self.cache.graph.rect(self.node)[2:]

    def state(self, name):
        """The view's own state object, by the name of its parameter."""
        return self.cache.states[self.node].get(name)


# --- relations ---------------------------------------------------------------

class Relation:
    """Two things and the parts of them that belong together. `pairs()` gives
    [(Part of a, Part of b, kind)] with kind 'changed', 'added' or 'removed'. The side an added
    or removed part lacks is None, or an empty `Run`: the place in a text where it would stand."""

    def __init__(self, a, b):
        self.sides = a, b          # held: a dict or a list cannot be held weakly. `close()` lets go.

    @staticmethod
    def implied(a, b):
        """Whether two things on screen are compared without anyone asking (a, then b)."""
        return False

    def pairs(self):
        return ()

    def close(self):
        if self in RELATED:
            RELATED.remove(self)


def relation(test):
    """Above a Relation class: `relate(a, b)` uses it when `test(a, b)` holds."""
    def register(kind):
        RELATIONS.insert(0, (test, kind))
        return kind
    return register


def relate(a, b):
    """Say that `a` and `b` are two states of one thing: wherever views show them, ribbons join
    what differs. Returns the Relation (`close()` ends it); asked twice, the same one."""
    for test, kind in RELATIONS:
        if test(a, b):
            made = kind(a, b)
            for found in RELATED:
                if found.__class__ is kind and all(old is new for old, new in zip(found.sides, made.sides)):
                    return found
            RELATED.append(made)
            from meltygui.core.windowing.glfw_utils import request_render
            request_render()
            return made
    raise TypeError(f'no relation is known between a {a.__class__.__name__} and a {b.__class__.__name__}: see gui_links.relation')


def changed_runs(old, new):
    """[(kind, low, high, low2, high2)] of the items that differ between two sequences. What is
    the same at both ends is skipped first, so an edit costs what it changed."""
    head, most = 0, min(len(old), len(new))
    while head < most and old[head] == new[head]:
        head += 1
    tail = 0
    while tail < most - head and old[len(old) - 1 - tail] == new[len(new) - 1 - tail]:
        tail += 1
    a, b = old[head:len(old) - tail], new[head:len(new) - tail]
    if not a and not b:
        return []
    if not a or not b:
        return [('added' if b else 'removed', head, head + len(a), head, head + len(b))]
    from difflib import SequenceMatcher
    names = {'replace': 'changed', 'insert': 'added', 'delete': 'removed'}
    return [(names[tag], head + i, head + j, head + k, head + l)
            for tag, i, j, k, l in SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if tag != 'equal']


class KeyDiff(Relation):
    """Two collections read by keys: the keys whose values differ, at any depth."""
    # Lever: how many items are compared before the rest is left out.
    MOST = 20000

    def __init__(self, a, b):
        Relation.__init__(self, container(a), container(b))

    def pairs(self):
        found, self.left, self.walked = [], self.MOST, set()
        self.walk(*self.sides, found)
        return found

    def walk(self, a, b, found):
        from meltygui.core.rendering.keyed import keyed
        if (id(a), id(b)) in self.walked:
            return                      # a collection that holds itself
        self.walked.add((id(a), id(b)))
        how_a, how_b = keyed(a.__class__), keyed(b.__class__)
        keys_a, keys_b = list(how_a.keys(a)), list(how_b.keys(b))
        there = set(keys_b)
        for key in keys_a:
            self.left -= 1
            if self.left < 0:
                return
            if key not in there:
                found.append((Part(a, (key,)), None, 'removed'))
                continue
            x, y = how_a.get(a, key), how_b.get(b, key)
            if x is y:
                continue
            inside = keyed(x.__class__) is not None and keyed(y.__class__) is not None
            if inside and type(x) is not tuple and type(y) is not tuple:
                self.walk(container(x), container(y), found)
            elif differs(x, y):
                found.append((Part(a, (key,)), Part(b, (key,)), 'changed'))
        here = set(keys_a)
        for key in keys_b:
            if key not in here:
                found.append((None, Part(b, (key,)), 'added'))


def differs(x, y):
    """Whether two values differ. An array answers `!=` item by item: any item counts. Values
    that cannot be compared differ unless they are one object."""
    try:
        found = x != y
        return found if found.__class__ is bool else bool(found.any() if hasattr(found, 'any') else found)
    except Exception:
        return x is not y


def _keyed_pair(a, b):
    from meltygui.core.rendering.keyed import keyed
    return keyed(a.__class__) is not None and keyed(b.__class__) is not None


RELATIONS.append((_keyed_pair, KeyDiff))


# --- the overlay -------------------------------------------------------------

class Place:
    """Where a Part is drawn: `rect` in the surface, `clip` what of the view is in sight."""
    __slots__ = ('node', 'rect', 'clip', 'exact')

    def __init__(self, node, rect, clip, exact):
        self.node, self.rect, self.clip, self.exact = node, rect, clip, exact

    def narrow(self):
        """Whether it is a small part of its view's width: a word in a line, not a row."""
        return self.rect[2] - self.rect[0] < NARROW * (self.clip[2] - self.clip[0])

    def seen(self):
        """The rect inside the clip, or None when none of it is in sight."""
        (l, t, r, b), (cl, ct, cr, cb) = self.rect, self.clip
        l, t, r, b = max(l, cl), max(t, ct), min(r, cr), min(b, cb)
        return (l, t, r, b) if r >= l and b >= t and cr > cl and cb > ct else None


class Links:
    """The links of one surface: what the pointer rests on and the relations in sight."""

    def __init__(self, cache):
        self.cache = cache
        self.focus = None          # (Part, node) the pointer rests on, kept while a button is held
        self.drawn = 0             # ribbons drawn by the last frame (tests, the benchmark)
        self.implied = {}          # (id of a, id of b, kind) -> the Relation implied by what is on screen
        self.failed = False        # a provider raised: said once, the frame goes on without links
        # Read from the graph once per run of any view (Executor.runs and the count of views), not per frame:
        self.runs = None
        self.answering = ()        # [(Shown, provider)] of the views that answer for their parts
        self.showing = {}          # id of a thing -> [(Shown, provider)] of the views that draw its parts (`shows`)
        self.called = None         # id of a container -> [node] of the views called with it; None: not asked for yet
        self.above = set()         # the views that answer for their parts and every view around one
        self.derived = None        # Part -> [node] and node -> Part, of the views a body gives a key of its value (`sites`)
        self.stamps = {}           # node -> how a view that answers stands in this frame (`asked`)
        self.memo = {}             # (node, Part) -> (that stamp, its places there)

    # --- reading the graph ---------------------------------------------------
    def providers(self):
        cache = self.cache
        stamp = cache.executor.runs, len(cache.records)      # (a view that retired ran nothing)
        if stamp != self.runs:
            self.runs, self.called, self.derived = stamp, None, None
            self.answering = [(Shown(cache, node), PARTS[record[2]]) for node, record in cache.records.items()
                              if record[2] in PARTS and node in cache.invocations]
            self.showing, self.above = {}, set()
            for shown, provider in self.answering:
                node = shown.node
                while node and node not in self.above:
                    self.above.add(node)
                    node = cache.graph.parent(node)
                shows = getattr(provider, 'shows', None)
                thing = shows(shown) if shows is not None else None
                if thing is not None:
                    self.showing.setdefault(id(thing), []).append((shown, provider))
        return self.answering

    def callers(self, anchor):
        """The views called with `anchor` itself, outside the views that answer for their parts."""
        self.providers()
        if self.called is None:
            cache, self.called = self.cache, {}
            for node, (value, _) in cache.invocations.items():
                if value is None or value.__class__ in SCALARS or node not in cache.records:
                    continue
                if self.owner(cache.graph.parent(node)) is None:
                    self.called.setdefault(id(container(value)), []).append(node)
        return self.called.get(id(anchor), ())

    def given(self):
        """(Part -> [node], node -> Part) of the views that a body called with a key of its own
        value: read from the body's code (`sites`), matched to its child views in order."""
        self.providers()
        if self.derived is None:
            from meltygui.core.rendering.keyed import keyed
            cache = self.cache
            shows, shown = {}, {}
            for node, record in cache.records.items():
                found = sites(record[2]) if record[2] not in PARTS else ()
                if not found or node not in cache.invocations or node in self.above:
                    continue
                value = cache.invocations[node][0]
                if value is None or value.__class__ in SCALARS or keyed(container(value).__class__) is None:
                    continue
                kids = [kid for kid in cache.graph.info(node)['children'] if kid in cache.records]
                if len(kids) != len(found):
                    continue            # a loop or a branch: the calls and the views do not line up
                for kid, keys in zip(kids, found):
                    if keys:
                        try:
                            part = part_at(value, keys)
                        except Exception:
                            continue
                        shows.setdefault(part, []).append(kid)
                        shown[kid] = part
            self.derived = shows, shown
        return self.derived

    def windows(self, thing):
        """[(first, last)] of the lines of a text that its views have in sight (`lines` of a provider)."""
        self.providers()
        found = []
        for shown, provider in self.showing.get(id(thing), ()):
            lines = getattr(provider, 'lines', None)
            if lines is not None:
                found.append(lines(shown))
        return found

    def owner(self, node):
        """The nearest view at or above `node` that answers for its parts, or None."""
        graph, records = self.cache.graph, self.cache.records
        while node:
            record = records.get(node)
            if record is not None and record[2] in PARTS:
                return node
            node = graph.parent(node)
        return None

    def small(self, node):
        """Whether a view is small enough to start a link by itself: a pane that fills the
        window shows its value's links under Alt only."""
        _, _, w, h = self.cache.graph.rect(node)
        across, down = self.cache.imgui.get_io().display_size
        return w * h <= WHOLE * across * down

    def place(self, node, rect, exact=True):
        x, y = self.cache._position(node)
        return Place(node, (x + rect[0], y + rect[1], x + rect[2], y + rect[3]), self.cache.graph.clip_rect(node), exact)

    def asked(self, shown, provider, part):
        """The places a view that answers for its parts has `part` at. Kept while the view stands
        as it is (nothing ran, it did not scroll, move or change size), so a frame in which
        only the pointer moved asks no view again."""
        node, graph = shown.node, self.cache.graph
        stamp = self.stamps.get(node)
        if stamp is None:
            stamp = self.stamps[node] = (self.runs, tuple(shown.scroll), graph.rect(node), self.cache._position(node), graph.clip_rect(node))
        held = self.memo.get((node, part))
        if held is None or held[0] != stamp:
            if len(self.memo) > MEMO:
                self.memo.clear()
            held = self.memo[node, part] = stamp, [self.place(node, rect, exact) for *rect, exact in provider.where(shown, part) or ()]
        return held[1]

    def places(self, part):
        """Every place `part` is drawn at, in any view of the surface."""
        found = []
        if part.__class__ is Run:
            # A run of a text: only the views of that text can have it.
            self.providers()
            for shown, provider in self.showing.get(id(part.anchor), ()):
                found.extend(self.asked(shown, provider, part))
            return found
        value = part.value() if part.keys else None
        same = whole(value) if value is not None else None
        for item in (part, same):
            if item is None:
                continue
            if not item.keys:
                for node in self.callers(item.anchor):
                    _, _, w, h = self.cache.graph.rect(node)
                    found.append(self.place(node, (0., 0., w, h)))
            for shown, provider in self.providers():
                for place in self.asked(shown, provider, item):
                    # (A branch row is the place of its key and of the branch: once.)
                    if not any(old.node == place.node and overlap(old.rect, place.rect) for old in found):
                        found.append(place)
        if part.keys:
            # A view its caller gave exactly this key (read from the caller's code).
            graph = self.cache.graph
            given = self.given()[0].get(part, ())
            for node in given:
                _, _, w, h = graph.rect(node)
                found.append(self.place(node, (0., 0., w, h)))
            # A view called with the whole container shows this part of it somewhere: the view is
            # its place. Not a view that answers for its parts, or holds one: that one would have said.
            said = {graph.parent(node) for node in given}
            for node in self.callers(part.anchor):
                if node not in self.above and node not in said:
                    _, _, w, h = graph.rect(node)
                    found.append(self.place(node, (0., 0., w, h), False))
        return found

    def pick(self, x, y):
        """(Part, node) under a point of the surface: what the innermost view that answers for its
        parts says, else the innermost view whose own value another view shows too."""
        cache = self.cache
        _, hits = cache.graph.hits(x, y)
        for node, px, py in hits:
            record = cache.records.get(node)
            if record is None or node not in cache.invocations:
                continue
            provider = PARTS.get(record[2])
            if provider is not None:
                part = provider.what(Shown(cache, node), x - px, y - py)
                if part is not None:
                    return part, node
            if self.owner(cache.graph.parent(node)) is None and self.small(node):
                # No view above answers for it: it is linked by the key its caller gave it, else
                # by what it was called with.
                for part in (self.given()[1].get(node), whole(cache.invocations[node][0])):
                    if part is not None and len(self.places(part)) > 1:
                        return part, node
        return None

    # --- drawing -------------------------------------------------------------
    def present(self, dl, origin):
        """Draw this frame's links over the views. A failure here is the links', never the app's."""
        self.drawn = 0
        if not self.cache.records:
            return
        try:
            self.draw(dl, origin)
        except Exception:
            if not self.failed:
                self.failed = True
                import traceback
                traceback.print_exc()

    def draw(self, dl, origin):
        cache = self.cache
        imgui = cache.imgui
        self.stamps.clear()
        self.providers()
        px, py = imgui.get_mouse_pos()
        x, y = px - origin[0], py - origin[1]
        held = imgui.is_mouse_down(0) or imgui.is_mouse_down(1)
        if not (held and self.focus is not None):
            self.focus = self.pick(x, y) if cache.geometry.gesture is None else None
        alt = imgui.get_io().key_alt
        if self.focus is not None and (imgui.is_mouse_clicked(2) or (alt and imgui.is_mouse_clicked(0))):
            self.follow(self.focus[0])
        related = self.related()
        everything = ALL or alt
        if self.focus is None and not related and not everything:
            return
        ox, oy = origin
        dl.push_clip_rect_full_screen()
        try:
            lit = None
            for found in related:
                lit = self.bands(dl, ox, oy, found, x, y) or lit
            if everything:
                self.everything(dl, ox, oy, x, y)
            if self.focus is not None:
                self.ribbons(dl, ox, oy, self.focus[0], x, y, INK)
        finally:
            dl.pop_clip_rect()

    def follow(self, part):
        """A middle click, or Alt and a click, on a linked thing: every view that has it out of
        sight (scrolled away, folded, under a closed branch) brings it into view."""
        value = part.value() if part.keys else None
        for item in (part, whole(value) if value is not None else None):
            if item is None:
                continue
            for shown, provider in self.providers():
                reveal = getattr(provider, 'reveal', None)
                if reveal is None:
                    continue
                places = [self.place(shown.node, rect, exact) for *rect, exact in provider.where(shown, item) or ()]
                if not places or not all(place.exact and place.seen() == place.rect for place in places):
                    reveal(shown, item)

    def related(self):
        """The relations to draw: the ones asked for (`relate`) and the ones implied by what is on
        screen (`Relation.implied`: two versions of one file)."""
        self.providers()
        found = list(RELATED)
        implied = {}
        if len(self.showing) > 1:
            things = [views[0][1].shows(views[0][0]) for views in self.showing.values()]
            for a in things:
                for b in things:
                    for test, kind in RELATIONS:
                        if a is not b and test(a, b) and kind.implied(a, b):
                            key = id(a), id(b), kind
                            implied[key] = self.implied.get(key) or kind(a, b)
                            break
        self.implied = implied
        found.extend(made for made in implied.values()
                     if not any(made.__class__ is old.__class__ and made.sides == old.sides for old in RELATED))
        return found

    def everything(self, dl, ox, oy, x, y):
        """Alt held: every link in sight at once, each in a colour of its own."""
        cache, found = self.cache, {}
        for shown, provider in self.providers():
            sight = getattr(provider, 'sight', None)
            if sight is not None:
                for part in sight(shown):
                    found.setdefault(part, None)
        self.callers(None)
        for nodes in self.called.values():
            if len(nodes) > 1:
                found.setdefault(whole(cache.invocations[nodes[0]][0]), None)
        focus = self.focus[0] if self.focus is not None else None
        for at, part in enumerate(found):
            if part != focus and self.drawn < LIMIT:
                self.ribbons(dl, ox, oy, part, x, y, hue(at), EDGE * .6, False)

    def ribbons(self, dl, ox, oy, part, x, y, ink, edge=EDGE, loose=True):
        """The places of a Part, outlined, with a curve from the one nearest the pointer to each
        other. `loose` off leaves out the places that are not the thing itself and the washes."""
        places = self.places(part)
        if not loose:
            places = [place for place in places if place.exact]
        if len(places) < 2:
            return
        def near(place):
            l, t, r, b = place.rect
            return (place.seen() is None, max(l - x, 0., x - r) + max(t - y, 0., y - b))
        start = min(places, key=near)
        shown = start.seen()
        if shown is None:
            return
        self.box(dl, ox, oy, shown, ink, start.exact, edge, loose and bool(part.keys))
        for place in places:
            if place is start:
                continue
            seen = place.seen()
            if seen is None:
                seen = self.beyond(dl, ox, oy, place, ink)
                if seen is None:
                    continue
            else:
                self.box(dl, ox, oy, seen, ink, place.exact, edge, loose and bool(part.keys))
            self.curve(dl, ox, oy, shown, seen, ink, edge, (start.narrow(), place.narrow()))
            self.drawn += 1

    def bands(self, dl, ox, oy, found, x, y):
        """A relation: each pair's places washed in its kind's colour, and a band from each place
        of the one side to the nearest place of the other. Returns the pair the pointer is on."""
        lit, joined = None, set()
        # (A relation that can tell which of its pairs are near the lines in sight is asked for those.)
        near = getattr(found, 'near', None)
        for at, (a, b, kind) in enumerate(near(self.windows) if near is not None else found.pairs()):
            if at >= LIMIT:
                break
            ones = self.places(a) if a is not None else []
            twos = self.places(b) if b is not None else []
            seen = [place.seen() for place in ones + twos]
            if not any(seen):
                continue
            over = any(rect is not None and rect[0] <= x < rect[2] and rect[1] - 1 <= y < rect[3] + 1 for rect in seen)
            if over:
                lit = a, b, kind
            ink, strength = KINDS.get(kind, INK), LIT if over else 1.
            for place in ones + twos:
                self.wash(dl, ox, oy, place, ink, strength)
            # A band joins two places that are each other's nearest: a third view of one side is
            # washed only. Two views of text are joined by their runs of lines: the finer parts
            # inside those (a literal that changed) are washed there, not joined again.
            run = a.__class__ is Run or b.__class__ is Run
            for two in twos:
                one = nearest(two, ones)
                if one is None or nearest(one, twos) is not two or (one.seen() is None and two.seen() is None):
                    continue
                if run:
                    joined.add((one.node, two.node))
                elif (one.node, two.node) in joined:
                    continue
                self.band(dl, ox, oy, one, two, ink, strength)
                self.drawn += 1
        return lit

    def wash(self, dl, ox, oy, place, ink, lit=1.):
        """A place of a relation, tinted where it is in sight. An empty run is the line between
        two rows where the other side's would stand."""
        seen = place.seen()
        if seen is None:
            return
        l, t, r, b = seen
        if place.rect[3] - place.rect[1] < 1.:
            dl.add_line(l + ox, t + oy, r + ox, t + oy, (*ink, EDGE * min(lit, 1.2)), 1.5)
        else:
            dl.add_rect_filled(l + ox, t + oy, r + ox, b + oy, (*ink, TINT * lit))

    def box(self, dl, ox, oy, rect, ink, exact=True, edge=EDGE, wash=True):
        l, t, r, b = rect
        l, t, r, b = l + ox - 2., t + oy - 1., r + ox + 2., b + oy + 1.
        if wash:
            dl.add_rect_filled(l, t, r, b, (*ink, WASH), ROUND)
        if exact:
            dl.add_rect(l, t, r, b, (*ink, edge), ROUND, 0, 1.)
        else:
            # Not the thing itself (a fold, a closed branch that holds it): corners only.
            reach = min(8., (r - l) * .5, (b - t) * .5)
            for cx, cy, dx, dy in ((l, t, 1, 1), (r, t, -1, 1), (l, b, 1, -1), (r, b, -1, -1)):
                dl.add_line(cx, cy, cx + dx * reach, cy, (*ink, edge), 1.5)
                dl.add_line(cx, cy, cx, cy + dy * reach, (*ink, edge), 1.5)

    def beyond(self, dl, ox, oy, place, ink):
        """A place scrolled out of sight: a mark on the edge of its view it left by. Returns the
        point as a rect, or None when its view is not in sight at all."""
        (l, t, r, b), (cl, ct, cr, cb) = place.rect, place.clip
        if cr <= cl or cb <= ct:
            return None
        x = min(max((l + r) * .5, cl + ARROW + 2.), cr - ARROW - 2.)
        up = b <= ct
        down = t >= cb
        y = ct + 1. if up else cb - 1. if down else min(max((t + b) * .5, ct), cb)
        if up or down:
            way = -1. if up else 1.
            dl.add_triangle_filled(x + ox - ARROW, y + oy - way * ARROW, x + ox + ARROW, y + oy - way * ARROW,
                                   x + ox, y + oy + way * 1., (*ink, EDGE))
        else:
            dl.add_circle_filled(x + ox, y + oy, 3., (*ink, EDGE))
        return x, y, x, y

    def curve(self, dl, ox, oy, a, b, ink, edge=EDGE, narrow=(False, False)):
        """One ribbon between two rects. A wide place (a row, a card, a pane) is left through the
        side that faces the other. A narrow one (a word in a line of text) is left from a corner
        along the edge of its line, so the ribbon does not run through the text beside it."""
        (x1, y1, dx1, dy1), (x2, y2, dx2, dy2) = leave(a, b, narrow[0]), leave(b, a, narrow[1])
        x1, y1, x2, y2 = x1 + ox, y1 + oy, x2 + ox, y2 + oy
        reach = max((abs(x2 - x1) + abs(y2 - y1)) * REACH * .6, 24.)
        dl.add_bezier_cubic(x1, y1, x1 + dx1 * reach, y1 + dy1 * min(reach, 60.) if dy1 else y1,
                            x2 + dx2 * reach, y2 + dy2 * min(reach, 60.) if dy2 else y2, x2, y2, (*ink, edge), LINE)
        dl.add_circle_filled(x1, y1, 2.5, (*ink, 1.))
        dl.add_circle_filled(x2, y2, 2.5, (*ink, 1.))

    def band(self, dl, ox, oy, one, two, ink, lit=1.):
        """A band from the side of one place to the side of another, cut where it leaves their
        two views. A band whose one end is out of sight is fainter."""
        if one.seen() is None or two.seen() is None:
            lit *= FAR
        left, right = (one, two) if one.rect[0] <= two.rect[0] else (two, one)
        (l1, t1, r1, b1), (l2, t2, r2, b2) = left.rect, right.rect
        if r1 > l2:
            return                      # stacked views: the washes say it
        # The band runs between the views' facing edges, as high as both views together.
        x1, x2 = min(r1, left.clip[2]), max(l2, right.clip[0])
        top, bottom = min(left.clip[1], right.clip[1]), max(left.clip[3], right.clip[3])
        dl.push_clip_rect(x1 + ox, top + oy, x2 + ox, bottom + oy, True)
        try:
            reach = (x2 - x1) * REACH
            upper = bezier(x1, t1, x1 + reach, t1, x2 - reach, t2, x2, t2)
            lower = bezier(x1, b1, x1 + reach, b1, x2 - reach, b2, x2, b2)
            fill, edge = (*ink, BAND * lit), (*ink, EDGE * min(lit, 1.15))
            for at in range(STEPS):
                (ax, ay), (bx, by), (cx, cy), (ex, ey) = upper[at], upper[at + 1], lower[at + 1], lower[at]
                dl.add_quad_filled(ax + ox, ay + oy, bx + ox, by + oy, cx + ox, cy + oy, ex + ox, ey + oy, fill)
            dl.add_polyline([(px + ox, py + oy) for px, py in upper], edge, 0, 1.)
            dl.add_polyline([(px + ox, py + oy) for px, py in lower], edge, 0, 1.)
        finally:
            dl.pop_clip_rect()


def hue(at):
    """A colour for the `at`-th of many ribbons: hues a golden step apart, as bright as INK."""
    turn = (at * 0.61803398875) % 1. * 6.
    ramp = lambda shift: 0.25 + 1.0 * max(0., min(1., abs((turn + shift) % 6. - 3.) - 1.))
    return ramp(0.), ramp(4.), ramp(2.)


def apart(a, b):
    """How far apart two rects are, across first: the nearest pair of places is joined."""
    return max(b[0] - a[2], a[0] - b[2], 0.) * 4. + max(b[1] - a[3], a[1] - b[3], 0.)


def nearest(place, others):
    """The place of `others`, in another view, nearest to `place`."""
    return min((other for other in others if other.node != place.node), key=lambda other: apart(other.rect, place.rect), default=None)


def leave(a, b, narrow):
    """(x, y, dx, dy): the point a ribbon leaves the rect `a` at toward `b`, and its direction there."""
    la, ta, ra, ba = a
    lb, tb, rb, bb = b
    if narrow:
        # A word in a line: from its corner, along the edge between its line and the next one
        # toward the other place, so the ribbon runs between the lines before it turns away.
        right = (lb + rb) * .5 >= (la + ra) * .5
        return ra if right else la, ba if (tb + bb) * .5 >= (ta + ba) * .5 else ta, 1. if right else -1., 0.
    if ra <= lb:
        return ra, (ta + ba) * .5, 1., 0.
    if rb <= la:
        return la, (ta + ba) * .5, -1., 0.
    down = (tb + bb) * .5 >= (ta + ba) * .5
    return (la + ra) * .5, ba if down else ta, 0., 1. if down else -1.


def overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def bezier(x1, y1, x2, y2, x3, y3, x4, y4):
    """STEPS + 1 points of a cubic curve."""
    found = []
    for at in range(STEPS + 1):
        t = at / STEPS
        u = 1. - t
        a, b, c, d = u * u * u, 3. * u * u * t, 3. * u * t * t, t * t * t
        found.append((a * x1 + b * x2 + c * x3 + d * x4, a * y1 + b * y2 + c * y3 + d * y4))
    return found
