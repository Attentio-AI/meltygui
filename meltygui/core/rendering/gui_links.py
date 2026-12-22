"""Links between the views that show related values, drawn with no code in the caller. Experimental.

The relations are data (model/link_model.py): `Place`s and the `Link`s between them. This module
finds where a place is on screen and draws the link, for every surface, after its views
(`RetainedGui.present`):

- **The link under the pointer.** The innermost view under the pointer names the part it shows
  (`pointed`); what that part is related to (`related`) is drawn to wherever it is shown, and a
  part that several views show is joined to itself across them. A button held keeps the link, so
  it follows a value that is dragged or typed.
- **The comparisons.** A `Diff` whose two sides are both on this surface has its edits drawn
  between them for as long as it lives.
- **Bring the other end here.** A middle click (or Alt and a left click) on a linked part scrolls
  the view of its other end until both are level (`bring`), as far as that view scrolls.

Where a place is (`Links.regions`), most specific first:

1. A view that answers for itself: `@where(view)` gives the rectangles of a part in the view's own
   pixels, `@at(view)` the part under a point. Needed only by a view that paints many parts of its
   value in one body (the editor's characters, a collection's rows out of sight).
2. A view declared for the part: a collection's item views carry their key path (`KeyPath`), a
   view passed the very object an item is shows that item (`draw_int(value['height'])`), and any
   view passed the object a place names is that object on screen. Equal small numbers are one
   object in Python: until they differ, two views may answer for one item, and both are joined.
3. The view of the root, as a whole: the part is somewhere in it.

Nothing is kept between frames but the place under the pointer: every rectangle is read from the
graph as it is in the frame that is drawn, clipped by the views it is in. No view body runs for a
link, and a surface without a frame draws none.

Levers: `ENABLED`, `ANSWERS` (False: only what every view gets for nothing, 2 and 3), `KINDS` (the
colours), the opacities (`WASH`, `PART`, `BAND`, `LINE`), `SEGMENTS`, `PORT`, `SEARCH`.
Cost: every link in sight is found again in each frame that is drawn (about 0.5 ms for seven edits
between two editors); a comparison with hundreds of edits wants its out of sight ones skipped first.
A floating window or popup over a link: the washes are cut around it and a band it stands on is
left out (`over`, `cut`).
Not here: links between two OS windows; a band between two parts of one view.
"""
import sys

from meltygui.model import link_model
from meltygui.model.link_model import Place

ENABLED = True
ANSWERS = True
SEGMENTS = 22
EDGE = 1.5
PORT = 18.               # the least stretch of a whole view's edge a band leaves over
SEARCH = 512             # a parent's value with more keys than this is not searched for the item a child was passed
# Opacities as (a comparison's edit, the link under the pointer). The surface blends in linear light,
# where a bright colour over a dark view reads far stronger than its number: keep these low.
WASH = (.045, .075)      # a place's rectangles
PART = (.075, .13)       # the finer links inside one: the words that differ
BAND = (.06, .11)        # the band between two places
LINE = (.45, .9)         # its two edges, an insertion point, the frame of a place under the pointer
# kind -> (r, g, b): linear Rec. 2020, as every colour here. A kind without a row is drawn as 'same'.
KINDS = {'same': (.30, .72, 1.), 'change': (1., .66, .20), 'insert': (.30, .88, .46), 'delete': (1., .36, .36)}
WHERE = {}     # view function -> where(view, place): [(left, top, right, bottom)] in the view's pixels, or None
AT = {}        # view function -> at(view, x, y): (path, span) of the part under a point of the view, or None


def plain(view):
    return getattr(view, '__gui_definition__', (view,))[0]


def where(view):
    """Register the decorated `where(view, place)` as the answer of `view` (an `@gui` function) to
    where a part of its value is: rectangles in its own pixels, or None for a part it does not show.
    A rectangle without height is the gap between two rows: an insertion point."""
    def register(function):
        WHERE[plain(view)] = function
        return function
    return register


def at(view):
    """Register the decorated `at(view, x, y)`: the (path, span) of the part of its value that `view`
    shows under a point of its own pixels, or None."""
    def register(function):
        AT[plain(view)] = function
        return function
    return register


class View:
    """What an answer is given: one declared view. `state` holds its parameters by name."""
    __slots__ = ('cache', 'node', 'state', 'value', 'width', 'height')

    def __init__(self, cache, node):
        self.cache, self.node = cache, node
        self.state = cache.states[node]
        self.value = cache.invocations[node][0]
        _, _, self.width, self.height = cache.graph.rect(node)


class Links:
    """The links of one surface (`RetainedGui.links`)."""

    def __init__(self, cache):
        self.cache = cache
        self.keys = {}          # node -> the key path its collection declared it under
        self.items = {}         # (parent node, key path) -> node
        self.answering = set()  # the nodes whose view has a `where`
        self.place = None       # the part under the pointer
        self.group = None       # and what else it may be (`pointed`)
        self.drawn = 0          # links drawn in the last frame (tests, measurements)
        self.windows = []       # (node, rectangle) of the floating windows and popups, as of the frame drawn

    # --- what the wrapper tells -------------------------------------------
    def keyed(self, node, parent, parts):
        self.keys[node] = parts
        self.items[(parent, parts)] = node

    def retire(self, node):
        parts = self.keys.pop(node, None)
        if parts is not None:
            for key in [key for key, found in self.items.items() if found == node]:
                del self.items[key]
        self.answering.discard(node)

    # --- where a place is ---------------------------------------------------
    def regions(self, place, deep=True):
        """[(node, clip, rectangles, entire)] of every view that shows `place`: `clip` is what of the view
        is in sight and the rectangles are where the part is, both in the surface's root space.
        `entire`: the rectangle is the view's own, for a whole value or for a part that is somewhere
        in a view that cannot say where."""
        cache = self.cache
        graph, records = cache.graph, cache.records
        from meltygui.core.rendering.retained_gui_prototype import _alias
        found, vague, seen = [], [], set()
        nodes = graph.peers(_alias(place.root))
        for node in (*nodes, *self.answering) if ANSWERS else nodes:
            if node in seen or node not in records or node not in cache.invocations:
                continue
            seen.add(node)
            view = View(cache, node)
            answer = WHERE.get(records[node][2]) if ANSWERS else None
            rects = answer(view, place) if answer is not None else None
            entire = False
            if rects is None:
                if place.span is None and not place.path:
                    # The whole value: the view that was passed it, and a function is every view it draws.
                    if view.value is place.root or records[node][2] is place.root:
                        rects, entire = [(0., 0., view.width, view.height)], True
                elif view.value is place.root and answer is None:
                    rects = self.item(view, place)
                    if rects is None:
                        # No answer and no view of the part: it is somewhere in this view.
                        rects, entire = [(0., 0., view.width, view.height)], None
            if rects:
                clip = graph.clip_rect(node)
                if clip[2] > clip[0] and clip[3] > clip[1]:
                    if entire is not False:
                        # The view's own rectangle: a band to it is cut by what the view stands in, not by itself.
                        above = graph.parent(node)
                        if above:
                            clip = graph.clip_rect(above)
                    x, y = cache._position(node)
                    rects = [(x + a, y + b, x + c, y + d) for a, b, c, d in rects]
                    # (Several views of one item, where equal values are one object: each is an end of its own.)
                    for each in ([rects] if answer is not None or len(rects) == 1 else [[one] for one in rects]):
                        (vague if entire is None else found).append((node, clip, each, entire is not False))
        if not found and deep and place.path and place.span is None:
            # The part is an object of its own: the views that were passed it are where it is.
            item = place.item()
            if item is not None and item.__class__ not in link_model.SCALARS:
                found = self.regions(Place(item), False)
        return found or (vague if deep else [])

    def item(self, view, place):
        """The views of `view` that show the item at `place.path`, with no answer from `view`: the one
        its collection declared under that key path, else the ones it passed the very object
        (`draw_int(value['height'])`). Equal small numbers are one object in Python: two may answer."""
        if place.span is not None:
            return None
        cache = self.cache
        def box(child):
            x, y = cache.position(child, relative_to=view.node)
            _, _, w, h = cache.graph.rect(child)
            return (x, y, x + w, y + h)
        child = self.items.get((view.node, place.path))
        if child is not None and child in cache.records:
            return [box(child)]
        item = place.item()
        if item is None:
            return None
        return [box(child) for child in cache.graph.info(view.node)['children']
                if child in cache.records and child in cache.invocations and cache.invocations[child][0] is item] or None

    # --- the part under the pointer ----------------------------------------
    def pointed(self, x, y):
        """The places the views under root point (x, y) show there, innermost first. Each is a list:
        a view passed a bare value that several items of its parent's value are (equal small numbers
        are one object) may show any of them."""
        cache = self.cache
        graph, records, invocations = cache.graph, cache.records, cache.invocations
        _, hits = graph.hits(x, y)
        for node, left, top in hits:
            if node not in records or node not in invocations:
                continue
            parts = self.keys.get(node)
            function = records[node][2]
            parent = graph.parent(node)
            if parts is not None:
                if parent in invocations:
                    yield [Place(invocations[parent][0], parts)]
            ask = AT.get(function) if ANSWERS else None
            value = invocations[node][0]
            if ask is not None:
                found = ask(View(cache, node), x - left, y - top)
                if found is not None:
                    yield [Place(value, *found)]
            elif parts is None and value.__class__ not in link_model.SCALARS:
                yield [Place(value)]
            elif parts is None and parent in invocations and AT.get(records[parent][2]) is None:
                # A bare value: the items of the parent's value that are this very object.
                whole = invocations[parent][0]
                how = link_model.keyed(whole.__class__)
                keys = how.keys(whole) if how is not None else ()
                if 0 < len(keys) <= SEARCH:
                    def same(key):
                        try:
                            return how.get(whole, key) is value
                        except (LookupError, AttributeError):
                            return False
                    found = [Place(whole, (key,)) for key in keys if same(key)]
                    if found:
                        yield found
            yield [Place(function)]

    def lit(self, group):
        """What `resolve` finds for the places of one `pointed` list: the links each has, else the other
        views that show the same part."""
        found = []
        for place in group:
            found.extend(self.resolve(link_model.related(place)) or self.same(place))
        return found

    def same(self, place):
        """A part shown by several views is linked to itself across them. (Not a whole value: two views
        of one object would light up wherever the pointer is.)"""
        if not place.path and place.span is None:
            return []
        return self.resolve([link_model.Link(place, place, 'same')])

    def hover(self, x, y):
        """(place, what `resolve` found) of the innermost part under the pointer that has a link with
        both ends on screen."""
        for group in self.pointed(x, y):
            found = self.lit(group)
            if found:
                self.group = group
                return group[0], found
        self.group = None
        return None, []

    def resolve(self, links):
        """[(link, regions of a, regions of b, pairs)] of the links with both ends on screen in views of
        their own: a view and something inside it are not joined (the root view is every `def` in its
        editor). `pairs` are the (region of a, region of b) a band joins."""
        found, parent = [], self.cache.graph.parent
        def inside(node, other):
            while node:
                if node == other:
                    return True
                node = parent(node)
            return False
        for link in links:
            a = self.regions(link.a)
            if not a:
                continue
            if link.a == link.b:
                pairs = [(one, other) for at, one in enumerate(a) for other in a[at + 1:]]
            else:
                pairs = [(one, other) for one in a for other in self.regions(link.b)]
            pairs = [(one, other) for one, other in pairs
                     if one[0] != other[0] and not (inside(one[0], other[0]) or inside(other[0], one[0]))]
            if pairs:
                first = {id(one): one for one, _ in pairs}
                found.append((link, list(first.values()),
                              list({id(other): other for _, other in pairs if id(other) not in first}.values()), pairs))
        return found

    # --- drawing ------------------------------------------------------------
    def paint(self, dl, origin):
        """Called once a frame after the surface's views are drawn. `origin`: where its root space is."""
        self.drawn = 0
        if not ENABLED:
            return
        imgui = self.cache.imgui
        x, y = imgui.get_mouse_pos()
        x, y = x - origin[0], y - origin[1]
        held = imgui.is_mouse_down(0) or imgui.is_mouse_down(1)
        hot = []
        host = sys.modules.get('meltygui.core.melty')
        if held and self.group is not None:
            # A drag keeps its link though the pointer leaves the part: the value follows the drag.
            hot = self.lit(self.group)
        elif host is not None and not host.Melty._pointer_inside:
            # (A focused window keeps the pointer's last place after it left: nothing is under it.)
            self.place = self.group = None
        elif not held:
            self.place, hot = self.hover(x, y)
        lit = {id(found[0]) for found in hot}
        if hot and (imgui.is_mouse_clicked(2) or (imgui.is_mouse_clicked(0) and imgui.get_io().key_alt)):
            self.bring(hot, x, y, origin)
        shown = []
        for diff in list(link_model.SHOWN):
            if not diff.shown:
                continue
            if not diff.text and self.cache.executor.runs != getattr(diff, 'ran', None):
                diff.ran = self.cache.executor.runs
                diff.touch()
            if not (self.regions(Place(diff.a)) and self.regions(Place(diff.b))):
                continue
            shown.extend(found for found in self.resolve(diff.edits) if id(found[0]) not in lit)
        if not hot and not shown:
            return
        fill = imgui.core.DRAW_LIST_ANTI_ALIASED_FILL
        # The floating windows and popups of the surface: a link is not drawn over one it is not in.
        cache = self.cache
        self.windows = []
        for node in cache.graph.windows():
            left, top, wide, tall = cache.window_rect(node)
            self.windows.append((node, (left, top, left + wide, top + tall + cache.title_height(node))))
        for group, strong in ((shown, 0), (hot, 1)):
            for link, a, b, pairs in group:
                colour = KINDS.get(link.kind, KINDS['same'])
                # A whole view is framed, not filled, and the band leaves it over a short stretch of its edge.
                # Of several views at one end (a function is every view it draws), the one under the
                # pointer is the bright one.
                def under(region):
                    return any(left <= x < right and top <= y < bottom for left, top, right, bottom in region[2])
                dim = {id(region) for regions in (a, b) if any(map(under, regions))
                       for region in regions if not under(region)} if strong else ()
                for region in (*a, *b):
                    _, clip, rects, entire = region
                    bright = strong and id(region) not in dim
                    self.wash(dl, origin, clip, rects, colour, 0. if entire else WASH[bright], bright or entire,
                              self.over(region[0]))
                for one, other in pairs:
                    bright = strong and id(one) not in dim and id(other) not in dim
                    self.ribbon(dl, origin, one[1], one[2], other[1], other[2], colour, bright, fill, (one[3], other[3]),
                                self.over(one[0]) + self.over(other[0]))
                for part in link.parts:
                    for side in (part.a, part.b):
                        if side.span[0] != side.span[1]:
                            for node, clip, rects, _ in self.regions(side, False):
                                self.wash(dl, origin, clip, rects, KINDS.get(part.kind, colour), PART[strong], False,
                                          self.over(node))
                self.drawn += 1

    def bring(self, hot, x, y, origin):
        """The other end of each link under the pointer comes level with the end the pointer is on: its
        view is scrolled by the difference, as far as it scrolls. The view runs for it like for a wheel."""
        cache = self.cache
        for _, a, b, _ in hot:
            here, there = (a, b) if any(clip[0] <= x < clip[2] and clip[1] <= y < clip[3] for _, clip, _, _ in a) else (b, a)
            level = min(bounds(rects)[1] for _, _, rects, _ in here)
            for node, clip, rects, _ in there:
                delta = bounds(rects)[1] - level
                point = ((clip[0] + clip[2]) * .5 + origin[0], (clip[1] + clip[3]) * .5 + origin[1])
                if abs(delta) >= 1. and cache.scroll_at(point, (0., delta)):
                    event = cache.inputs.get(node)
                    if event is not None and hasattr(event, 'scrolls'):
                        event.scrolls = True
                    cache.invalidate_id(node)

    def over(self, node):
        """The rectangles of the floating windows and popups that may cover what `node` draws: all but
        the ones it is in."""
        if not self.windows:
            return []
        graph, within = self.cache.graph, set()
        while node:
            owner = graph.portal_owner(node)
            if owner is None:
                break
            within.add(owner)
            node = graph.parent(owner)
        return [rect for window, rect in self.windows if window not in within]

    def wash(self, dl, origin, clip, rects, colour, alpha, frame, holes=()):
        """Fill a place's rectangles, cut to what of its view is in sight and around the windows over
        it (`holes`). One without height is a line."""
        ox, oy = origin
        for left, top, right, bottom in rects:
            x0, y0, x1, y1 = max(left, clip[0]), max(top, clip[1]), min(right, clip[2]), min(bottom, clip[3])
            if x1 <= x0:
                continue
            if bottom - top < 1.:
                if clip[1] <= top <= clip[3]:
                    for a, b, c, d in cut((x0, top - 1., x1, top + 1.), holes):
                        dl.add_rect_filled(a + ox, b + oy, c + ox, d + oy, (*colour, LINE[frame]))
            elif y1 > y0:
                pieces = cut((x0, y0, x1, y1), holes)
                for a, b, c, d in pieces:
                    dl.add_rect_filled(a + ox, b + oy, c + ox, d + oy, (*colour, alpha), 2.)
                if frame and pieces == [(x0, y0, x1, y1)]:
                    dl.add_rect(x0 + ox, y0 + oy, x1 + ox, y1 + oy, (*colour, LINE[1]), 2.)

    def ribbon(self, dl, origin, clip_a, rects_a, clip_b, rects_b, colour, strong, fill, whole=(False, False), holes=()):
        """One link between two views: a band from the edge of the one place to the facing edge of
        the other. An end out of sight is where it would be: the band leaves through the edge of its view."""
        box_a, box_b = bounds(rects_a), bounds(rects_b)
        # The views side by side: the band runs across. One above the other: it runs down.
        across = min(clip_a[2], clip_b[2]) - max(clip_a[0], clip_b[0]) <= 0. or (
            min(clip_a[3], clip_b[3]) - max(clip_a[1], clip_b[1]) > 0.)
        axis = 0 if across else 1
        first, second = ((clip_a, box_a, whole[0]), (clip_b, box_b, whole[1]))
        if box_a[axis] + box_a[axis + 2] > box_b[axis] + box_b[axis + 2]:
            first, second = second, first
        (clip_1, box_1, wide_1), (clip_2, box_2, wide_2) = first, second
        start = min(box_1[axis + 2], clip_1[axis + 2])
        end = max(box_2[axis], clip_2[axis])
        if end - start < 2.:
            return
        other = 1 - axis
        low_1, high_1, low_2, high_2 = box_1[other], box_1[other + 2], box_2[other], box_2[other + 2]
        if wide_1 and not wide_2:
            low_1, high_1 = stretch(low_1, high_1, low_2, high_2)
        elif wide_2 and not wide_1:
            low_2, high_2 = stretch(low_2, high_2, low_1, high_1)
        least, most = min(clip_1[other], clip_2[other]), max(clip_1[other + 2], clip_2[other + 2])
        if max(high_1, high_2) <= least or min(low_1, low_2) >= most:
            return              # both ends out of sight on the same side
        for left, top, right, bottom in holes:
            reach = (left, right, top, bottom) if axis else (top, bottom, left, right)
            if (reach[0] < min(max(high_1, high_2), most) and reach[1] > max(min(low_1, low_2), least)
                    and reach[2] < end and reach[3] > start):
                return          # a window stands over the band: it is not drawn across it
        ox, oy = origin
        # An end out of sight: the band is fainter, it points somewhere and joins nothing in view. Of a
        # comparison's edit only the half at the end in sight is drawn: the far view's edge stays clear.
        gone_1 = high_1 <= clip_1[other] or low_1 >= clip_1[other + 2]
        gone_2 = high_2 <= clip_2[other] or low_2 >= clip_2[other + 2]
        away = .5 if gone_1 or gone_2 else 1.
        body, line = (*colour, BAND[strong] * away), (*colour, LINE[strong] * away)
        tops, bottoms = [], []
        for step in range(SEGMENTS + 1):
            t = step / SEGMENTS
            ease = t * t * (3. - 2. * t)
            along = start + (end - start) * t
            low, high = low_1 + (low_2 - low_1) * ease, high_1 + (high_2 - high_1) * ease
            if axis:
                tops.append((low + ox, along + oy))
                bottoms.append((high + ox, along + oy))
            else:
                tops.append((along + ox, low + oy))
                bottoms.append((along + ox, high + oy))
        # Each half is cut to the view it leaves: an end out of sight runs off that view's edge, where it is.
        middle = (start + end) * .5
        flags = dl.flags
        for clip, near, far, gone in ((clip_1, start, middle, gone_1), (clip_2, middle, end, gone_2)):
            if gone and not strong:
                continue
            if axis:
                dl.push_clip_rect(clip[0] + ox, near + oy, clip[2] + ox, far + oy, True)
            else:
                dl.push_clip_rect(near + ox, clip[1] + oy, far + ox, clip[3] + oy, True)
            dl.flags = flags & ~fill           # the quads share edges: antialiased, each seam would show
            try:
                for step in range(SEGMENTS):
                    (ax, ay), (bx, by), (cx, cy), (ex, ey) = tops[step], tops[step + 1], bottoms[step + 1], bottoms[step]
                    dl.add_quad_filled(ax, ay, bx, by, cx, cy, ex, ey, body)
            finally:
                dl.flags = flags
            dl.add_polyline(tops, line, 0, EDGE)
            dl.add_polyline(bottoms, line, 0, EDGE)
            dl.pop_clip_rect()


def cut(rect, holes):
    """`rect` without the rectangles `holes`: the pieces of it that are left."""
    pieces = [rect]
    for left, top, right, bottom in holes:
        left_over = []
        for a, b, c, d in pieces:
            if left >= c or right <= a or top >= d or bottom <= b:
                left_over.append((a, b, c, d))
                continue
            if b < top:
                left_over.append((a, b, c, top))
            if d > bottom:
                left_over.append((a, bottom, c, d))
            if a < left:
                left_over.append((a, max(b, top), left, min(d, bottom)))
            if c > right:
                left_over.append((right, max(b, top), c, min(d, bottom)))
        pieces = left_over
    return pieces


def stretch(low, high, least, most):
    """The stretch of a view's edge (low..high) a band to the place least..most leaves over: as long as
    that place, at least PORT, as near to it as the edge reaches."""
    size = min(max(most - least, PORT), high - low)
    start = min(max((least + most - size) * .5, low), high - size)
    return start, start + size


def bounds(rects):
    return (min(r[0] for r in rects), min(r[1] for r in rects), max(r[2] for r in rects), max(r[3] for r in rects))


