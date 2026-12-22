"""Links: what two views show of one thing, drawn as ribbons between them, and the layout they share.

An app writes nothing for this. Two views that show the same thing are linked because each says
where it shows it:

    draw_editor(source)                # the text: where each value of the code stands
    draw_any(source)                   # the rows: where each key's control stands
    draw_int(input_value['height'])    # in any view of the app's own: the call says what the control shows

The thing is an `Address`: a container and a key in it (`Address(branch, 'gain')`: one value of
the code, whatever its text, so two equal literals are two addresses), or lines of a text
(`Address(source, Lines(4, 9))`). A view that draws many things gives the surface a locator
(`cache.links.locator(node, locator)`, from its body):

    locator.stamp()            anything that changes when an answer below would (a scroll counts by `BUCKET`:
                               `visible` covers that much more, so most scrolled frames read nothing again)
    locator.scroll()           (x, y) its content is scrolled by
    locator.reach()            how far down it scrolls
    locator.scroll_to(y)       scroll it, and run its view
    locator.visible(margin)    [(Address, (x, y, width, height))] of what is in view and `margin` pixels around, in content coordinates
    locator.locate(address)    ((x, y, width, height), exact) anywhere in its content, or None: the rows of a closed branch
                               are found at the branch (`exact` False), a folded line at its fold
    locator.focus()            the Address being edited (a caret), or None

A view whose rows can stand anywhere (the collection) also takes a layout from the view it is zipped to:

    locator.every()            the Address of every row, in order
    locator.pitch              the height of a row: the least distance between two
    locator.layout()           anything that changes when the rows do, whatever they are scrolled to
                               (any locator may have one: without it `stamp()` is asked)
    cache.links.lay(locator)   from its body: the top of each row in `locator.tops` (None: its own layout) and
                               the height of the whole in `locator.extent`

The locators there are: rows (view/common/dict_view.py `Located`), text (editor/links.py `Located`)
and, for every other view of an app, the views it calls (gui_link_calls.py `Called`, read from the
view's own code: no view writes one). Nothing here knows any of them: a link is an address that two
locators both find. `CANON` says which container names a value's keys (a Source's rows and a class
with a Source are told by the tree of the code), `ABOVE` what holds a container that knows.

Two things that are versions of each other are linked by saying so once, anywhere:

    link(old, new)             # two Sources: their changed lines. Two dicts: their keys.

`corresponds(kind_a, kind_b)` registers what reads the pairs of addresses from two such values
(editor/links.py: the line diff of two texts). It knows the values, never a view.

The layout they share:
- A link whose other end is out of sight is drawn to the edge it left by. Rest the pointer on its
  end and the other view scrolls until the two are level (`DWELL`, `GLIDE`).
- The knot between two linked views zips them. Rows that can move take the height of what they show
  in the other view (`lay`), and the two scroll as one. Where the two layouts disagree, rows that
  want one place share the miss (`settle`) and the wires show what is left of it. Let go, and the
  rows glide back to their own layout.
- Two views whose content cannot move (two texts) are zipped by their scroll alone: level where the
  one that was scrolled is read (its middle), through the links around it (`level`).
- Shift and the wheel slips one side of a zip alone, and the zip keeps that slack.
- Nothing else moves a view: the wheel, a caret and a divider are the user's, as without links.

Cost: nothing without a locator. With them, the links of a pair are read again only when one
side's `stamp()` moved; a frame projects the held rectangles. Nothing asks for a frame but a
glide under way and the dwell before one. A locator that raises lets every zip go and is said once (`fail`).

Levers: the constants below; `ribbon` (the shape); `settle` (what gives); `Links.follow` (what a zip levels).
Not here: ribbons between views stacked above each other are a plain line; ribbons and knots are
drawn over floating windows; a view in another OS window has its own links (one `Links` a surface);
the zipped pairs are not saved; a text takes no layout (its rows have one height), so two texts
cannot be padded level around an added run.
"""
import threading
import time
import traceback
import weakref
from functools import wraps
from collections import namedtuple

SAME, CHANGED, ADDED, REMOVED = 'same', 'changed', 'added', 'removed'
# Lever: a link's colour by kind, linear Rec. 2020.
COLORS = {SAME: (.22, .62, 1.), CHANGED: (1., .66, .16), ADDED: (.22, .86, .42), REMOVED: (1., .34, .30)}
REST, WARM, HOT = .1, .18, .32          # a ribbon's fill: at rest, at the caret, under the pointer
WIRE = .3                               # the line a matching link is at rest: a ribbon only once it is looked at
FAINT = .6                              # of that, for an end that stands in for a closed branch or a fold
WASH = .5                               # of that, over the lines of a changed range
CURVE = 96.                             # pixels of a view's facing edge the bend takes
INSET = 10.                             # pixels a ribbon reaches into a view whose end touches the facing edge
SLIVER = 3.                             # height of an end that is out of sight, at the edge it left by
STEPS = 18                              # segments of a bend
MARGIN = 300.                           # pixels around the viewport whose links are read: what a zip follows through
BUCKET = 300.                           # a locator reads again when its view scrolled this far, not for every pixel
DWELL = .32                             # seconds the pointer rests on an end before the other view scrolls to it
GLIDE = .16                             # seconds that scroll takes
KNOT = 7.                               # radius of the zip knot
CLICK = 4.                              # pixels a press may move and still be a click

Lines = namedtuple('Lines', 'first stop')          # lines `first .. stop - 1` of a text, counted from 0
Link = namedtuple('Link', 'a b ra rb exact kind')  # two addresses and where each stands in its view's content
Frame = namedtuple('Frame', 'locator x y clip')    # a locator's content origin on the surface, and what shows of it

EPOCH = [0]            # rises when what corresponds changed (`link`, a provider's new answer): held links are read again
LINKED = []            # (weak a, weak b): the pairs `link` was told
PROVIDERS = []         # (kind a, kind b, function): `corresponds`
CANON = {}             # type -> function: the container a value's keys are told by (`canonical`)
ABOVE = {}             # type -> function: (the container that holds this one, its key there), for one that knows


class Address:
    """One thing two views can both show: `key` of the container `subject` (by identity), or lines of a text."""
    __slots__ = ('subject', 'key', 'code')

    def __init__(self, subject, key=None):
        self.subject, self.key = subject, key
        self.code = hash((id(subject), key))

    def __hash__(self):
        return self.code

    def __eq__(self, other):
        return self.subject is other.subject and self.key == other.key

    def __repr__(self):
        return f'Address({type(self.subject).__name__}, {self.key!r})'


def canonical(value):
    """The container whose keys name `value`'s items: itself, or what its type registered in `CANON`
    (a `Source` is told by its tree, so every view of the code names a value alike)."""
    kind = value.__class__
    found = CANON.get(kind, CANON)
    if found is CANON:
        found = CANON[kind] = next((CANON[base] for base in kind.__mro__[1:] if base in CANON), None)
    return value if found is None else found(value)


def hold(value):
    """A weak reference where the type has them (a dict has none: it is held)."""
    try:
        return weakref.ref(value)
    except TypeError:
        return lambda: value


def link(a, b):
    """`a` and `b` are two versions of one thing: the views that show them are linked through what
    corresponds in them (`corresponds`). Said once, anywhere; saying it again changes nothing."""
    for held_a, held_b in LINKED:
        if held_a() is a and held_b() is b:
            return
    LINKED.append((hold(a), hold(b)))
    EPOCH[0] += 1


def corresponds(kind_a, kind_b):
    """Register the decorated `function(a, b)` as what reads the correspondences of two linked values of
    these types: [(Address in a, Address in b, kind)], the same list while nothing changed (bump
    `EPOCH[0]` with a new one)."""
    def register(function):
        PROVIDERS.append((kind_a, kind_b, function))
        return function
    return register


def corresponding():
    """The correspondences of every linked pair that is still alive."""
    for held in tuple(LINKED):
        a, b = held[0](), held[1]()
        if a is None or b is None:
            LINKED.remove(held)
            continue
        for kind_a, kind_b, function in PROVIDERS:
            if isinstance(a, kind_a) and isinstance(b, kind_b):
                yield function(a, b)
                break


def ribbon(dl, x0, top0, bottom0, x1, top1, bottom1, fill, edge=None):
    """A band from the span `top0 .. bottom0` at `x0` to `top1 .. bottom1` at `x1`, level at both ends."""
    if x1 - x0 < 1.:
        return
    last = None
    for at in range(STEPS + 1):
        t = at / STEPS
        s = t * t * (3. - 2. * t)
        point = (x0 + (x1 - x0) * t, top0 + (top1 - top0) * s, bottom0 + (bottom1 - bottom0) * s)
        if last is not None:
            dl.add_quad_filled(last[0], last[1], point[0], point[1], point[0], point[2], last[0], last[2], fill)
            if edge is not None:
                dl.add_line(last[0], last[1], point[0], point[1], edge, 1.5)
                dl.add_line(last[0], last[2], point[0], point[2], edge, 1.5)
        last = point


def wire(dl, x0, y0, x1, y1, color):
    """The middle line of such a band."""
    if abs(y1 - y0) < .5:
        dl.add_line(x0, y0, x1, y1, color, 1.)
    else:
        half = (x1 - x0) * .5
        dl.add_bezier_cubic(x0, y0, x0 + half, y0, x1 - half, y1, x1, y1, color, 1., 0)


def settle(targets, pitch):
    """The top of each row, `pitch` apart at least, each as near its target as the rows around it allow:
    rows that want the same place share the miss (least squares, pooled where neighbours cross). A row
    with no target (None) follows the row above it. Nothing stands above 0."""
    blocks = []            # [rows with a target, the sum of what they ask for, rows]: runs that move as one
    for at, target in enumerate(targets):
        if target is None:
            if blocks:
                blocks[-1][2] += 1
            else:
                blocks.append([0, 0., 1])
            continue
        blocks.append([1, target - at * pitch, 1])
        while len(blocks) > 1:
            last, before = blocks[-1], blocks[-2]
            if before[0] and before[1] / before[0] <= last[1] / last[0]:
                break
            before[0] += last[0]
            before[1] += last[1]
            before[2] += last[2]
            blocks.pop()
    tops, floor = [], 0.
    for asked, total, count in blocks:
        base = total / asked if asked else 0.
        for _ in range(count):
            top = max(base + len(tops) * pitch, floor)
            tops.append(top)
            floor = top + pitch
    return tops


class Spread:
    """The rows of one view laid out by the view it is zipped to: `tops` in that view's coordinates,
    read at `key`. `began` and `out`: the glide into the shared layout, or back out of it."""
    __slots__ = ('leader', 'key', 'tops', 'extent', 'began', 'out')

    def __init__(self, leader, began):
        self.leader, self.began, self.out = leader, began, False
        self.key, self.tops, self.extent = None, [], 0.


def clamped(top, bottom, low, high):
    """The span as it shows between `low` and `high`: itself, or a sliver at the edge it left by. And whether it shows."""
    if bottom <= low:
        return low, low + SLIVER, False
    if top >= high:
        return high - SLIVER, high, False
    return max(top, low), min(bottom, high), True


def guarded(method):
    """A locator that raises takes no view with it: the links of the surface are let go (`Links.fail`)."""
    @wraps(method)
    def run(self, *arguments):
        try:
            return method(self, *arguments)
        except Exception:
            self.fail()
            return None
    return run


class Links:
    """The links of one surface (`RetainedGui.links`)."""

    def __init__(self, cache):
        self.cache = cache
        self.locators = {}         # node -> its locator
        self.found = {}            # (node, node) -> (stamps, [Link]): the links of a pair, `ra` in the first
        self.zipped = set()        # {frozenset of two views' identities}: the pairs that scroll together
        self.slack = {}            # (leader node, follower node) -> pixels the follower is off the level, by the user
        self.spreads = {}          # node -> Spread: the views whose rows stand where a zipped view has them
        self.seen = {}             # node -> the scroll last seen: who moved since (`track`)
        self.hot = None            # (node, rectangle): the end under the pointer
        self.since = 0.            # when the pointer came to it
        self.shown = None          # the hot end the other view was scrolled for
        self.glide = None          # [locator, from, to, start]: a scroll under way
        self.press = None          # where the left button went down
        self.timer = None
        self.failed = set()        # the errors already said (`fail`)
        self.fresh = {}            # node -> (its locator's stamp,) in this frame
        self.scanned = -1          # the view runs the plain views were last read at (gui_link_calls.py)

    def locator(self, node, locator):
        """The running view `node` says where it shows things. Called from its body, every run."""
        locator.node = node
        self.locators[node] = locator

    def fail(self):
        """A locator or a provider raised. Every zip and shared layout is let go and the views are their own
        again; the error is printed once for each place it came from. The links are read anew next frame."""
        said = traceback.format_exc()
        if said not in self.failed:
            self.failed.add(said)
            print(f'links: let go after an error\n{said}', flush=True)
        for node in self.spreads:
            locator = self.locators.get(node)
            if locator is not None:
                locator.tops = None
                self.cache.wake(node)
        self.spreads.clear()
        self.zipped.clear()
        self.slack.clear()
        self.found.clear()
        self.hot = self.glide = None

    # --- reading -------------------------------------------------------------
    def stamp(self, locator):
        """A locator's stamp, asked once a frame however many views it is paired with."""
        found = self.fresh.get(locator.node)
        if found is None:
            found = self.fresh[locator.node] = (locator.stamp(),)
        return found[0]

    def between(self, a, b):
        """The links of two locators, `ra` in `a`. Read again when either side or the correspondences moved."""
        key = (a.node, b.node)
        stamps = (self.stamp(a), self.stamp(b), EPOCH[0])
        held = self.found.get(key)
        if held is not None and held[0] == stamps:
            return held[1]
        links, seen = [], set()
        for address, rect in a.visible(MARGIN):
            other = b.locate(address)
            if other is not None and address not in seen:
                seen.add(address)
                links.append(Link(address, address, rect, other[0], other[1], SAME))
        for address, rect in b.visible(MARGIN):
            if address not in seen:
                other = a.locate(address)
                if other is not None:
                    seen.add(address)
                    links.append(Link(address, address, other[0], rect, other[1], SAME))
        for pairs in corresponding():
            # Which of the two values each view shows is told by the first pair both find. A pair one
            # view cannot find (a row in a closed dict) is skipped: the pairs after it stand.
            turned = None
            for first, second, kind in pairs:
                if turned is not True:
                    ra, rb = a.locate(first), b.locate(second)
                    if ra is not None and rb is not None:
                        turned = False
                        links.append(Link(first, second, ra[0], rb[0], ra[1] and rb[1], kind))
                        continue
                if turned is not False:
                    ra, rb = a.locate(second), b.locate(first)
                    if ra is not None and rb is not None:
                        turned = True
                        links.append(Link(second, first, ra[0], rb[0], ra[1] and rb[1],
                                          {ADDED: REMOVED, REMOVED: ADDED}.get(kind, kind)))
        self.found[key] = (stamps, links)
        return links

    def prune(self):
        """Forget the views that are gone (a tab that was switched away from, a closed window)."""
        contains = self.cache.graph.contains
        for node in [node for node in self.locators if not contains(node)]:
            del self.locators[node]
            self.seen.pop(node, None)
            for key in [key for key in self.found if node in key]:
                del self.found[key]
            for key in [key for key in self.slack if node in key]:
                del self.slack[key]
            if self.glide is not None and self.glide[0].node == node:
                self.glide = None
            self.spreads.pop(node, None)
            if self.hot is not None and self.hot[0] == node:
                self.hot = None

    def frames(self, origin):
        """Where each locator's content stands on the surface now."""
        graph, found = self.cache.graph, {}
        for node, locator in self.locators.items():
            left, top, right, bottom = graph.clip_rect(node)
            if right - left < 1. or bottom - top < 1.:
                continue
            x, y = graph.origin(node, 0, False)
            scroll_x, scroll_y = locator.scroll()
            found[node] = Frame(locator, x + origin[0] - scroll_x, y + origin[1] - scroll_y,
                                (left + origin[0], top + origin[1], right + origin[0], bottom + origin[1]))
        return found

    def over(self, pointer, origin):
        """The locator's node the pointer is over, through whatever is drawn in it. None under a window or popup."""
        graph = self.cache.graph
        _, hits = graph.hits(pointer[0] - origin[0], pointer[1] - origin[1])
        node = hits[0][0] if hits else 0
        while node:
            if node in self.locators:
                return node
            node = graph.parent(node)
        return None

    # --- the shared layout ---------------------------------------------------
    def pair(self, a, b):
        uniques = self.cache.uniques
        return frozenset((uniques.get(a), uniques.get(b)))

    def level(self, leader, follower):
        """Where `follower` scrolls to for the content at the middle of `leader` to stand level across, or None."""
        key = (leader.node, follower.node)
        held, swap = self.found.get(key), False
        if held is None:
            held, swap = self.found.get(key[::-1]), True
            if held is None:
                return None
        # Both edges of every link: between two changes the texts run level line for line.
        samples = []
        for link in held[1]:
            if link.exact:
                ra, rb = (link.rb, link.ra) if swap else (link.ra, link.rb)
                samples.append((ra[1], rb[1]))
                samples.append((ra[1] + ra[3], rb[1] + rb[3]))
        if not samples:
            return None
        samples.sort()
        graph = self.cache.graph
        middle = graph.rect(leader.node)[3] * .5
        focus = leader.scroll()[1] + middle
        # The level through the links around the focus: between two it is their blend, past the ends it runs on.
        below = next((at for at, sample in enumerate(samples) if sample[0] >= focus), len(samples))
        if below == 0:
            target = samples[0][1] + focus - samples[0][0]
        elif below == len(samples):
            target = samples[-1][1] + focus - samples[-1][0]
        else:
            (y0, t0), (y1, t1) = samples[below - 1], samples[below]
            target = t0 + (t1 - t0) * (focus - y0) / (y1 - y0) if y1 > y0 else t0
        return target - middle

    def shared(self, a, b):
        """Whether one of the two is laid out by the other: their content then stands level at equal scrolls."""
        held = self.spreads.get(a.node) or self.spreads.get(b.node)
        return held is not None and not held.out and held.leader in (a.node, b.node)

    def aim(self, leader, follower):
        """Where `follower` scrolls to under a zip, before the user's slack."""
        return leader.scroll()[1] if self.shared(leader, follower) else self.level(leader, follower)

    def follow(self, leader, follower):
        target = self.aim(leader, follower)
        if target is not None:
            target = min(max(target + self.slack.get((leader.node, follower.node), 0.), 0.), follower.reach())
            if abs(target - follower.scroll()[1]) >= 1.:
                follower.scroll_to(target)
            self.seen[follower.node] = follower.scroll()[1]

    def laid(self, leader, follower):
        """What a shared layout is read from: where things stand in both views, whatever they are scrolled
        to (`layout()`; a locator without one answers its `stamp()`, and is read again for every scroll),
        what was linked, and how far apart the two views start on the surface (level is by where they stand)."""
        graph = self.cache.graph
        return (getattr(leader, 'layout', leader.stamp)(), getattr(follower, 'layout', follower.stamp)(),
                graph.origin(leader.node, 0, False)[1] - graph.origin(follower.node, 0, False)[1], EPOCH[0])

    @guarded
    def lay(self, follower):
        """Called from the body of a view whose rows can be moved (its locator has `every`, `pitch` and
        `layout`): the top of each of its rows while its layout is shared with the view it is zipped to, in
        `follower.tops` (None: the rows are its own to place) with the height of the whole in `follower.extent`.
        Each row is put level with what it shows in the other view; `settle` says what gives where they collide."""
        held = self.spreads.get(follower.node)
        leader = self.locators.get(held.leader) if held is not None else None
        if leader is None:
            self.spreads.pop(follower.node, None)
            follower.tops = None
            return None
        graph, pitch = self.cache.graph, follower.pitch
        key = self.laid(leader, follower)
        if key != held.key:
            # What a row shows is its own address, or the one `link` paired it with in another value.
            partners = {}
            for pairs in corresponding():
                for first, second, _ in pairs:
                    partners[first], partners[second] = second, first
            targets, delta = [], key[2]
            for address in follower.every():
                found = leader.locate(address)
                if found is None and address in partners:
                    found = leader.locate(partners[address])
                targets.append(None if found is None else found[0][1] + (found[0][3] - pitch) * .5 + delta)
            held.key, held.tops = key, settle(targets, pitch)
            held.extent = leader.reach() + graph.rect(held.leader)[3] + delta
        t = min((time.monotonic() - held.began) / GLIDE, 1.)
        share = 1. - (1. - t) ** 3
        if held.out:
            share = 1. - share
            if t >= 1.:
                del self.spreads[follower.node]
                follower.tops = None
                return None
        if share >= 1.:
            follower.tops, follower.extent = held.tops, held.extent
        else:
            # Gliding between its own rows and the shared ones.
            follower.tops = [at * pitch + (top - at * pitch) * share for at, top in enumerate(held.tops)]
            follower.extent = held.extent * share
        return follower.tops

    def track(self, slip=False):
        """Whoever scrolled since the last look leads the views zipped to it. `slip`: the user moved one side
        alone (Shift and the wheel), so the zip keeps where that left the two."""
        moved = [locator for node, locator in self.locators.items() if locator.scroll()[1] != self.seen.get(node)]
        if self.zipped and moved:
            for leader in moved:
                if self.glide is not None and self.glide[0] is leader:
                    continue
                for node, follower in self.locators.items():
                    if follower is leader or self.pair(leader.node, node) not in self.zipped:
                        continue
                    if slip:
                        target = self.aim(follower, leader)
                        if target is not None:
                            off = leader.scroll()[1] - target
                            self.slack[(follower.node, leader.node)] = off
                            self.slack[(leader.node, follower.node)] = -off
                    elif follower not in moved:
                        self.follow(leader, follower)
        for node, locator in self.locators.items():
            self.seen[node] = locator.scroll()[1]

    @guarded
    def scrolled(self):
        """The wheel scrolled a view, in the frame's input pass: what is zipped to it follows in the same frame."""
        if self.zipped:
            self.prune()
            self.track(self.cache.imgui.get_io().key_shift)

    def reveal(self, frames, hot, links, now):
        """The pointer rests on an end: the views that show its other end out of sight scroll until it is level."""
        node, rect = hot
        frame = frames[node]
        middle = frame.y + rect[1] + rect[3] * .5
        # (The end itself before the ends that only stand in for it: a closed branch, a fold.)
        for fa, fb, link, end_a, end_b in sorted(links, key=lambda entry: not entry[2].exact):
            other, there, shown = (fb, link.rb, end_b[4]) if fa.locator.node == node else (fa, link.ra, end_a[4])
            if shown or other.locator.node == node:
                continue
            start = other.locator.scroll()[1]
            origin = other.y + start
            target = min(max(there[1] + there[3] * .5 - (middle - origin), 0.), other.locator.reach())
            if abs(target - start) >= 1.:
                self.glide = [other.locator, start, target, now]
                return

    def step(self, now):
        """Move the glide under way. Returns whether it goes on."""
        locator, start, target, began = self.glide
        t = min((now - began) / GLIDE, 1.)
        locator.scroll_to(max(start + (target - start) * (1. - (1. - t) ** 3), 0.))
        self.seen[locator.node] = locator.scroll()[1]
        if t >= 1.:
            self.glide = None
        return t < 1.

    def later(self, seconds):
        """Ask for a frame in `seconds`: the dwell has no input to bring one."""
        request = self.cache.request_frame
        if request is not None:
            if self.timer is not None:
                self.timer.cancel()
            self.timer = threading.Timer(seconds, request)
            self.timer.daemon = True
            self.timer.start()

    # --- the frame -----------------------------------------------------------
    @guarded
    def present(self, dl, origin):
        """Draw the links over the presented views, from where the views stand in this frame."""
        cache, imgui = self.cache, self.cache.imgui
        self.prune()
        self.fresh.clear()
        if cache.executor.runs != self.scanned:
            # Views ran: a plain view may say in its code what the views it calls show.
            self.scanned = cache.executor.runs
            from meltygui.core.rendering.gui_link_calls import scan
            scan(self)
        self.track()
        for node, held in tuple(self.spreads.items()):
            # A shared layout follows the view that gives it: its rows are laid again when that one moved
            # (an edit, a fold) and on every frame of the glide in or out.
            leader, follower = self.locators.get(held.leader), self.locators[node]
            gliding = time.monotonic() - held.began < GLIDE + .05
            if leader is None or gliding or held.key != self.laid(leader, follower):
                cache.wake(node)
        frames = self.frames(origin)
        if len(frames) < 2:
            self.hot = None
            return
        now = time.monotonic()
        pointer = tuple(imgui.get_mouse_pos())
        held = imgui.is_mouse_down(0) or imgui.is_mouse_down(1)
        over = None if cache.focus.open else self.over(pointer, origin)
        drawn, knots = [], []
        # Each pair as it stands on the surface, left to right: a ribbon leaves the left view by its right side.
        nodes = sorted(frames, key=lambda node: frames[node].clip[0])
        hot, best = (self.hot if held else None), None
        warm = {address for address in (frame.locator.focus() for frame in frames.values()) if address is not None}
        for at, first in enumerate(nodes):
            for second in nodes[at + 1:]:
                fa, fb = frames[first], frames[second]
                links = self.between(fa.locator, fb.locator)
                if not links:
                    continue
                # A zip has something to do where both scroll, or one scrolls and the other's rows can move.
                reach0, reach1 = fa.locator.reach(), fb.locator.reach()
                if (self.zipped and first not in self.spreads and second not in self.spreads
                        and self.pair(first, second) in self.zipped
                        and (hasattr(fa.locator, 'every') or hasattr(fb.locator, 'every'))):
                    # A zipped pair that was out of sight (another tab) is back: its rows are laid out again.
                    self.zip(fa.locator, fb.locator, True, now - GLIDE)
                if (first in self.spreads or second in self.spreads or (reach0 and reach1) or (
                        (reach0 or reach1) and (hasattr(fa.locator, 'every') or hasattr(fb.locator, 'every')))):
                    knots.append((fa, fb))
                for link in links:
                    left0, top0 = fa.x + link.ra[0], fa.y + link.ra[1]
                    top0, bottom0, shown0 = clamped(top0, top0 + link.ra[3], fa.clip[1], fa.clip[3])
                    left1, top1 = fb.x + link.rb[0], fb.y + link.rb[1]
                    top1, bottom1, shown1 = clamped(top1, top1 + link.rb[3], fb.clip[1], fb.clip[3])
                    if not (shown0 or shown1):
                        continue
                    drawn.append((fa, fb, link, (left0, top0, left0 + link.ra[2], bottom0, shown0),
                                  (left1, top1, left1 + link.rb[2], bottom1, shown1)))
                    if held or over is None:
                        continue
                    # The end under the pointer: the smallest one, so a literal wins over the line of its class.
                    if (first == over and shown0 and left0 <= pointer[0] < left0 + link.ra[2]
                            and top0 <= pointer[1] < bottom0):
                        area = link.ra[2] * link.ra[3]
                        if best is None or area < best:
                            best, hot = area, (over, link.ra)
                    elif (second == over and shown1 and left1 <= pointer[0] < left1 + link.rb[2]
                            and top1 <= pointer[1] < bottom1):
                        area = link.rb[2] * link.rb[3]
                        if best is None or area < best:
                            best, hot = area, (over, link.rb)
        if hot != self.hot:
            self.hot, self.since, self.shown = hot, now, None
            if hot is not None:
                self.later(DWELL + .02)
        rest, live = [], []
        for entry in drawn:
            lit = hot is not None and ((entry[0].locator.node == hot[0] and entry[2].ra == hot[1])
                                       or (entry[1].locator.node == hot[0] and entry[2].rb == hot[1]))
            (live if lit else rest).append(entry)
        if hot is not None and not held and self.shown != hot and self.glide is None and now - self.since >= DWELL:
            self.shown = hot
            self.reveal(frames, hot, live, now)
        if self.glide is not None and self.step(now) and cache.request_frame is not None:
            cache.request_frame()
        if cache.focus.open:
            return             # a popup is open: nothing is drawn over it
        for entry in rest:
            self.draw(dl, entry, WARM if (entry[2].a in warm or entry[2].b in warm) else REST)
        for entry in live:
            self.draw(dl, entry, HOT)
        self.knot(dl, knots, pointer)

    def draw(self, dl, entry, alpha):
        fa, fb, link, (left0, top0, right0, bottom0, shown0), (left1, top1, right1, bottom1, shown1) = entry
        color = COLORS[link.kind]
        if not link.exact:
            if alpha < HOT:
                return             # an end that stands in (a closed branch, a fold) shows what it holds when pointed at
            alpha *= FAINT
        if link.kind is not SAME and alpha < WARM:
            alpha = WARM           # what changed is what the two views are open for: never as dim as a mere match
        fill = (*color, alpha)
        edge = (*color, min(alpha * 2.6, 1.)) if alpha >= HOT * FAINT else None
        ca, cb = fa.clip, fb.clip
        if ca[2] > cb[0] + 2.:
            # Not side by side: a line between the two ends.
            if alpha >= WARM:
                dl.add_line((left0 + right0) * .5, bottom0, (left1 + right1) * .5, top1, (*color, alpha * 2.), 2.)
            return
        # From the end's facing side along its own row to the bend, which takes `CURVE` of each view at most.
        x0 = min(max(right0, ca[0]), ca[2])
        x1 = max(min(left1, cb[2]), cb[0])
        if x1 <= cb[0] + 1.:
            x1 = min(cb[0] + INSET, cb[2])         # an end that touches the facing edge: the ribbon reaches in
        if x0 >= ca[2] - 1.:
            x0 = max(ca[2] - INSET, ca[0])
        bend0, bend1 = max(x0, ca[2] - CURVE), min(x1, cb[0] + CURVE)
        if link.kind is SAME and alpha < WARM:
            # At rest a match is a wire: the views stay readable under thirty of them.
            line = (*color, WIRE)
            middle0, middle1 = (top0 + bottom0) * .5, (top1 + bottom1) * .5
            if shown0 and bend0 > x0:
                dl.add_line(x0, middle0, bend0, middle0, line, 1.)
            if shown1 and x1 > bend1:
                dl.add_line(bend1, middle1, x1, middle1, line, 1.)
            wire(dl, bend0, middle0, bend1, middle1, line)
            return
        if shown0 and bend0 > x0:
            dl.add_rect_filled(x0, top0, bend0, bottom0, fill)
        if shown1 and x1 > bend1:
            dl.add_rect_filled(bend1, top1, x1, bottom1, fill)
        ribbon(dl, bend0, top0, bottom0, bend1, top1, bottom1, fill, edge)
        if link.kind is not SAME:
            # The lines of a change, washed in each text.
            wash = (*color, alpha * WASH)
            for (left, top, right, bottom, shown), clip in (((left0, top0, x0, bottom0, shown0), ca),
                                                              ((x1, top1, right1, bottom1, shown1), cb)):
                if shown and right > left:
                    dl.add_rect_filled(max(left, clip[0]), top, min(right, clip[2]), max(bottom, top + 2.), wash)
        elif edge is not None:
            for (left, top, right, bottom, shown), clip in (((left0, top0, right0, bottom0, shown0), ca),
                                                              ((left1, top1, right1, bottom1, shown1), cb)):
                if shown:
                    dl.add_rect(max(left, clip[0]), top, min(right, clip[2]), bottom, edge, 3., 0, 1.5)

    def zip(self, a, b, on, now):
        """Two views were zipped or let go. One whose rows can be moved takes the other's layout (`lay`):
        it glides there with its scroll, and back to its own rows when let go. Two that cannot (two texts)
        are scrolled level where the one with more to scroll is read."""
        able = [locator for locator in (b, a) if hasattr(locator, 'every')]
        # Of two that can, the one with fewer rows makes room: the fuller view cannot fit the sparser one.
        pliable = min(able, key=lambda locator: len(locator.every())) if able else None
        if not on:
            pliable = next((locator for locator in able if locator.node in self.spreads), pliable)
        if pliable is not None:
            leader = a if pliable is b else b
            start = pliable.scroll()[1]
            held = self.spreads.get(pliable.node)
            if on:
                self.spreads[pliable.node] = Spread(leader.node, now)
                self.glide = [pliable, start, leader.scroll()[1], now]
            elif held is not None and held.tops:
                # Back to its own rows, the one at its middle staying where it is.
                held.out, held.began = True, now
                pitch, middle = pliable.pitch, start + self.cache.graph.rect(pliable.node)[3] * .5
                row = max(sum(1 for top in held.tops if top <= middle) - 1, 0)
                own = max(len(held.tops) * pitch - self.cache.graph.rect(pliable.node)[3], 0.)
                self.glide = [pliable, start, min(max(row * pitch - (held.tops[row] - start), 0.), own), now]
            self.cache.wake(pliable.node)
        elif on:
            leader, follower = (a, b) if a.reach() >= b.reach() else (b, a)
            target = self.level(leader, follower)
            if target is not None:
                start = follower.scroll()[1]
                target = min(max(target, 0.), follower.reach())
                if abs(target - start) >= 1.:
                    self.glide = [follower, start, target, now]

    def knot(self, dl, knots, pointer):
        """The zip of each linked pair, on the edge between them: a click toggles it."""
        imgui = self.cache.imgui
        pressed, released = imgui.is_mouse_clicked(0), imgui.is_mouse_released(0)
        if pressed:
            self.press = pointer
        for fa, fb in knots:
            x = (fa.clip[2] + fb.clip[0]) * .5
            y = min(fa.clip[3], fb.clip[3]) - KNOT * 2.5
            if fa.clip[2] > fb.clip[0] + 2.:
                x, y = max(fa.clip[0], fb.clip[0]) + KNOT * 2.5, (min(fa.clip[3], fb.clip[3]) + max(fa.clip[1], fb.clip[1])) * .5
            pair = self.pair(fa.locator.node, fb.locator.node)
            near = (pointer[0] - x) ** 2 + (pointer[1] - y) ** 2 <= (KNOT + 4.) ** 2
            if (near and released and self.press is not None
                    and abs(self.press[0] - pointer[0]) + abs(self.press[1] - pointer[1]) <= CLICK):
                self.zipped ^= {pair}
                self.slack.pop((fa.locator.node, fb.locator.node), None)
                self.slack.pop((fb.locator.node, fa.locator.node), None)
                self.zip(fa.locator, fb.locator, pair in self.zipped, time.monotonic())
                if self.cache.request_frame is not None:
                    self.cache.request_frame()
            on = pair in self.zipped
            color = COLORS[SAME]
            dl.add_circle_filled(x, y, KNOT + 3., (0., 0., 0., .78), 24)
            ring = (*color, 1. if on or near else .45)
            if on:
                dl.add_circle_filled(x, y, KNOT - 2.5, ring, 20)
            dl.add_circle(x, y, KNOT, ring, 24, 1.5)
        if released:
            self.press = None
