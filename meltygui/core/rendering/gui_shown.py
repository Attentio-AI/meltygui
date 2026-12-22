"""`shown(value)`: where a value is drawn, for a view that relates other views.

    @gui
    def link(input_value, other):
        for a in shown(input_value):            # the views drawing it under this window, nearest first, the asker left out
            a.left, a.top, a.width, a.height    # its box in the asker's own coordinates
            a.part('gain')                      # where it drew that part of the value: a box too, or None
            a.parts()                           # all of them by key
            a.pointed                           # the key of the part under the pointer
            a.wheel                             # wheel steps turned over it in this frame
            a.state                             # any parameter it holds, by name (the editor's `state.pane`)

The value is the join. The relating view is passed the objects the other views are passed and asks
where each is drawn: nothing is asked of those views or of the app. `shown(value, draw_editor)`
keeps the ones that view draws.

A part is named by the key of the data it shows, never by its value: two parts that show 12 are
still 'gain' and 'bias'. A view that draws its parts as views has named them already, by the `key=`
or `name=` each call needs for its identity (a collection's rows are the keys from the top, a tuple).
A view that paints its parts itself says where, a line a part:

    shows(key, left, top, width, height)        # in the body, in its own coordinates

Asking subscribes. The asker runs again when a view it was shown moved, scrolled, appeared or went,
when the pointer went to another of its parts, and after one ran (`stale`, called by
`RetainedGui.flush` only while some view asks). It runs in that same frame when it has not run in it
yet, and ahead of the views that are about to run: a wheel turned over one of them reaches the asker
first, which may put that view where the relation wants it before it draws. Levers: what counts as a
change is `Shown.look`; which views come first, `find`.
"""
from meltygui.core.rendering.gui_prototype import _window
from meltygui.core.rendering.retained_gui_prototype import _alias


class Part:
    """A box a view's body said it drew a key in (`shows`), as the asking view sees it."""
    __slots__ = ('left', 'top', 'width', 'height')

    def __init__(self, left, top, width, height):
        self.left, self.top, self.width, self.height = left, top, width, height


class Shown:
    """One view a value is drawn in, as the asking view sees it."""
    __slots__ = ('cache', 'node', 'asker')

    def __init__(self, cache, node, asker):
        self.cache, self.node, self.asker = cache, node, asker

    def box(self):
        """(left, top, width, height) from the asker's corner."""
        graph = self.cache.graph
        return (*graph.origin(self.node, self.asker), *graph.rect(self.node)[2:])

    def place(self):
        """Its box and (scroll x, scroll y): how far it is scrolled, or the scrolling view directly inside it (an
        editor's pane)."""
        graph = self.cache.graph
        scroller = next((node for node in (self.node, *graph.info(self.node)['children']) if graph.is_scrollable(node)), 0)
        return (*self.box(), *(graph.state(scroller).scroll_offset if scroller else (0., 0.)))

    left = property(lambda self: self.box()[0])
    top = property(lambda self: self.box()[1])
    width = property(lambda self: self.box()[2])
    height = property(lambda self: self.box()[3])

    def __getattr__(self, name):
        """A parameter of the view, as it holds it."""
        return getattr(self.cache.states[self.node], name)

    def parts(self):
        """{key: where it drew that part}: the views it called with a `key=` or a `name=` (each a `Shown`), and the
        boxes its body gave with `shows` (each a `Part`). Both have `left`, `top`, `width` and `height`. One question
        about a view and this, however many parts it has, is the cheap way to read them all."""
        cache, found = self.cache, {}
        for child in cache.graph.info(self.node)['children']:
            key = cache.named.get(child)
            if key is not None and key != '':
                found[key] = Shown(cache, child, self.asker)
        said = painted(cache, self.node)
        if said:
            left, top = cache.graph.origin(self.node, self.asker)
            for key, (x, y, width, height) in said.items():
                found[key] = Part(left + x, top + y, width, height)
        return found

    def part(self, key):
        """Where it drew the part `key`, or None when it is not drawn."""
        return self.parts().get(key)

    def holds(self, node, within=False):
        """Whether `node` is this view or a view inside it; `within`: whether this view is `node` or inside it."""
        graph, inner, outer = self.cache.graph, node, self.node
        if within:
            inner, outer = outer, inner
        while inner and graph.contains(inner):
            if inner == outer:
                return True
            inner = graph.parent(inner)
        return False

    @property
    def pointed(self):
        """The key of its part under the pointer; None when the pointer is elsewhere or on none."""
        return self.under(around(self.cache))

    def under(self, hovered):
        """`pointed`, given the view the pointer is on and the views around it, innermost first (`around`)."""
        cache = self.cache
        if self.node in hovered:
            at = hovered.index(self.node)
            key = cache.named.get(hovered[at - 1]) if at else None
            if key is not None and key != '':
                return key
        elif not (hovered and self.holds(hovered[0], True)):
            return None        # (a view that only paints lets the pointer through: it is then on a view around it)
        said, sample = painted(cache, self.node), cache.imgui_input.sample
        if said and sample is not None:
            x, y = cache.graph.local(self.node, sample[0][0] - cache.origin[0], sample[0][1] - cache.origin[1])
            for key, (left, top, width, height) in said.items():
                if left <= x < left + width and top <= y < top + height:
                    return key
        return None

    @property
    def wheel(self):
        """Wheel steps turned over the view in this frame, away from the user counting up: whether or not a
        scroll view inside it took them. 0.0 when it did not turn there."""
        turned = self.cache.imgui_input.turned
        return turned[1] if turned is not None and self.holds(turned[0]) else 0.

    def look(self, hovered=None):
        """What the asker is run again for when it changes: where the view is and which part is pointed at."""
        return self.node, self.place(), self.under(around(self.cache) if hovered is None else hovered)


def around(cache):
    """The view the pointer is on and the views around it, innermost first."""
    graph, node, found = cache.graph, cache.imgui_input.hover, []
    while node and graph.contains(node):
        found.append(node)
        node = graph.parent(node)
    return found


class Asking:
    """What one run of a view asked: `began` and `done` are Executor.runs at its first question and at the first
    look after it, `answers` each question's views as they looked then, `told` whether it was marked to run for
    them (NOW: in this flush, LATER: it had run in that frame, so in the next)."""
    __slots__ = ('began', 'done', 'told', 'answers')

    def __init__(self, began):
        self.began, self.done, self.told, self.answers = began, None, None, {}


NOW, LATER = 'now', 'later'


def find(cache, asker, alias, func):
    """The views passed the value aliased `alias` (drawn by `func`, when given), `asker` left out. Nearest first:
    the one that shares the closest view around it with the asker, so of two copies of a panel the asker's own."""
    records, parent = cache.records, cache.graph.parent
    found = [node for node in cache.graph.peers(alias)
             if node != asker and node in records and (func is None or records[node][2] is func)]
    if asker and len(found) > 1:
        above, node = [], asker
        while node:
            node = parent(node)
            above.append(node)

        def far(node):
            while node not in above:
                node = parent(node)
            return above.index(node)
        found.sort(key=lambda node: (far(node), node))
    else:
        found.sort()
    return [Shown(cache, node, asker) for node in found]


def shown(value, view=None):
    """The views `value` is drawn in under this window, as `Shown`, nearest first; `view` keeps the ones that view
    draws. Asked from a view's body, which then runs again when the answer or one of those views changes."""
    cache = _window.get().cache
    asker = cache.stack[-1] if cache.stack else 0
    func = getattr(view, '__gui_definition__', (view,))[0]
    found = find(cache, asker, _alias(value), func)
    if asker:
        asking = cache.asking.get(asker)
        if asking is None or cache.executor.ran_since(asker, asking.began):
            asking = cache.asking[asker] = Asking(cache.executor.runs)
        asking.answers[_alias(value), func] = [item.look() for item in found]
    return found


def shows(key, left, top, width, height):
    """Said in a view's body: the part `key` of its value is drawn in this box, in the view's own coordinates.
    What a run says replaces what the run before it said."""
    cache = _window.get().cache
    node = cache.stack[-1]
    said = cache.showing.get(node)
    if said is None or cache.executor.ran_since(node, said[0]):
        said = cache.showing[node] = (cache.executor.runs, cache.graph.info(node)['executions'], {})
    said[2][key] = (left, top, width, height)


def painted(cache, node):
    """{key: box} of what the last run of `node` said with `shows`."""
    said = cache.showing.get(node)
    if said is None:
        return None
    if cache.graph.info(node)['executions'] > said[1] + 1:
        del cache.showing[node]            # it ran again and said nothing
        return None
    return said[2]


def stale(cache):
    """Mark the views whose answers changed to run: in this flush, or in the next frame for one that ran in this one."""
    ran, runs, records, turned = cache.executor.ran_since, cache.executor.runs, cache.records, cache.imgui_input.turned
    graph, hovered = cache.graph, around(cache)
    for asker, asking in tuple(cache.asking.items()):
        if asking.done is None:
            asking.done = runs
        elif asker not in records or ran(asker, asking.done):
            del cache.asking[asker]        # it went, or ran again and asked nothing
            continue
        again = cache.paced and ran(asker, cache.since)        # it ran in this frame: no body runs twice in one
        if asking.told is NOW or (asking.told is LATER and again):
            continue

        def changed(alias, func, was):
            now = find(cache, asker, alias, func)
            return (any(ran(node, asking.began) for node, *_ in was) or was != [item.look(hovered) for item in now]
                    or (turned is not None and not again and any(item.holds(turned[0]) for item in now)))

        if asking.told is LATER or any(changed(*question, was) for question, was in asking.answers.items()):
            if again:
                asking.told = LATER
                cache.wake_next(asker)
                continue
            node = graph.parent(asker)
            while node and not graph.dirty(node):
                node = graph.parent(node)
            if node:
                # A view around it is about to run: that one calls it in this frame, with what it has for it now
                # (a result just computed). A run here, ahead of that, would be one of two.
                continue
            # (One told LATER is in its next frame here: it runs now, ahead of the views about to run.)
            asking.told = NOW
            graph.invalidate_node(asker)
