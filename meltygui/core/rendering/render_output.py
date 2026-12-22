"""A rendered view is an input. Keep local data with the capture, project only what is on screen."""
from dataclasses import dataclass, field
from functools import lru_cache
from typing import NamedTuple


@lru_cache(maxsize=128)
def reads(code):
    """Recognize only direct view(mapping['key']) reads. No evaluation and no matching on value."""
    import dis
    instructions = list(dis.get_instructions(code))
    found = {}
    for i, op in enumerate(instructions):
        if i < 3 or i + 1 == len(instructions) or op.opname != 'CALL' or op.arg != 1:
            continue
        owner, key, subscript = instructions[i - 3:i]
        if (owner.opname == 'LOAD_FAST' and key.opname == 'LOAD_CONST'
                and subscript.opname == 'BINARY_SUBSCR'):
            for offset in range(op.offset, instructions[i + 1].offset, 2):
                found[offset] = owner.argval, key.argval
    return found


def direct_read(parent, value):
    """Keep the caller's key as output metadata. Leave identity, arguments and types alone."""
    import sys
    frame = sys._getframe(2)
    for _ in range(3):
        if frame is None:
            break
        if frame.f_code is getattr(parent, '__code__', None):
            read = reads(frame.f_code).get(frame.f_lasti)
            if read and frame.f_locals.get(read[0]) is value:
                return (read[1],)
            break
        frame = frame.f_back


class Box(NamedTuple):
    x: float
    y: float
    right: float
    bottom: float

    @property
    def mid(self):
        return (self.y + self.bottom) * .5

    def contains(self, x, y):
        return self.x <= x < self.right and self.y <= y < self.bottom

    def cut(self, x, y, right, bottom):
        left, top = max(self.x, x), max(self.y, y)
        right, bottom = min(self.right, right), min(self.bottom, bottom)
        if left < right and top < bottom:
            return Box(left, top, right, bottom)


@dataclass(frozen=True, slots=True)
class View:
    node: int
    parent: int
    name: str
    origin: tuple
    clip: Box
    path: tuple
    identity: int
    editable: bool
    value: object = field(compare=False)
    output: object = field(compare=False)
    revision: int


def visible(cache, width, height):
    """An ancestor can move a whole cached subtree. Use the graph's final clip and origin."""
    graph = cache.graph
    screen = Box(0, 0, width, height)
    skipped = cache.layers.copy()
    for node in graph.visible_nodes():
        parent = graph.parent(node)
        if (node in skipped or parent in skipped or graph.is_portal(node)
                or (not parent and node not in cache.frame_roots)):
            skipped.add(node)
            continue
        clip = screen.cut(*graph.clip_rect(node))
        if clip:
            value, args = cache.invocations[node]
            output = cache.outputs.get(node)
            yield View(node, parent, cache.records[node][2].__name__, graph.origin(node), clip,
                       cache.paths.get(node), id(value), args.get('editable', True), value, output, id(output))


class Output:
    """Finite forward passes. A pass can read earlier renders, never its own previous output."""

    def __init__(self):
        self.last = ()
        self.stamp = None
        self.consumer = None

    def draw(self, cache, width, height):
        sample = cache.imgui_input.sample
        if not sample or not (cache.paths or cache.outputs or sample[3][1]):
            self.last, self.stamp, self.consumer = (), None, None
            return
        if self.consumer is None:
            from meltygui.view.common.links_view import Links
            self.consumer = Links()

        # An ordinary passive root with its own drawing and its own output on replay.
        def layer(view, value):
            previous = cache.frame_roots.copy()
            view(value, left=0., top=0., width=width, height=height)
            added = cache.frame_roots - previous
            cache.layers.update(added)
            return next((cache.outputs[n] for n in added if n in cache.outputs), ())

        def stamp():
            return cache.executor.runs, cache.graph.visibility_revision(), width, height

        if stamp() != self.stamp:
            views = tuple(visible(cache, width, height))
            if views != self.last:
                self.last = views
        self.consumer.draw(self.last, layer, cache, width, height)
        self.stamp = stamp()
