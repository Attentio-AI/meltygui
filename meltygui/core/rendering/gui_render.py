"""`Render`: what a surface drew, as data a view can read. Experimental (links between views).

    render = cache.render                    # of the surface the running view is on
    for kind, a, b in render.read():         # the links to show now; the view runs again when they change
        ...                                  # a.rect, b.rect: where each end is, in the root's space

A render already knows where every view is (the graph), what it was called with (`invocations`)
and, for a collection's rows, the keys that lead to each item (`KeyPath`, keyed.py). That is
enough to say where an item is shown, with no word from the view that shows it:

    paths       node -> keys      a row's view: the item at those keys of its collection's value
    sites       node -> call      any other view: what its call spelled its value as, read from
                                  the caller's code when asked (`draw_int(settings["height"])`: call_site.py)
    guides      node -> guide     a view that draws its value's parts itself (a text): it says
                                  where a part is, `guide.where(part)`, and what is under a point,
                                  `guide.at(x, y)` (RetainedGui.shows)
    declared    relations a view's body declared with `link(relation)`: pairs of names (a diff)

Nothing is copied out of the views. A place is resolved when it is asked for, from the graph's
geometry as it is then: a view that was replayed at another position, scrolled or cut off by a
pane is answered where it is now, and one that retired is gone. What a view shows is named by its
model (named.py), so two places with a name in common are the same thing: `links` pairs them.

Who reads this must run after what it reads. The surface's own overlay (view/common/links_view.py)
is drawn after `present`, from this frame's geometry. A retained view that reads (`read`) is
compared again where the frame's tree has run (`settle`) and runs again when its answer differs:
in this frame if it has not run in it, else in the next (no body runs twice in a frame).

Levers: `ALL` (the modifier that shows every link), `links` (what is paired).
"""
from collections import namedtuple

from meltygui.core.rendering.call_site import spoken
from meltygui.core.rendering.gui_prototype import ABSENT, FILLED, _window
from meltygui.core.rendering.keyed import keyed
from meltygui.core.rendering.named import Span, names

# Where a thing is shown: the view, the name it is shown under, its rectangle (x, y, width, height)
# in the root's space and the rectangle its view lets show (left, top, right, bottom).
Place = namedtuple('Place', 'node obj part rect clip')
# Two places that show the same thing ('same'), or that a declared relation pairs (its own kind).
Link = namedtuple('Link', 'kind a b')

SCALARS = (str, int, float, bool, type(None))
ALL = 'key_alt'          # the io modifier held to see every link, not only the pointer's
PASSED = object()        # `Render.said`: the caller's own value, handed on whole


def link(relation):
    """Declare a relation from a view's body (or an immediate root's): `relation.pairs()` gives
    [(kind, (object, part), (object, part))], and each pair whose two ends are on the surface is
    linked. A diff of two sources is one (model/changes_model.py). It holds while the declaring
    view lives; an immediate root declares it on every frame."""
    window = _window.get()
    if window is not None:
        window.cache.render.declare(relation)


def called(found):
    """The names `found` as a set to look up in: the objects by identity."""
    return {(id(obj), part) for obj, part in found}


class Render:
    def __init__(self, cache):
        self.cache = cache
        self.paths = {}          # node -> the keys from its collection's value to the item it shows
        self.sites = {}          # node -> the call that declared it (call_site.py): what its value was spelled as
        self.index = {}          # (id of object, part) -> [(node, names)]: `rows` by name
        self.guides = {}         # node -> (object, guide): a view that places the parts of its value itself
        self.declared = {}       # id(relation) -> (relation, declaring node; 0: an immediate root)
        self.readers = {}        # retained view -> the signature of what `read` answered it
        self.keyed = None        # (runs, [(node, names)]): the rows' names, kept until a view runs
        self.sticky = None       # `attention` as last found: kept while a button is held
        self.last = None         # where the pointer was when `attention` last looked
        self.typing = False      # a key came since the pointer last moved: the keyboard's thing leads
        self.everything = False  # Lever: show every link, as while `ALL` is held

    def active(self):
        return bool(self.paths or self.guides or self.declared or self.sites)

    # --- what the views left ---------------------------------------------
    def retire(self, node):
        self.paths.pop(node, None)
        self.sites.pop(node, None)
        self.guides.pop(node, None)
        self.readers.pop(node, None)
        if self.declared:
            self.declared = {key: found for key, found in self.declared.items() if found[1] != node}

    def close(self):
        """The surface closes: nothing of its views is held, and no cycle with the cache is left."""
        for held in (self.paths, self.sites, self.index, self.guides, self.declared, self.readers):
            held.clear()
        self.keyed = self.sticky = self.cache = None

    def begin(self):
        """A frame's tree begins: what an immediate root declared is declared again by its body."""
        if self.declared:
            self.declared = {key: found for key, found in self.declared.items() if found[1]}

    def declare(self, relation):
        stack = self.cache.stack
        self.declared[id(relation)] = (relation, stack[-1] if stack else 0)

    # --- places ----------------------------------------------------------
    def box(self, node):
        """(rect, clip) of a view in the root's space, as the graph has it now."""
        graph = self.cache.graph
        x, y = graph.origin(node)
        _, _, width, height = graph.rect(node)
        return (x, y, width, height), graph.clip_rect(node)

    def said(self, node, parent, call):
        """(root, keys) of the item a view's own call spelled as its value (call_site.py):
        `draw_int(input_value["height"])` in a view's body is 'height' of that view's value, as it
        is now. PASSED: the caller's whole value, handed on. None: not spelled as an item."""
        found = self.sites.get(node)
        if found is None:
            return None
        code, offset, known = found
        spelled = spoken(code, offset)
        if spelled is None:
            del self.sites[node]            # not an item of anything: never asked again
            return None
        name, keys = spelled
        if name in code.co_varnames:
            # A local of the caller: known when the caller is the view above and the name is one of its arguments.
            record = self.cache.records.get(parent)
            if record is None or record[2].__code__ is not code or call is None:
                return None
            if name == code.co_varnames[0] and code.co_argcount + code.co_kwonlyargcount and name not in FILLED:
                return (call[0], keys) if keys else PASSED
            if name not in call[1]:
                return None
            root = call[1][name]
        elif name in known:
            root = known[name]
        else:
            return None
        if not keys:
            del self.sites[node]            # a whole object, not an item of one
            return None
        return root, keys

    def item(self, node, deep=8):
        """(holder, key) of the item a view shows: the container that holds it and its key there,
        read from the values as they are now. A collection's row has the keys from its
        collection's value (`paths`), any other view what its call spelled (`said`). None: no item."""
        cache = self.cache
        parent = cache.graph.parent(node)
        call = cache.invocations.get(parent)
        parts = self.paths.get(node)
        if parts is not None:
            root = call[0] if call is not None else ABSENT
        else:
            found = self.said(node, parent, call)
            if found is PASSED:
                return self.item(parent, deep - 1) if deep else None
            if found is None:
                return None
            root, parts = found
        if root is ABSENT or type(root) in SCALARS:
            return None
        holder = root
        try:
            for key in parts[:-1]:
                reader = keyed(holder.__class__)
                if reader is not None:
                    holder = reader.get(holder, key)
                else:
                    holder = getattr(holder, key) if key.__class__ is str and hasattr(holder, key) else holder[key]
        except (LookupError, AttributeError, TypeError):
            return None
        return holder, parts[-1]

    def rows(self):
        """[(node, names)] of every view that shows an item. Kept, with `index` (name -> those
        views), until a view runs: a model that changed ran one."""
        runs = self.cache.executor.runs
        if self.keyed is None or self.keyed[0] != runs:
            found, index = [], {}
            graph, calls = self.cache.graph, self.cache.invocations
            for node in (*self.paths, *self.sites):
                if node not in self.paths:
                    # A view that hands its caller's value on shows what the caller shows: the caller stands for both.
                    parent = graph.parent(node)
                    if self.said(node, parent, calls.get(parent)) is PASSED:
                        continue
                item = self.item(node)
                if item is not None:
                    known = names(*item)
                    found.append((node, known))
                    for obj, part in known:
                        index.setdefault((id(obj), part), []).append((node, known))
            self.keyed, self.index = (runs, found), index
        return self.keyed[1]

    def where(self, found, skip=None):
        """Every place that shows a thing named `found` ([(object, part)]): the views of items
        named alike and, for a part a guide can place, where its view has it."""
        places, seen = [], {skip}
        while skip:
            # (The views around `skip` are the same place, not another one.)
            skip = self.cache.graph.parent(skip)
            seen.add(skip)
        self.rows()
        for obj, part in found:
            for node, known in self.index.get((id(obj), part), ()):
                if node not in seen:
                    seen.add(node)
                    places.append(Place(node, *known[0], *self.box(node)))
        for node, (obj, guide) in self.guides.items():
            for owner, part in found:
                if owner is obj:
                    (x, y, _, _), clip = self.box(node)
                    for left, top, width, height in guide.where(part):
                        places.append(Place(node, obj, part, (x + left, y + top, width, height), clip))
        return places

    def seat(self, node):
        """The nearest view at or above `node` that shows a thing with a name: an item's, or one with a guide."""
        cache = self.cache
        while node and node in cache.records:
            if node in self.paths or node in self.guides or (node in self.sites and self.item(node) is not None):
                return node
            node = cache.graph.parent(node)
        return None

    def named(self, node, point):
        """(view, row, part) of what the view `node` shows: a row's view its item (`row` is itself).
        A view with a guide shows `point`, a part its guide gave: named by the innermost row item
        that holds it (the rows are what names things), else by the part itself, which another
        view that draws the same object may know. None: nothing with a name."""
        if node not in self.guides:
            return node, node, None
        if point is None:
            return None
        obj, spot = self.guides[node][0], point.__class__ is Span
        row = size = None
        for other, known in self.rows():
            for owner, part in known:
                if owner is not obj:
                    continue
                if spot and part.__class__ is Span and part.holds(point):
                    if size is None or part.high - part.low < size:
                        row, size = other, part.high - part.low
                elif part == point:
                    row, size = other, 0
        if row is not None:
            return node, row, None
        return None if spot else (node, None, point)

    def attention(self):
        """(view, row, part) of the thing the user is on, or None. Where the pointer is; after a key,
        where the keyboard is (a text's caret: `guide.caret()`), until the pointer moves again.
        Held from a press to the release, so a drag keeps its link wherever the pointer goes."""
        cache = self.cache
        router, sample = cache.imgui_input, cache.imgui_input.sample
        if sample is None:
            return None
        if any(sample[1]) and self.sticky is not None and all(
                node is None or node in cache.records for node in self.sticky[:2]):
            return self.sticky
        if sample[0] != self.last:
            self.last, self.typing = sample[0], False
        elif router.text or any(sample[2]):
            self.typing = True
        found = None
        node = self.seat(cache.focus.keyboard) if self.typing else None
        if node is not None:
            caret = getattr(self.guides[node][1], 'caret', None) if node in self.guides else None
            found = self.named(node, caret() if caret is not None else None)
        if found is None:
            node = self.seat(router.mouse_owner)
            if node is not None:
                point = None
                if node in self.guides:
                    left, top = cache.graph.origin(node)
                    point = self.guides[node][1].at(sample[0][0] - cache.origin[0] - left,
                                                    sample[0][1] - cache.origin[1] - top)
                found = self.named(node, point)
        self.sticky = found
        return found

    def pointer(self):
        """(place, names) of the thing the user is on (`attention`), as it is named and placed now, or None."""
        found = self.attention()
        if found is None:
            return None
        node, row, part = found
        if row is None:
            known = [(self.guides[node][0], part)]
        else:
            item = self.item(row) if row in self.paths or row in self.sites else None
            if item is None:
                return None
            known = names(*item)
        return self.place(node, known), known

    def place(self, node, found):
        """The place of the thing named `found` in the view `node`: the row itself, or where its guide has the part."""
        if node not in self.guides:
            return Place(node, *found[0], *self.box(node))
        obj, guide = self.guides[node]
        (x, y, _, _), clip = self.box(node)
        for owner, part in found:
            if owner is obj:
                for left, top, width, height in guide.where(part):
                    return Place(node, obj, part, (x + left, y + top, width, height), clip)
        return None

    def reveal(self, place):
        """Bring a place into sight, where its view can scroll to a part (`guide.reveal(part)`: an editor)."""
        held = self.guides.get(place.node)
        show = getattr(held[1], 'reveal', None) if held is not None else None
        if show is not None:
            show(place.part)

    # --- links -----------------------------------------------------------
    def links(self):
        """[Link] to show now: the pointer's thing to everywhere else it is shown, every such
        pair while `ALL` is held, and the declared relations whose two ends are on the surface."""
        found = []
        if self.paths or self.guides:
            if self.everything or getattr(self.cache.imgui.get_io(), ALL, False):
                seen = set()
                for node, known in self.rows():
                    here = Place(node, *known[0], *self.box(node))
                    for there in self.where(known, node):
                        pair = frozenset((node, there.node)), there.part
                        if pair not in seen:
                            seen.add(pair)
                            found.append(Link('same', here, there))
            else:
                under = self.pointer()
                if under is not None and under[0] is not None:
                    here, known = under
                    for there in self.where(known, here.node if here.node not in self.guides else None):
                        if there.node != here.node or there.part != here.part:
                            found.append(Link('same', here, there))
        for relation, _ in self.declared.values():
            for kind, one, other in relation.pairs():
                for here in self.where((one,)):
                    for there in self.where((other,)):
                        found.append(Link(kind, here, there))
        return found

    # --- retained readers ------------------------------------------------
    def read(self):
        """`links()` for a retained view: it runs again when the answer is another (`settle`)."""
        found = self.links()
        stack = self.cache.stack
        if stack:
            self.readers[stack[-1]] = tuple(found)
        return found

    def settle(self):
        """The frame's tree has run: a reader whose answer is another now runs again. One that ran
        in this frame runs in the next."""
        cache = self.cache
        if not self.readers:
            return
        now = tuple(self.links())
        for node, was in tuple(self.readers.items()):
            if node not in cache.records:
                del self.readers[node]
            elif was != now:
                del self.readers[node]          # its run reads again
                if cache.executor.ran_since(node, cache.since):
                    cache.wake_next(node)
                else:
                    cache.invalidate_id(node)
