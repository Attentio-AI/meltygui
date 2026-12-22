"""Parts: what a view's drawing shows, so another view can ask where a value is drawn.

    with part(star):                            # in a view: this drawing is `star`
        draw.add_circle_filled(x, y, 4.0, WHITE)

    for spot in where(star):                    # in another view: every place `star` is drawn,
        if spot.pointed:                        # in this view's own coordinates
            draw.add_rect(spot.x, spot.y, spot.x + spot.width, spot.y + spot.height, GOLD)

    spot = pointed()                            # the other way: what the pointer is over, spot.value

A view call is a part already: `row(star)` shows `star` in the rectangle of that view, so a view
made of view calls writes nothing. `part` is the same statement for what a body draws itself, and
its rectangle is measured from what the block drew. `where` and `pointed` answer in the coordinates
of the view that asks, and asking is subscribing: that view runs again when an answer changes.
`where(star, sky)` keeps the places in one view, `where(line, source)` those in the views given
`source`. `shown(sky)` lists every part marked there, for a view that does not know the names.
`spot.visible` is false while a scroll view hides the place, `spot.reveal()` scrolls it into
sight and `spot.scroll(across, down)` moves the scroll view around it by pixels.

A value is named as the framework tracks arguments: an object by identity, text by content. A
number has no identity, so a number or a tuple names by value: `part(i)`, `part((row, column))`.
Equal numbers are therefore one name: where two results are both 4.0, name each by its place,
`part((results, index))`, the collection by identity and the index by value.

Two stock views mark what they draw in this way, with the value the caller passed first:

    draw_editor(source)         each drawn line as (source, line), counted from 0, and each literal
                                with an inline widget (a number, a boolean, a colour) as (source, line, column)
    draw_any(collection)        each drawn row as (collection, *keys): (settings, 'gain'), (xs, 0),
                                (source, 'LEFT', 'gain') for the tree of a source

They mark only what is drawn: a line out of sight has no part, and its place follows from one
that has and the line height.

The asking view draws where it has room. To draw on the views it asks about it either calls them
itself and draws after them, or is called after them over the same place and declared
`@gui(through=True)`: the pointer goes through such a view to what is under it.

    @gui(through=True)
    def ties(input_value: list): ...

    ties(stars, left=0.0, top=0.0)              # the app's one more call, after the two views

While a button is held the pointer stays on what it was over, as hover does: a drag that moves a
part keeps it and a drag across others takes none.

Nothing here runs for an app that never asks: `part` keeps nothing until `where`, `shown` or
`pointed` is first read from this module (`ARMED`: an import of one arms the process), and the
cache holds no `Parts` before that (`RetainedGui.parts`). Levers: `VERTEX` (the binding's vertex
layout), `Parts.spots` (what counts as a place), `Parts.find` (what the pointer finds),
`Parts.check` (when a reader runs again), `Parts.offset` (who is told of a scroll).
"""
import ctypes

from meltygui.core.input.event import SCROLL
from meltygui.core.rendering.gui_prototype import ABSENT, _window
from meltygui.core.rendering.retained_gui_prototype import _SCALARS, _alias

# Whether anything in the process asks (`where`, `shown`, `pointed`): until then `part` keeps nothing, so the
# stock views that mark what they draw (the editor's lines, a collection's rows) cost an app without a
# question one test a mark. Reading one of those three names from this module is what sets it (`__getattr__`).
ARMED = [False]
# What `shown` asks for in place of a name: every part.
ALL = object()

# Bytes of one vertex in the binding's draw lists, and the floats that is: x, y, u, v and a packed colour.
VERTEX = 20
FLOATS = VERTEX // 4
# A number names itself: equal numbers are one name wherever they were computed.
NUMBERS = (int, float, bool, type(None))
# The pointer over nothing: (the views under it, the (view, name) parts under it).
NOWHERE = (frozenset(), frozenset())


def named(value):
    """What `value` is known by: the key parts and questions about it share."""
    kind = type(value)
    if kind in NUMBERS:
        return kind, value
    if kind is tuple:
        return tuple(named(item) for item in value)
    return _alias(value)


class Spot:
    """One place a value is drawn: `value`, its rectangle `x`, `y`, `width`, `height` in the asking
    view's coordinates (also as `x, y, width, height = spot`), `visible` (false while a scroll view
    or a pane's edge hides all of it) and `pointed` (the pointer is on it)."""
    __slots__ = ('value', 'x', 'y', 'width', 'height', 'visible', 'node', 'rect', 'over', 'parts', 'reader', 'ask')

    def __init__(self, parts, reader, node, rect, value, over):
        self.parts, self.reader, self.node, self.rect, self.value, self.over = parts, reader, node, rect, value, over
        self.x, self.y, self.width, self.height, self.visible = parts.place(reader, node, rect)
        self.ask = None                             # the question it answers (`Parts.where`)

    def reveal(self):
        """Scroll the views around this drawing until it is in sight. True when one moved: the
        asking view then runs again with the new places."""
        return self.parts.reveal(self.node, self.rect)

    def scroll(self, across=0.0, down=0.0):
        """Scroll the scroll view around this drawing by that many pixels: `down` moves the drawing
        up by as much. It stops at the view's start; its end is the view's own to keep, which it
        does when it next runs. True when it moved. The spots asked for before keep the places
        they had: the asking view runs again with the new ones."""
        return self.parts.scroll(self.node, across, down)

    @property
    def pointed(self):
        """Whether the pointer is on this drawing. Reading it is what follows the pointer for the
        view, and only for the questions whose spots it read this of."""
        if self.ask is not None:
            self.ask[2] = True
            self.parts.pointing.add(self.reader)
        return self.over

    def __iter__(self):
        return iter((self.x, self.y, self.width, self.height))

    def __repr__(self):
        return (f'Spot({self.value!r}, x={self.x:.1f}, y={self.y:.1f}, width={self.width:.1f}, '
                f'height={self.height:.1f}, visible={self.visible}, pointed={self.over})')


def narrowed(within):
    """What `where`, `shown` and `pointed` narrow to: the function of a `@gui` view, as the cache
    records it, or ('given', name) for any other value: the views given that value."""
    if within is None:
        return None
    definition = getattr(within, '__gui_definition__', None)
    if definition is not None:
        return definition[0]
    if callable(within):
        return getattr(within, '__wrapped__', within)
    return 'given', named(within)


def seen(spots):
    """What an answer is compared by: where each spot is and whether it is pointed at, not the values."""
    return [(spot.node, spot.x, spot.y, spot.width, spot.height, spot.visible, spot.over) for spot in spots]


def nudge(low, high, start, end):
    """How far to scroll so that low..high lies within start..end: its start wins where it does not fit."""
    if low < start or high - low > end - start:
        return low - start
    return max(high - end, 0.0)


def moved(answer, now, pointing):
    """Whether `now` differs from `answer`, for a question whose `pointed` was read (`pointing`) or was not."""
    if pointing:
        return answer != now
    return len(answer) != len(now) or any(a[:6] != b[:6] for a, b in zip(answer, now))


class Parts:
    """One surface's table of parts and the views that asked about it."""

    def __init__(self, cache):
        self.cache = cache
        # Node -> ([(name, rect)], [value], {name: [index]}) of its last run, and the first two while it runs.
        self.held, self.staged = {}, {}
        # Name -> {node: None}: the views with a part of that name, in the order they first had one.
        self.names = {}
        # Node -> the name of the object or text it was last given: a view call is a place of it (`spots`).
        self.given = {}
        # Reader node -> {(name, view): [value, answer, whether it read `pointed` of it]} of its last run, and while it runs.
        self.asked, self.asking = {}, {}
        # The views that follow the pointer (`pointed()`, `Spot.pointed`), of their last run and while they run.
        self.pointers, self.pointing = set(), set()
        # Of those, the ones that asked `pointed()`: they run when `spot` changes.
        self.direct, self.directing = set(), set()
        # What the pointer is over (`find`), where it was then and what `find` was last asked for unfollowed.
        self.over, self.under, self.position, self.found = NOWHERE, [], None, None
        # Counts every change of `held` and `given`. With the graph's count of geometry changes it
        # says when to look again (`check`).
        self.revision = 0
        self.stamp = None
        # The executor tells the cache of a finished run only while hit regions exist (`_commit_regions`):
        # this entry, under a node no view has, keeps it telling.
        cache.regions.setdefault(0, ())

    # --- telling ---------------------------------------------------------------
    def stage(self, value, rect):
        keys, values = self.staged.setdefault(self.cache.stack[-1], ([], []))
        keys.append((named(value), rect))
        values.append(value)

    def commit(self, node):
        """`node`'s body has run: what it told and asked replaces its last run's."""
        new = self.staged.pop(node, None)
        old = self.held.get(node)
        if new is not None and old is not None and new[0] == old[0]:
            self.held[node] = (*new, old[2])        # the same places: the values are this run's
        elif new is not None or old is not None:
            names = self.names
            for name in old[2] if old else ():
                views = names[name]
                del views[node]
                if not views:
                    del names[name]
            if new is None:
                del self.held[node]
            else:
                index = {}
                for at, (name, _) in enumerate(new[0]):
                    index.setdefault(name, []).append(at)
                self.held[node] = (*new, index)
                for name in index:
                    names.setdefault(name, {})[node] = None
            self.revision += 1
        # The object or text the view is given now: another one moves a place a reader may have been answered with.
        call = self.cache.invocations.get(node)
        name = named(call[0]) if call is not None and call[0] is not ABSENT else None
        if type(name) is not str:
            name = None
        if self.given.get(node) != name:
            if name is None:
                del self.given[node]
            else:
                self.given[node] = name
            self.revision += 1
        asks = self.asking.pop(node, None)
        if asks is not None:
            self.asked[node] = asks
        else:
            self.asked.pop(node, None)
        for running, ran in ((self.pointing, self.pointers), (self.directing, self.direct)):
            if node in running:
                running.discard(node)
                ran.add(node)
            else:
                ran.discard(node)

    def abort(self, node):
        self.staged.pop(node, None)
        self.asking.pop(node, None)
        self.pointing.discard(node)
        self.directing.discard(node)

    def retire(self, node):
        self.abort(node)
        self.commit(node)                           # nothing told or asked: its parts and questions go
        if self.under:
            self.under = [found for found in self.under if found[0] != node]

    # --- asking ----------------------------------------------------------------
    def inside(self, node, narrow):
        """Whether `node` is a call of the view `narrow`, or a view given that value, or is drawn inside one."""
        cache, parent = self.cache, self.cache.graph.parent
        if narrow.__class__ is tuple:
            name, invocations = narrow[1], cache.invocations
            while node:
                call = invocations.get(node)
                if call is not None and call[0] is not ABSENT and named(call[0]) == name:
                    return True
                node = parent(node)
            return False
        records = cache.records
        while node:
            record = records.get(node)
            if record is not None and record[2] is narrow:
                return True
            node = parent(node)
        return False

    def place(self, reader, node, rect):
        """`rect` of `node` (None: all of it) in `reader`'s coordinates, and whether any of it is in sight."""
        cache, graph = self.cache, self.cache.graph
        if rect is None:
            _, _, width, height = graph.rect(node)
            left = top = 0.0
        else:
            left, top, width, height = rect
        x, y = graph.convert_point((left, top), source=node, target=reader)
        if not reader:
            x, y = x + cache.origin[0], y + cache.origin[1]
        on_x, on_y = graph.convert_point((left, top), source=node)
        clip = graph.clip_rect(node)
        visible = on_x < clip[2] and on_x + width > clip[0] and on_y < clip[3] and on_y + height > clip[1]
        return x, y, width, height, visible

    def spots(self, reader, name, func):
        """Every place the value `name` is drawn, for `reader`: the parts views told of it, then the
        view calls given it. Lever: what counts as a place."""
        cache, found = self.cache, []
        nodes, told = self.followed()
        if name is ALL:
            for node, (keys, values, _) in self.held.items():
                if node != reader and (func is None or self.inside(node, func)):
                    for (key, rect), value in zip(keys, values):
                        found.append(Spot(self, reader, node, rect, value, (node, key) in told))
            return found
        marked = self.names.get(name, ())
        for node in marked:
            if node == reader or (func is not None and not self.inside(node, func)):
                continue
            keys, values, index = self.held[node]
            over = (node, name) in told
            for at in index[name]:
                found.append(Spot(self, reader, node, keys[at][1], values[at], over))
        if type(name) is str:
            # A view call given the value itself, as the graph tracks it for invalidation.
            invocations = cache.invocations
            for node in sorted(cache.graph.peers(name)):
                call = invocations.get(node)
                # (A view that marks the value it is given has said where in it the value is: `marked`.)
                if (node == reader or node in marked or call is None or call[0] is ABSENT or named(call[0]) != name
                        or (func is not None and not self.inside(node, func))):
                    continue
                found.append(Spot(self, reader, node, None, call[0], node in nodes))
        return found

    def where(self, value, view=None):
        return self.asked_for(named(value), value, view)

    def shown(self, view=None):
        return self.asked_for(ALL, None, view)

    def asked_for(self, name, value, view):
        cache = self.cache
        reader = cache.stack[-1] if cache.stack else 0
        func = narrowed(view)
        found = self.spots(reader, name, func)
        if reader:
            asks = self.asking.setdefault(reader, {})
            ask = asks.get((name, func))
            if ask is None:
                ask = asks[name, func] = [value, None, False]
            ask[1] = seen(found)
            for spot in found:
                spot.ask = ask
        return found

    def pointed(self, view=None):
        cache = self.cache
        reader = cache.stack[-1] if cache.stack else 0
        if reader:
            self.pointing.add(reader)
            self.directing.add(reader)
        self.followed()
        func = narrowed(view)
        for node, name, value in self.under:
            if node not in cache.records or (func is not None and not self.inside(node, func)):
                continue
            rect = None
            if name is not None:
                # Where that part is drawn by now: it can have moved under a pointer that stayed on it (a drag).
                told = self.held.get(node)
                if told is None or name not in told[2]:
                    continue
                rect = told[0][told[2][name][0]][1]
            return Spot(self, reader, node, rect, value, True)
        return None

    def reveal(self, node, rect):
        """Scroll each scroll view around `rect` of `node` (None: all of it) by the least that brings
        it inside what that view shows, innermost first. Flush with the edge: an offset that shows
        a drawing whole is never past the content's end, so nothing here needs the scroll limit."""
        graph = self.cache.graph
        if rect is None:
            rect = (0.0, 0.0, *graph.rect(node)[2:])
        moved, scroller = False, graph.parent(node)
        while scroller:
            if graph.is_scrollable(scroller):
                x, y = graph.convert_point(rect[:2], source=node)
                left, top, right, bottom = graph.clip_rect(scroller)
                moved |= self.offset(scroller, nudge(x, x + rect[2], left, right), nudge(y, y + rect[3], top, bottom))
            scroller = graph.parent(scroller)
        return moved

    def scroll(self, node, across, down):
        """Scroll the nearest scroll view around `node` by that many pixels of its content."""
        graph = self.cache.graph
        scroller = graph.parent(node)
        while scroller and not graph.is_scrollable(scroller):
            scroller = graph.parent(scroller)
        return bool(scroller) and self.offset(scroller, across, down)

    def offset(self, scroller, across, down):
        """Move the scroll view `scroller` by (across, down), never before its start, and tell who the
        wheel would have told (`ImGuiInput.deliver`): the innermost view around it that asked whether
        it was scrolled runs, as a list that draws only the rows in sight needs. One that runs or ran
        in this frame runs in the next: no body runs twice in a frame. Its own end is the view's to keep."""
        cache, graph = self.cache, self.cache.graph
        old = graph.state(scroller).scroll_offset
        new = (max(old[0] + across, 0.0), max(old[1] + down, 0.0))
        if new == (old[0], old[1]):
            return False
        graph.set_parameters(scroller, scroll_offset=new)
        router = cache.imgui_input
        asker = router.owner(scroller, SCROLL)
        if asker is not None:
            cache.inputs[asker].scrolls = True
            if asker in cache.stack or cache.executor.ran_since(asker, cache.since):
                cache.fresh.add(asker)
                cache.wake_next(asker)
            else:
                router.wake(asker)
        elif cache.request_frame:
            cache.request_frame()
        return True

    # --- the pointer -----------------------------------------------------------
    def followed(self):
        """What the pointer is over. While no view follows it (`pointers`), found here: once for a
        place of the pointer and a count of runs."""
        if not self.pointers:
            sample = self.cache.imgui_input.sample
            found = (sample[0] if sample is not None else None, self.cache.executor.runs)
            if found != self.found:
                self.found = found
                self.over, self.under = self.find(found[0]) if found[0] is not None else (NOWHERE, [])
        return self.over

    def find(self, position):
        """((views, (view, name) parts) under `position` on the surface, what `pointed()` answers
        with: (view, name, value) from the top down). Lever: the order is each view from the
        innermost out, its last drawn part there first, then the view itself when it was given an
        object. A view given a number or text is looked through to the one around it."""
        cache = self.cache
        self.position = position
        x, y = position[0] - cache.origin[0], position[1] - cache.origin[1]
        held, invocations, through = self.held, cache.invocations, cache.through
        nodes, parts, under = [], [], []
        for node, left, top in cache.graph.hits(x, y)[1]:
            if node in through:
                continue                            # drawn over the others: the pointer is on what is under it
            nodes.append(node)
            told = held.get(node)
            if told is not None:
                at_x, at_y = x - left, y - top
                keys, values, _ = told
                for index in range(len(keys) - 1, -1, -1):
                    name, (px, py, wide, tall) = keys[index]
                    if px <= at_x < px + wide and py <= at_y < py + tall:
                        parts.append((node, name))
                        under.append((node, name, values[index]))
            call = invocations.get(node)
            if call is not None and call[0] is not ABSENT and type(call[0]) not in _SCALARS:
                under.append((node, None, call[0]))
        return (frozenset(nodes), frozenset(parts)), under

    def point(self, position, held=False):
        """The pointer is at `position`: the views that follow it run when it is over something else.
        With a button `held` it stays on what it was over, as hover does (gui_imgui_input.py): a
        drag that moves a part keeps it, and one that crosses others (a divider, a window) takes none."""
        self.position = position
        if held:
            return
        over, under = self.find(position)
        old, self.under = self.under, under
        if over == self.over:
            return
        self.over = over
        turned = len(under) != len(old) or any(a[:2] != b[:2] or a[2] is not b[2] for a, b in zip(under, old))
        self.wake([reader for reader in self.pointers
                   if (turned and reader in self.direct) or self.stale(reader)])

    # --- running the readers ---------------------------------------------------
    def stale(self, reader):
        """Whether one of `reader`'s questions has another answer by now."""
        for (name, func), (_, answer, pointing) in self.asked.get(reader, {}).items():
            if moved(answer, seen(self.spots(reader, name, func)), pointing):
                return True
        return False

    def wake(self, readers):
        """Run these readers again. Returns whether one runs in this flush: under a host with a tree,
        one that already ran in this frame runs in the next, as for any wake (`RetainedGui.flush`):
        no body runs twice in a frame."""
        cache = self.cache
        ran = cache.executor.ran_since if cache.hosted and cache.paced else None
        now = False
        for node in readers:
            if node in cache.records and node not in cache.stack:
                if ran is not None and ran(node, cache.since):
                    cache.wake_next(node)
                else:
                    cache.geometry.frozen.discard(node)
                    cache.graph.invalidate_node(node)
                    now = True
        if readers and cache.request_frame:
            cache.request_frame()
        return now

    def check(self):
        """Called where the cache flushes while a view has asked: when a view moved, was scrolled,
        came or went, told other parts or was given another object since the last look, the pointer
        is found again and each reader whose questions have another answer runs. Lever: `stamp` is
        what a look is skipped for."""
        cache = self.cache
        stamp = (cache.graph.visibility_revision(), self.revision)
        if stamp == self.stamp:
            return False
        self.stamp = stamp
        if self.pointers:
            # The pointer is still and what is under it may not be. (Never told of a move yet: where the host last saw it.)
            sample = cache.imgui_input.sample
            position = self.position if self.position is not None else sample[0] if sample is not None else None
            if position is not None and not (sample is not None and any(sample[1])):
                self.over, self.under = self.find(position)
        stack, records = cache.stack, cache.records
        return self.wake([reader for reader in self.asked
                          if reader not in stack and reader in records and self.stale(reader)])


def table():
    """The parts of the surface being drawn, made on first use. None outside an `@os_window`."""
    window = _window.get()
    if window is None:
        return None
    cache = window.cache
    parts = cache.parts
    if parts is None:
        parts = cache.parts = Parts(cache)
    return parts


class Measured:
    """`with part(value):` measures the block: the box around what it added to the view's draw list."""
    __slots__ = ('parts', 'value', 'draw', 'start')

    def __init__(self, parts, value):
        self.parts, self.value = parts, value

    def __enter__(self):
        import meltygui_imgui as imgui
        self.draw = imgui.get_window_draw_list()
        self.start = self.draw.vtx_buffer_size
        return self

    def __exit__(self, kind, error, trace):
        count = self.draw.vtx_buffer_size - self.start
        if kind is None and count > 0:
            floats = (ctypes.c_float * (count * FLOATS)).from_address(self.draw.vtx_buffer_data + self.start * VERTEX)
            across, down = floats[0::FLOATS], floats[1::FLOATS]
            left, top = min(across), min(down)
            self.parts.stage(self.value, (left, top, max(across) - left, max(down) - top))
        return False


class Stated:
    """`part(value, x, y, width, height)` said where it is: `with` adds nothing."""
    __slots__ = ()

    def __enter__(self):
        return self

    def __exit__(self, kind, error, trace):
        return False


STATED = Stated()


def part(value, x=None, y=None, width=0.0, height=0.0):
    """Say that what this view draws here shows `value`.

        with part(star):
            draw.add_circle_filled(x, y, 4.0, WHITE)

    The rectangle is the box around what the block draws, view calls in it included. Where
    nothing is drawn (a hit area, a texture another pass paints), state it in the view's own
    coordinates instead: `part(star, x, y, width, height)`. A block that draws nothing is no
    part, and an immediate root (`use_cache=False`) is no view of the graph: it has none.
    Nothing is kept until something in the process asks (`ARMED`): marking is free to add."""
    if not ARMED[0]:
        return STATED
    parts = table()
    if parts is None or not parts.cache.stack:
        return STATED
    if x is not None:
        parts.stage(value, (float(x), float(y), float(width), float(height)))
        return STATED
    return Measured(parts, value)


def where(value, within=None):
    """Every place `value` is drawn now, as `Spot`s in the asking view's own coordinates:
    `spot.x`, `spot.y`, `spot.width`, `spot.height`, `spot.visible`, `spot.pointed`, `spot.value`.
    The parts views marked come first, then the view calls given the value: such a spot is the
    whole rectangle of that view, unless the view marked the value itself. Only an object or a
    text is found through a view call: a view given a number is no place of that number, and a
    list computed anew is another object each time, so the view that marks `(results, index)`
    and the one that asks have to hold the same list. `within` keeps the
    places drawn by a view or inside it: a `@gui` view names every call of it (`where(star, sky)`),
    any other value the views given that value (`where(line, source)`: the editors of that source).
    The asking view runs again when the answer changes: a part moved, appeared or scrolled away,
    and, once it has read `spot.pointed`, the pointer came onto one or left it."""
    parts = table()
    return parts.where(value, within) if parts is not None else []


def shown(within=None):
    """Every part that is marked now, as `Spot`s: `spot.value` is what each was marked as. `within`
    narrows as for `where`: `shown(source)` is what the editors of that source have drawn, the
    lines in sight among it. The asking view runs again when one of them moved, came or went."""
    parts = table()
    return parts.shown(within) if parts is not None else []


def pointed(within=None):
    """The part the pointer is over, as a `Spot` in the asking view's coordinates, or None:
    `pointed().value` is what a view said it draws there. Where drawings overlap it is the one on
    top, while `spot.pointed` is true of each of them. `within` asks for the topmost one drawn by
    that view or inside it, as for `where`: `pointed(sky)`. A view given a number or text is
    looked through to the view around it. The asking view runs again when the pointer comes over
    another part."""
    parts = table()
    return parts.pointed(within) if parts is not None else None


# The three that ask are read through `__getattr__`: the first reading arms `part` for the process.
ASKING = {'where': where, 'shown': shown, 'pointed': pointed}
del where, shown, pointed


def arm():
    """Something asks from now on: `part` keeps what it is told. Armed inside a frame (the names
    were first read in a body), the views that ran before told nothing: each runs again next frame."""
    if ARMED[0]:
        return
    ARMED[0] = True
    window = _window.get()
    if window is not None:
        cache = window.cache
        for other in cache._windows or (cache,):
            for node in list(other.records):
                if other.paced:
                    other.wake_next(node)
                elif node not in other.stack:       # (a host without an input pass serves no `wake_next`)
                    other.graph.invalidate_node(node)


def __getattr__(name):
    found = ASKING.get(name)
    if found is None:
        raise AttributeError(name)
    arm()
    return found
