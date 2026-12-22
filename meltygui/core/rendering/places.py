"""Places: where a view shows a piece of data, and what data is at a point.

    place, node = cache.places.what(x, y)      # the data under a point of the surface
    spots = cache.places.where(place)          # every rectangle of the surface that shows it

Every `@gui` view answers both without code of its own. A `Place` is the lvalue behind a pixel:
`subject[keys...]`, the object that keeps the data (by identity) and the keys that lead into it,
with `span`, the characters `low .. high`, where the subject is a text. `Places` (one per surface)
draws what follows from the answers after the frame's views have run (`paint`, from
`RetainedGui.present`): the link between the thing under the pointer and every other view of it,
and the ribbons of a `Relation` between two subjects (a diff). No view body runs for it, nothing
is kept between frames but the place under the pointer, and with no input there is no frame.

Who answers, most specific first:

1. A view's `Mapper` (`maps`): what its body knows and its child views do not say. The editor maps
   characters to cells (view/common/editor_view.py), the collection the rows it has not declared
   and the branches that are closed (view/common/dict_view.py).
2. The call. A collection's rows carry their keys (`KeyPath`). Any other call is read where it
   is written: `draw_int(settings["height"])` shows `settings["height"]` and `gain(Mixer.gain)`
   shows `Mixer.gain`, by the argument expression in the caller's source (`argument`): a name that
   is a parameter of the calling view or a global, then constant keys and attributes. A view
   called with `key=` under a parent whose value is read by keys (core/rendering/keyed.py)
   shows `parent_value[key]`; any other view shows its value.
3. A subject's `Lens` (`lens`): one piece of data under two names. A `Scope` is keys of its file, a
   file's keys are characters of its text (model/tree_model.py).

What a mapper is asked, each in the view's own coordinates:

    what(view, x, y)            the Place at a point, or None
    where(view, place)          [(x, y, width, height, state)]: SHOWN, or INSIDE for a closed row or fold that holds it
    subjects(view)              the objects it shows, for relations between them
    sight(view, subject)        (low, high): the characters of `subject` in sight
    reveal(view, place, top)    bring the place into sight, `top` pixels below the view's corner
    caret(view)                 the Place the keyboard is at

The same answers say who shows an item that was edited: a view that returns an edit of
`container[key]` runs the other views of that container in the next frame (`Places.edited`), which
a caller otherwise says with `cache.invalidate(container)`.

Levers: `ENABLED`, `FOLLOW`, the colours and sizes below, `HOLD` (what brings the other side level
with the pointer while held), `SIMILAR` in model/diff_model.py (which texts are paired unasked).
Not here: a link across OS windows; a place inside a view that draws its own cells without child
views or a mapper (the whole view answers); an argument read from a local the caller computed
(`total = a + b; draw_float(total)` shows a number with no place); a subject a view copies before
it draws. Tests: tests/test_places.py. Costs: tests/benchmark_places.py.
"""
import ast
import linecache
import os
import sys
from bisect import bisect_left, bisect_right
from collections import deque, namedtuple
from enum import Enum
from inspect import Parameter
from itertools import islice
from time import monotonic

from meltygui.core.rendering.keyed import KeyPath, keyed

ABSENT = Parameter.empty         # what a view is called with when no value is passed (gui_prototype.py)

ENABLED = True                   # Lever: False asks nothing and draws nothing
FOLLOW = True                    # Lever: an edit of `container[key]` runs the other views of that container (`edited`)
LINK = (1., .74, .22)            # the link under the pointer
SAME = (.78, .82, .9)            # lines a relation pairs that do not differ
KINDS = {'change': (.42, .62, 1.), 'add': (.32, .82, .46), 'delete': (.96, .40, .36)}
FILL, EDGE, FAINT = .13, .95, .45        # a spot's fill, its outline, and the outline of one that only holds the place
BAND, WASH, LIT = .26, .07, .16          # a ribbon, the rows it joins, and those rows under the pointer
THICK = 2.                       # width of the link's line
ROUND = 3.                       # corner radius of a spot
CHANNEL = 30.                    # pixels a ribbon runs inside each view before it crosses to the other
STEPS = 14                       # segments of a ribbon's curve
MARK = 5.                        # size of the chevron where a place is out of sight
DOT = 3.                         # radius of the dot where a link arrives
WIDE = 240.                      # a spot wider than this is a row: filled more lightly
SEARCH = 4000                    # items looked through for an object shown under another root (`route`)
AGAIN = .5                       # seconds before an object that was not found under a root is looked for again
UNREAD = (None, None)
HOLD = ('key_alt', 2)            # what brings the other side level with the pointer while held: `io` flags, mouse buttons

SHOWN, ABOVE, BELOW, INSIDE = 'shown', 'above', 'below', 'inside'
# Values without an identity worth following: two fields that hold equal ones share nothing.
VALUES = (int, float, str, bytes, bool, type(None), tuple, frozenset, complex)
# What a call's argument expression is looked at for (`Places.declared`): values that are items of something.
WRITTEN = frozenset((*VALUES, list, dict, set))

Place = namedtuple('Place', 'subject keys span trail', defaults=((), None, ()))
Place.__doc__ = """`subject[keys...]`: the object that keeps the data, the keys from it to the data (() is the
subject itself), `span` the characters (low, high) where the subject is a text, and `trail`, the
((container, keys), ...) it was reached through, outermost first."""
Spot = namedtuple('Spot', 'node x y w h state')
Spot.__doc__ = """Where a view shows a place: the rectangle on the surface, cut to what is in sight. ABOVE and
BELOW: it is scrolled out, and the rectangle is the edge it left by."""

# Files whose frames stand between a view call and the code that wrote it (`Places.declared`).
# With relative styles on, every view call also passes a dispatcher (core/runtime/dispatch.py, whose
# code is named '<dispatcher of ...>') and the style engine.
DISPATCH = frozenset(os.path.normpath(os.path.join(os.path.dirname(__file__), name)) for name in (
    'gui_prototype.py', 'gui_any.py', 'gui_window_prototype.py', 'retained_gui_prototype.py',
    '../styling/relative_style.py', '../runtime/dispatch.py'))
SWAPPED = '<dispatcher'
ARGUMENTS = {}                   # (code, instruction) -> what `argument` read there
MAPPERS = {}                     # view function -> Mapper
LENSES = {}                      # type -> Lens
FOUND = {}                       # type -> the Lens of its nearest class, or None
PAIRERS = []                     # (type, pair(a, b) -> Relation or None)
RELATIONS = []                   # the relations an app declared (`relate`)


class Mapper:
    __slots__ = ('what', 'where', 'subjects', 'sight', 'reveal', 'caret')

    def __init__(self, what=None, where=None, subjects=None, sight=None, reveal=None, caret=None):
        self.what, self.where, self.subjects = what, where, subjects
        self.sight, self.reveal, self.caret = sight, reveal, caret


def maps(view, **verbs):
    """Say where `view` shows its data: the verbs in this module's text. One row per view."""
    definition = getattr(view, '__gui_definition__', None)
    MAPPERS[definition[0] if definition else view] = Mapper(**verbs)


class Lens:
    __slots__ = ('home', 'span', 'keys')

    def __init__(self, home=None, span=None, keys=None):
        self.home, self.span, self.keys = home, span, keys


def lens(kind, home=None, span=None, keys=None):
    """How a type's data is named elsewhere:

        home(subject, keys)     (subject, keys) under the object that keeps it (a Scope's file)
        span(subject, keys)     (low, high) characters of the value under `keys`, or None
        keys(subject, low)      (keys, low, high) of the innermost value at character `low`, or None
    """
    LENSES[kind] = Lens(home, span, keys)
    FOUND.clear()


def lens_for(kind):
    if kind in FOUND:
        return FOUND[kind]
    found = FOUND[kind] = next((LENSES[base] for base in kind.__mro__ if base in LENSES), None)
    return found


def pairs(kind, pair):
    """Two subjects of `kind` on one surface are asked for their relation: `pair(a, b)` returns a
    `Relation`, None (they have none) or False (not known yet: asked again)."""
    PAIRERS.append((kind, pair))


def relate(relation):
    """Draw `relation` wherever both its subjects are shown. A relation has `a`, `b`,
    `pairs()` -> [(a_low, a_high, b_low, b_high, kind)] in text order as the texts are now, and
    `across(subject, low, high)` -> (low, high, kind) in the other one."""
    RELATIONS.append(relation)
    return relation


def leaf(value):
    return value is None or isinstance(value, VALUES) or isinstance(value, Enum)


def argument(code, instruction):
    """(name, keys) the first argument of the call at `instruction` of `code` is read by, from the
    source: `draw_int(settings["height"])` is ('settings', ('height',)) and `gain(Mixer.gain)`
    ('Mixer', ('gain',)). None for anything that is no name followed by constant keys and
    attributes, and where the source is not at hand. Read once per call site."""
    site = code, instruction
    if site in ARGUMENTS:
        return ARGUMENTS[site]
    found = None
    try:
        first, last, column, end = next(islice(code.co_positions(), instruction // 2, None))
        lines = linecache.getlines(code.co_filename)[first - 1:last]
        lines[-1] = lines[-1].encode()[:end].decode()
        lines[0] = lines[0].encode()[column:].decode()
        call = ast.parse(''.join(lines), mode='eval').body
        part, keys = call.args[0], []
        while True:
            if isinstance(part, ast.Subscript) and isinstance(part.slice, ast.Constant):
                keys.append(part.slice.value)
            elif isinstance(part, ast.Attribute):
                keys.append(part.attr)
            else:
                break
            part = part.value
        if isinstance(part, ast.Name):
            found = part.id, tuple(reversed(keys))
    except (SyntaxError, LookupError, TypeError, ValueError, AttributeError, StopIteration, UnicodeError):
        pass
    ARGUMENTS[site] = found
    return found


def item(value, key):
    """`value[key]` or `value.key`, as its type is read (keyed.py), or ABSENT."""
    reader = keyed(value.__class__)
    try:
        if reader is not None:
            return reader.get(value, key)
        return getattr(value, key) if key.__class__ is str and hasattr(value, key) else value[key]
    except (LookupError, AttributeError, TypeError):
        return ABSENT


def home(subject, keys=()):
    """The Place of `subject[keys...]`: under the innermost object that keeps it."""
    keys, trail = tuple(keys), ()
    while True:
        found = lens_for(subject.__class__)
        if found is not None and found.home is not None:
            return Place(*found.home(subject, keys), None, trail)
        if not keys:
            break
        inner = item(subject, keys[0])
        if inner is ABSENT or leaf(inner):
            break
        trail += ((subject, keys),)
        subject, keys = inner, keys[1:]
    return Place(subject, keys, None, trail)


def route(root, target, budget=SEARCH):
    """The keys from `root` down to the object `target`, looked for by identity, nearest first.
    None when it is not among the first `budget` items."""
    if root is target:
        return ()
    queue, seen = deque([(root, ())]), {id(root)}
    while queue:
        value, path = queue.popleft()
        reader = keyed(value.__class__)
        if reader is None or lens_for(value.__class__) is not None:
            continue
        for key in reader.keys(value):
            budget -= 1
            if budget < 0:
                return None
            try:
                inner = reader.get(value, key)
            except (LookupError, AttributeError, TypeError):
                continue
            if inner is target:
                return path + (key,)
            if not leaf(inner) and id(inner) not in seen:
                seen.add(id(inner))
                queue.append((inner, path + (key,)))
    return None


def reach(place):
    """(low, high): the characters of a place in its subject's text as it is now, or None."""
    found = lens_for(place.subject.__class__)
    if place.keys and found is not None and found.span is not None:
        span = found.span(place.subject, place.keys)
        if span is not None:
            return span
    return place.span


def ident(place):
    return id(place.subject), place.keys


class View:
    """What a mapper is handed: one view of the surface."""
    __slots__ = ('cache', 'node')

    def __init__(self, cache, node):
        self.cache, self.node = cache, node

    value = property(lambda self: self.cache.invocations[self.node][0])
    state = property(lambda self: self.cache.states[self.node])
    size = property(lambda self: self.cache.graph.rect(self.node)[2:])


class Places:
    def __init__(self, cache):
        self.cache = cache
        self.keys = {}             # node -> the key its call carried (a KeyPath has the keys from the top)
        self.sites = {}            # node -> (code, instruction, globals) of the call that first declared it
        self.mapped = {}           # node -> Mapper
        self.held = {}             # node -> (value, key, parent's value, Place or None): what its call shows, while they stand
        self.index = {}            # ident -> {node}: the views that show a place by their call (`found`)
        self.placed = {}           # node -> (its call as it was read, the ident it is indexed under or None)
        self.under = {}            # node -> it is inside a mapped view, which answers for it
        self.routes = {}           # (id(root), id(target)) -> (keys or None, when it was looked for)
        self.auto = {}             # (id(a), id(b)) -> Relation or None: the pairs found on this surface
        self.focus = None          # (Place, node): the place attended to
        self.pointer = None        # the pointer as last looked at, with what it was looked at under
        self.typed = None          # the caret place last seen: a change of it takes the focus from the pointer
        self.asked = None          # what was last brought into sight (`HOLD`): asked once

    # --- declaration (RetainedGui) ---------------------------------------
    def declared(self, node, func, key, value):
        """A view was declared for the first time (or another function draws it now). Kept: its
        mapper, its key and, for a value that can be an item of something (a number, a text, a
        plain container), where its call is written. Lever of the mount cost: this runs once per
        view, and a frame walk costs about a microsecond, so a view of an object or of nothing
        keeps no site: its value is its place."""
        mapper = MAPPERS.get(func)
        if mapper is not None:
            self.mapped[node] = mapper
        elif node in self.mapped:
            del self.mapped[node]
        if key.__class__ is KeyPath:
            self.keys[node] = key           # a collection's row: its keys say everything
            return
        if key is not ABSENT:
            self.keys[node] = key
        if value.__class__ not in WRITTEN and not isinstance(value, Enum):
            return
        # Where the call is written: the first frame above the framework's own dispatch.
        frame = sys._getframe(2)
        name = frame.f_code.co_filename
        while name in DISPATCH or name.startswith(SWAPPED):
            frame = frame.f_back
            if frame is None:
                return
            name = frame.f_code.co_filename
        self.sites[node] = frame.f_code, frame.f_lasti, frame.f_globals

    def retire(self, node):
        self.keys.pop(node, None)
        self.sites.pop(node, None)
        self.mapped.pop(node, None)
        self.held.pop(node, None)
        self.under.pop(node, None)
        was = self.placed.pop(node, None)
        if was is not None and was[1] is not None:
            self.index[was[1]].discard(node)

    def edited(self, node):
        """A view returned an edit of an item kept in a container (`container[key]`): every other view
        of that container, or of one that holds it, runs in the next frame, when the edit has been
        written. What no caller has to say with `cache.invalidate(container)`. A subject with a lens
        (a Source) wakes its own readers."""
        cache = self.cache
        place = self.shows(node) if FOLLOW else None
        if place is None or not place.keys or lens_for(place.subject.__class__) is not None:
            return
        above, at = set(), node
        while at:
            above.add(at)
            at = cache.graph.parent(at)
        for other in list(cache.invocations):
            if other in above:
                continue
            shown = self.shows(other)
            if shown is not None and not shown.keys and self.path(place, shown.subject) is not None:
                cache.wake_next(other)

    def close(self):
        self.keys.clear()
        self.sites.clear()
        self.mapped.clear()
        self.held.clear()
        self.index.clear()
        self.placed.clear()
        self.routes.clear()
        self.auto.clear()
        self.focus = self.cache = None

    # --- what -------------------------------------------------------------
    def shows(self, node):
        """The Place a view shows by how it was called, or None."""
        cache = self.cache
        call = cache.invocations.get(node)
        if call is None:
            return None
        value, key = call[0], self.keys.get(node, ABSENT)
        parent = cache.graph.parent(node)
        above = cache.invocations.get(parent) if parent else None
        root = above[0] if above is not None and above[0] is not ABSENT and not leaf(above[0]) else ABSENT
        held = self.held.get(node)
        if held is not None and held[0] is value and held[1] is key and held[2] is root:
            return held[3]
        place = None
        if key.__class__ is KeyPath:
            if root is not ABSENT:
                place = home(root, key.parts)
        else:
            place = self.written(node, value, parent, root)
            if place is None and root is not ABSENT and key is not ABSENT:
                # A plain key names an item only where the parent's value has that item under it.
                inner = item(root, key)
                if inner is not ABSENT and (inner is value or (leaf(inner) and inner == value)):
                    place = home(root, (key,))
        if place is None and value is not ABSENT and not leaf(value):
            place = home(value)
        self.held[node] = value, key, root, place
        return place

    def written(self, node, value, parent, root):
        """The Place a call's own argument expression names (`argument`): keys of the parent's
        value where it starts at the parent's first parameter, else of the global of that name.
        Only while the value passed is still what stands there."""
        site = self.sites.get(node)
        found = argument(site[0], site[1]) if site is not None else None
        if found is None or not found[1]:
            return None
        name, keys = found
        record = self.cache.records.get(parent) if parent else None
        call = self.cache.invocations.get(parent) if parent else None
        if record is None or call is None or name != next(iter(record[2].__code__.co_varnames[:1]), None):
            # Another parameter of the calling view as it was passed, else the global of that name.
            # (A local the body computed is not at hand once it has returned: such a call shows its value.)
            root = call[1].get(name, ABSENT) if call is not None and name in call[1] else site[2].get(name, ABSENT)
        inner = root
        for key in keys:
            if inner is ABSENT or leaf(inner):
                return None
            inner = item(inner, key)
        if inner is ABSENT or not (inner is value or (leaf(inner) and inner == value)):
            return None
        return home(root, keys)

    def what(self, x, y):
        """(Place, node) of the data under a point of the surface, or None."""
        cache = self.cache
        _, hits = cache.graph.hits(x, y)
        for node, left, top in hits:
            mapper = self.mapped.get(node)
            if mapper is not None and mapper.what is not None:
                place = mapper.what(View(cache, node), x - left, y - top)
                if place is not None:
                    return self.refine(place), node
                break
        for node, _, _ in hits:
            place = self.shows(node)
            if place is not None:
                return place, node
        return None

    def refine(self, place):
        """A character of a text is the innermost value that holds it, where the text's lens knows one."""
        if place.keys or place.span is None:
            return place
        found = lens_for(place.subject.__class__)
        inner = found.keys(place.subject, place.span[0]) if found is not None and found.keys is not None else None
        return place if inner is None else place._replace(keys=inner[0], span=inner[1:])

    # --- where ------------------------------------------------------------
    def path(self, place, root):
        """The keys under a view's value `root` that lead to `place`. () when `root` is inside the
        place: all of it shows it. None when `root` does not hold it."""
        base = home(root)
        if base.subject is place.subject:
            if place.keys[:len(base.keys)] == base.keys:
                return place.keys[len(base.keys):]
            return () if base.keys[:len(place.keys)] == place.keys else None
        if base.keys or leaf(base.subject):
            return None
        for container, keys in place.trail:
            if container is base.subject:
                return keys
        # Under another root: looked for by identity. A route found is good while it still leads
        # there; one not found is looked for again after `AGAIN` seconds, not in every frame.
        pair = id(base.subject), id(place.subject)
        found, when = self.routes.get(pair, (None, -AGAIN))
        if found is not None:
            inner = base.subject
            for key in found:
                inner = item(inner, key) if inner is not ABSENT and not leaf(inner) else ABSENT
            if inner is not place.subject:
                found, when = None, -AGAIN
        if found is None and monotonic() - when >= AGAIN:
            if len(self.routes) > 4096:
                self.routes.clear()         # (ids of objects long gone)
            found = route(base.subject, place.subject)
            self.routes[pair] = found, monotonic()
        return None if found is None else found + place.keys

    def found(self):
        """ident -> {node} of the views that show a place by their call, outside every mapped view.
        Only the views whose call changed since they were read are read again, and the views
        inside them: one pass of identity checks over the surface, then the cost of what changed."""
        cache, placed, index = self.cache, self.placed, self.index
        invocations = cache.invocations
        changed = [node for node, call in invocations.items() if placed.get(node, UNREAD)[0] is not call]
        if not changed:
            return index
        mapped, under, parent, info = self.mapped, self.under, cache.graph.parent, cache.graph.info
        work = set(changed)
        for node in changed:
            # A new value may be the container its children's keys are read in.
            if not leaf(invocations[node][0]) and cache.graph.has_children(node):
                work.update(info(node)['children'])
        for node in work:
            call = invocations.get(node)
            if call is None:
                continue
            was = placed.get(node)
            if was is not None and was[1] is not None:
                index[was[1]].discard(node)
            inside = under.get(node)
            if inside is None:
                # (A mapped view answers for everything under it. A view's ancestors never change.)
                at = parent(node)
                while at and at not in mapped and at not in under:
                    at = parent(at)
                inside = under[node] = bool(at) and (at in mapped or under[at])
            place = None if inside or node in mapped else self.shows(node)
            where = ident(place) if place is not None else None
            placed[node] = call, where
            if where is not None:
                index.setdefault(where, set()).add(node)
        return index

    def spot(self, node, x, y, w, h, state=SHOWN):
        """A view's rectangle on the surface, cut to what its ancestors leave in sight."""
        graph = self.cache.graph
        left, top = graph.origin(node)
        x, y = x + left, y + top
        low, high, right, bottom = graph.clip_rect(node)
        if y + h <= high:
            return Spot(node, max(x, low), high, max(min(x + w, right) - max(x, low), 0.), 0., ABOVE)
        if y >= bottom:
            return Spot(node, max(x, low), bottom, max(min(x + w, right) - max(x, low), 0.), 0., BELOW)
        x, y, far, end = max(x, low), max(y, high), min(x + w, right), min(y + h, bottom)
        return Spot(node, x, y, max(far - x, 0.), end - y, state)

    def where(self, place):
        """Every Spot of the surface that shows `place`: the views that show it, else those that
        show what holds it."""
        cache, spots = self.cache, []
        for node, mapper in self.mapped.items():
            if mapper.where is not None and node in cache.records:
                for found in mapper.where(View(cache, node), place):
                    spots.append(self.spot(node, *found))
        index = self.found()
        exact = index.get(ident(place), ())
        for node in exact:
            spots.append(self.spot(node, 0., 0., *cache.graph.rect(node)[2:]))
        # What holds it, nearest first: a row that is closed, a view of the whole container.
        holders = [(place.subject, ())] if place.keys else []
        holders += [(container, ()) for container, _ in reversed(place.trail)]
        parent = cache.graph.parent
        above = set()
        for node in exact:
            while node:
                above.add(node)
                node = parent(node)
        for holder in holders:
            for node in index.get((id(holder[0]), holder[1]), ()):
                if node not in above:
                    spots.append(self.spot(node, 0., 0., *cache.graph.rect(node)[2:], INSIDE))
                    while node:
                        above.add(node)
                        node = parent(node)
        return spots

    # --- relations ----------------------------------------------------------
    def subjects(self):
        """[(subject, node, mapper)] of what the mapped views of the surface show."""
        cache, shown = self.cache, []
        for node, mapper in self.mapped.items():
            if mapper.subjects is not None and node in cache.records:
                shown.extend((subject, node, mapper) for subject in mapper.subjects(View(cache, node)))
        return shown

    def relations(self, shown):
        """The relations between the subjects in `shown`: the app's, and the ones their types pair."""
        by = {}
        for subject, _, _ in shown:
            by.setdefault(id(subject), subject)
        found = [relation for relation in RELATIONS if id(relation.a) in by and id(relation.b) in by]
        declared = {(id(relation.a), id(relation.b)) for relation in found}
        subjects = list(by.values())
        for at, a in enumerate(subjects):
            for b in subjects[at + 1:]:
                pair = id(a), id(b)
                if pair in declared or pair[::-1] in declared:
                    continue
                if pair not in self.auto:
                    made = None
                    for kind, test in PAIRERS:
                        if isinstance(a, kind) and isinstance(b, kind):
                            made = test(a, b)
                            if made is not None:
                                break
                    if made is False:
                        continue        # not known yet (a text still loading): asked again
                    self.auto[pair] = made
                if self.auto[pair] is not None:
                    found.append(self.auto[pair])
        return found

    def across(self, place, found):
        """[(Place, kind)] of what `place` is paired with in other subjects."""
        span = reach(place)
        if span is None:
            return []
        others = []
        for relation in found:
            if relation.a is place.subject or relation.b is place.subject:
                other = relation.b if relation.a is place.subject else relation.a
                low, high, kind = relation.across(place.subject, *span)
                others.append((self.refine(Place(other, (), (low, high))), kind))
        return others

    # --- the frame ----------------------------------------------------------
    def attend(self, x, y, io):
        """The (Place, node) attended to: under the pointer, held while a button is down (a value
        being dragged), or at the caret once it moves without the pointer."""
        cache = self.cache
        caret = None
        node = cache.focus.keyboard
        while node and node not in self.mapped:
            node = cache.graph.parent(node) if cache.graph.contains(node) else 0
        mapper = self.mapped.get(node) if node else None
        if mapper is not None and mapper.caret is not None and node in cache.records:
            caret = mapper.caret(View(cache, node))
        at = None if caret is None else (ident(caret), caret.span)
        pointer = (x, y, cache.executor.runs, cache.origin)
        down = io.mouse_down[0] or io.mouse_down[1]
        if at != self.typed and self.typed is not None and at is not None and self.pointer is not None \
                and pointer[:2] == self.pointer[:2]:
            self.focus = self.refine(caret), node
        elif down and self.focus is not None:
            pass
        elif pointer != self.pointer and (self.focus is not None or (self.pointer is not None and pointer[:2] != self.pointer[:2])):
            # A link starts when the pointer moves, never under one that rests (a window that opens
            # under it); once there is one it follows what the views draw.
            self.focus = self.what(x, y) if x >= 0. and y >= 0. else None
        self.typed, self.pointer = at, pointer
        return self.focus

    def paint(self, dl, origin):
        """Draw the relations between the subjects shown and the link of the place attended to.
        Called once a frame after the views ran: every answer is of this frame's layout."""
        if not ENABLED or (not self.mapped and not self.keys and not self.focus):
            return
        cache = self.cache
        io = cache.imgui.get_io()
        x, y = cache.imgui.get_mouse_pos()
        x, y = x - origin[0], y - origin[1]
        shown = self.subjects()
        found = self.relations(shown) if len(shown) > 1 else []
        focus = self.attend(x, y, io)
        lit = None
        if focus is not None and found:
            span = reach(focus[0])
            lit = (focus[0].subject, span) if span is not None else None
        for relation in found:
            self.ribbons(dl, origin, relation, shown, lit)
        hold = any(io.mouse_down[key] if key.__class__ is int else getattr(io, key, False) for key in HOLD)
        if not hold and self.asked is not None:
            # The gesture is over: what it opened on the way was closed as it went, where it stopped stays.
            self.asked = None
            for node, mapper in self.mapped.items():
                if mapper.reveal is not None and node in cache.records:
                    mapper.reveal(View(cache, node), None, 0.)
        if focus is not None:
            self.link(dl, origin, focus, found, hold)

    def ribbons(self, dl, origin, relation, shown, lit):
        """The pairs of `relation` in sight of a view of either subject: their rows washed in both
        and a band between them."""
        cache = self.cache
        a, b = relation.a, relation.b
        sides = [[(node, mapper) for subject, node, mapper in shown if subject is side] for side in (a, b)]
        if not sides[0] or not sides[1]:
            return
        found = relation.pairs()
        if not found:
            return
        # The pairs with an end in sight of some view: a bisection per view, whatever the size of the texts.
        picked = set()
        for side, views in enumerate(sides):
            lows = [pair[side * 2] for pair in found]
            for node, mapper in views:
                sight = mapper.sight(View(cache, node), (a, b)[side]) if mapper.sight is not None else None
                if sight is None:
                    picked.update(range(len(found)))
                    continue
                first = max(bisect_left(lows, sight[0]) - 1, 0)
                last = bisect_right(lows, sight[1])
                picked.update(range(first, last))
        for at in sorted(picked):
            a_low, a_high, b_low, b_high, kind = found[at]
            color = KINDS.get(kind, LINK)
            glow = lit is not None and ((lit[0] is a and a_low <= lit[1][0] < max(a_high, a_low + 1))
                                        or (lit[0] is b and b_low <= lit[1][0] < max(b_high, b_low + 1)))
            ends = []
            for (subject, low, high), views in zip(((a, a_low, a_high), (b, b_low, b_high)), sides):
                place = Place(subject, (), (low, high))
                spots = []
                for node, mapper in views:
                    for rect in mapper.where(View(cache, node), place):
                        spots.append(self.spot(node, *rect))
                ends.append(spots)
            for spots in ends:
                for spot in spots:
                    if spot.state in (SHOWN, INSIDE):
                        self.wash(dl, origin, spot, color, LIT if glow else WASH)
            for here in ends[0]:
                for there in ends[1]:
                    if here.node != there.node and not (here.state == there.state and here.state in (ABOVE, BELOW)):
                        self.band(dl, origin, here, there, color, BAND * (1.6 if glow else 1.))

    def link(self, dl, origin, focus, found, hold):
        """The place attended to: its spot here, every other spot that shows it and the line between.
        What a relation pairs it with is drawn in the pair's colour; lines that are the same in
        both texts faintly, and a pair that differs not at all: its ribbon is lit instead."""
        cache = self.cache
        place, node = focus
        if not cache.graph.contains(node):
            self.focus = None
            return
        spots = self.where(place)
        here = [spot for spot in spots if self.within(spot.node, node)]
        there = [(spot, LINK) for spot in spots if not self.within(spot.node, node)]
        places = [place]
        for other, kind in self.across(place, found):
            places.append(other)
            if kind is None or other.keys:
                there.extend((spot, KINDS.get(kind, SAME)) for spot in self.where(other))
        if not here:
            here = [self.spot(node, 0., 0., *cache.graph.rect(node)[2:])]
        start = min(here, key=lambda spot: (spot.state != SHOWN, spot.w * spot.h))
        if hold:
            self.bring(places, node, start.y)
        if not there:
            return
        faint = all(color is SAME for _, color in there)
        for spot in here:
            self.box(dl, origin, spot, SAME if faint else LINK)
        for spot, color in there:
            self.box(dl, origin, spot, color)
            self.line(dl, origin, start, spot, color)

    def within(self, node, ancestor):
        graph = self.cache.graph
        while node:
            if node == ancestor:
                return True
            node = graph.parent(node)
        return False

    def bring(self, places, node, y):
        """`HOLD` is down: every other view that can show one of `places` brings it level with
        `y`, the top of the spot attended to. Asked once per place and height."""
        cache = self.cache
        asked = (tuple(ident(place) for place in places), round(y))
        if asked == self.asked:
            return
        self.asked = asked
        for other, mapper in list(self.mapped.items()):
            if mapper.reveal is None or other not in cache.records or self.within(node, other):
                continue
            top = y - cache.graph.origin(other)[1]
            for place in places:
                if mapper.reveal(View(cache, other), place, top):
                    if cache.request_frame:
                        cache.request_frame()
                    break

    # --- drawing ------------------------------------------------------------
    def wash(self, dl, origin, spot, color, alpha):
        x, y = spot.x + origin[0], spot.y + origin[1]
        if spot.h < 1.:
            dl.add_rect_filled(x, y - 1., x + spot.w, y + 1., (*color, min(alpha * 6., 1.)))
        else:
            dl.add_rect_filled(x, y, x + spot.w, y + spot.h, (*color, alpha))

    def box(self, dl, origin, spot, color):
        """A spot: framed where the place is, a thinner frame where only what holds it is (a closed
        row, a fold), a chevron on the edge it was scrolled out by."""
        x, y = spot.x + origin[0], spot.y + origin[1]
        strong = 1. if color is not SAME else .5
        if spot.state in (ABOVE, BELOW):
            middle, way = x + min(spot.w * .5, 40.), 1. if spot.state == ABOVE else -1.
            dl.add_triangle_filled(middle - MARK, y + way * (MARK + 3.), middle + MARK, y + way * (MARK + 3.),
                                   middle, y + way * 3., (*color, EDGE * strong))
            return
        left, top, right, bottom = x - 1., y - 1., x + spot.w + 1., y + max(spot.h, 2.) + 1.
        if spot.state == INSIDE:
            dl.add_rect(left, top, right, bottom, (*color, FAINT * strong), ROUND, 0, 1.)
            return
        # (A whole row is filled more lightly than a literal: what is in it stays readable.)
        dl.add_rect_filled(left, top, right, bottom, (*color, FILL * strong * (1. if spot.w < WIDE else .3)), ROUND)
        dl.add_rect(left, top, right, bottom, (*color, EDGE * strong), ROUND, 0, 1.5 if color is not SAME else 1.)

    def ends(self, here, there):
        """Where a line or band leaves `here` and enters `there`: the facing sides, by the larger gap."""
        if there.x >= here.x + here.w:
            return here.x + here.w, there.x, True
        if here.x >= there.x + there.w:
            return here.x, there.x + there.w, True
        return (here.y + here.h, there.y, False) if there.y >= here.y else (here.y, there.y + there.h, False)

    def line(self, dl, origin, here, there, color):
        """The link between two spots. Beside one another, each end runs under its own row to the
        facing edge of its view, `CHANNEL` inside it, and the curve crosses between the views: what
        is written beside a literal is underlined, never struck through."""
        start, end, across = self.ends(here, there)
        ox, oy = origin
        strong = 1. if color is not SAME else .45
        ink, shade = (*color, EDGE * strong), (0., 0., 0., .35 * strong)
        thick = THICK if color is not SAME else 1.
        if across:
            way = 1. if end >= start else -1.
            clip = self.cache.graph.clip_rect
            runs = []
            for spot, at, leaves in ((here, start, True), (there, end, False)):
                left, _, right, _ = clip(spot.node)
                # A row that fills its view is met in its middle; a literal is underlined to the view's edge.
                y = spot.y + (spot.h + 1. if spot.w < WIDE and spot.h else spot.h * .5)
                edge = (right - CHANNEL if way > 0. else left + CHANNEL) if leaves else (left + CHANNEL if way > 0. else right - CHANNEL)
                turn = edge if (edge - at) * way * (1. if leaves else -1.) > 0. and spot.w < WIDE else at
                runs.append((at + ox, turn + ox, y + oy))
            (x0, t0, y0), (x1, t1, y1) = runs
            bend = max(abs(t1 - t0) * .5, 16.) * way
            points = (t0, y0, t0 + bend, y0, t1 - bend, y1, t1, y1)
            for width, paint in ((thick + 2.5, shade), (thick, ink)):
                if t0 != x0:
                    dl.add_line(x0, y0, t0, y0, paint, width)
                dl.add_bezier_cubic(*points, paint, width)
                if t1 != x1:
                    dl.add_line(t1, y1, x1, y1, paint, width)
            x, y = x1, y1
        else:
            bend = max(abs(end - start) * .5, 24.) * (1. if end >= start else -1.)
            x0, x = here.x + min(here.w * .5, 60.) + ox, there.x + min(there.w * .5, 60.) + ox
            y = end + oy
            points = (x0, start + oy, x0, start + bend + oy, x, y - bend, x, y)
            dl.add_bezier_cubic(*points, shade, thick + 2.5)
            dl.add_bezier_cubic(*points, ink, thick)
        # Where it arrives: a dot on the place, a ring on what only holds it.
        if there.state == SHOWN:
            dl.add_circle_filled(x, y, DOT, ink)
        elif there.state == INSIDE:
            dl.add_circle(x, y, DOT, ink, 0, 1.5)

    def band(self, dl, origin, here, there, color, alpha):
        """A ribbon between two rows of different views. It starts `CHANNEL` inside the view it
        leaves and ends on the edge of the rows it enters: over a gutter, never over the text."""
        start, end, across = self.ends(here, there)
        if not across:
            return self.line(dl, origin, here, there, color)
        ox, oy = origin
        way = 1. if end >= start else -1.
        x0, x1 = start - way * min(CHANNEL, here.w) + ox, end + ox
        top0, low0, top1, low1 = here.y + oy, here.y + here.h + oy, there.y + oy, there.y + there.h + oy
        if low0 - top0 < 2.:
            top0, low0 = top0 - 1., top0 + 1.
        if low1 - top1 < 2.:
            top1, low1 = top1 - 1., top1 + 1.
        fill = (*color, alpha)
        last = None
        for step in range(STEPS + 1):
            t = step / STEPS
            ease = t * t * (3. - 2. * t)
            x = x0 + (x1 - x0) * t
            top, low = top0 + (top1 - top0) * ease, low0 + (low1 - low0) * ease
            if last is not None:
                dl.add_quad_filled(last[0], last[1], x, top, x, low, last[0], last[2], fill)
            last = x, top, low
