"""Resolve each real clip against its enclosing clip, including coincident sides.

Retained views run in their new bounds. A raw push translates the drawing
already written in its caller's space. The capture owns its drawing and hits.
"""
from collections import namedtuple

from . import relative_style as rules


ZERO = rules.NO_SIDES
Frame = namedtuple('Frame', 'layers was via shift hold order', defaults=(None, None, ZERO, None, 0))
ROOT = Frame(())


def origin(cache, node):
    frame = cache.levels.coordinates.get(node)
    if frame is not None:
        return frame
    graph = cache.graph
    if not graph.parent(node) or graph.is_portal(node):
        return ROOT
    root = cache.geometry.portal(node)
    if not root:
        root = node
        while graph.parent(root):
            root = graph.parent(root)
    x, y = graph.origin(node, root)
    _, _, w, h = graph.rect(node)
    _, _, width, height = graph.rect(root)
    return Frame(((rules.Sides((x, y, width-x-w, height-y-h)), 0),))


def offsets(entries, frame, distances, wraps=(False, False)):
    """Each layer inherits the last layer's displacement, in inward pixels."""
    delta = rules.Sides(distances)
    layers = []
    for i, entry in enumerate(entries):
        if i < len(frame.layers):
            parent, depth = frame.layers[i]
        else:
            # The style began inside a clip that has already been placed.
            parent, depth = frame.layers[-1][0] if frame.layers else ZERO, 0
        if entry[0] == 'add':
            delta = delta + entry[1]
        else:
            result = rules.space(entry, parent, delta, parent + delta, depth, kind='clip')
            if result is not None:
                delta = result - parent
        if wraps[0] or wraps[1]:
            # A wrapping span is measured by the content. Move both ends together.
            l, t, r, b = delta
            delta = rules.Sides((l, t, distances[2]+distances[0]-l if wraps[0] else r,
                                  distances[3]+distances[1]-t if wraps[1] else b))
        layers.append((parent + delta, depth + 1))
    return tuple(layers), delta - distances


class Drawing:
    """Resolve explicit pushes as they happen. The binding tracks push and pop."""
    __slots__ = 'entries', 'frame', 'regions', 'log', 'work'

    def __init__(self, entries, frame, log, work=None):
        self.entries, self.frame = entries, frame
        self.log, self.work = log, work
        self.regions = {}

    def __call__(self, index, parent, rect, outer):
        frame, placed, _ = self.regions.get(parent, (self.frame, outer, None))
        l, t, r, b = rect
        distances = l-outer[0], t-outer[1], outer[2]-r, outer[3]-b
        layers, shift = offsets(self.entries, frame, distances)
        now = (placed[0]+distances[0]+shift[0], placed[1]+distances[1]+shift[1],
               placed[2]-distances[2]-shift[2], placed[3]-distances[3]-shift[3])
        self.regions[index] = Frame(layers), now, rect
        self.log.append((index, parent, rect, now, shift, self.frame.via if self.work else None))
        return now

    def current(self, imgui):
        if self.regions:
            index = imgui.core._clip_current()
            if index in self.regions:
                return index, self.regions[index], len(self.log)
        return None


def flow(cache, node, capture, context):
    """Keep clip history across style changes in a single run of the view."""
    drawing = cache.levels.drawing.get(node)
    if context.clips:
        if capture._clip_log is None:
            capture._clip_log = []
        if drawing is None or drawing.log is not capture._clip_log:
            drawing = Drawing(context.clips, origin(cache, node), capture._clip_log)
            cache.levels.drawing[node] = drawing
        drawing.entries = context.clips
    else:
        cache.levels.drawing.pop(node, None)
        drawing = None
    cache.imgui.core._clip_stack(capture, drawing, bool(context.hierarchy))


def place(cache, parent, entries, rect, wraps):
    """Only the change in local distance belongs on the child."""
    graph = cache.graph
    x, y, w, h = rect
    drawing = cache.levels.drawing.get(parent)
    raw = drawing.current(cache.imgui) if drawing else None
    if raw:
        index, (frame, now, (left, top, right, bottom)), order = raw
        sides = x-left, y-top, right-x-w, bottom-y-h
        via = 'raw', parent, index
        # The binding translates the child image when its raw parent closes.
        loss = right-left-now[2]+now[0], bottom-top-now[3]+now[1]
    else:
        frame = origin(cache, parent)
        width, height = graph.constraints(parent)
        if width < 0 or height < 0:
            _, _, vw, vh = graph.rect(parent)
            width, height = (vw if width < 0 else width), (vh if height < 0 else height)
        sides = x, y, width-x-w, height-y-h
        via = None
        order = len(drawing.log) if drawing else 0
        loss = 0., 0.
    layers, shift = offsets(entries, frame, sides, wraps)
    l, t, r, b = shift
    result = x+l, y+t, max(1., w-l-r-loss[0]), max(0., h-t-b-loss[1])
    return result, Frame(layers, rect, via, shift, order=order)


def push_pane(layout, index, rect, width, height):
    """The layout already solved this clip. Only its descendants take another stop."""
    cache, owner = layout.manager.cache, layout.owner
    imgui, context = cache.imgui, rules.NOW[0]
    capture = cache.captures[owner]
    previous = cache.levels.drawing.get(owner)
    restore = previous.work if previous and previous.work else ZERO
    x, y = rect[:2]
    w, h = imgui.get_content_region_available()
    work = x, y, max(0., restore[2])+w-width, max(0., restore[3])+h-height
    inspect = bool(context.hierarchy)
    imgui.core._clip_stack(capture, None, False, work)
    try:
        imgui.push_clip_rect(*rect, True)
    except BaseException:
        imgui.core._clip_stack(capture, previous, inspect, restore)
        raise
    if capture._clip_log is None:
        capture._clip_log = []
    drawing = Drawing(context.clips, cell(cache, layout, index), capture._clip_log, work)
    cache.levels.drawing[owner] = drawing
    imgui.core._clip_stack(capture, drawing, inspect)
    imgui.set_cursor_screen_pos((x, y))
    return capture, previous, inspect, restore


def pop_pane(layout, flow):
    cache = layout.manager.cache
    capture, previous, inspect, restore = flow
    cache.imgui.pop_clip_rect()
    if previous is None:
        cache.levels.drawing.pop(layout.owner, None)
    else:
        cache.levels.drawing[layout.owner] = previous
    cache.imgui.core._clip_stack(capture, previous, inspect, restore)


def panes(cache, owner, padding, entries):
    scope = cache.geometry.cell_scope
    if scope and scope[0].owner == owner:
        parent, index = scope
        layers, shift = offsets(entries, cell(cache, parent, index), (padding-parent.padding,)*4)
        outer = shift + parent.outer
    else:
        layers, outer = offsets(entries, origin(cache, owner), (padding,)*4)
        shift = outer
    # Reserve the next level before the first pane runs, so a view can
    # push its divider without asking an earlier sibling to run again.
    hold = offsets(entries, Frame(layers), ZERO)[1]
    return Frame(layers, shift=shift, hold=hold), tuple(max(-padding, v) for v in outer)


def cell(cache, layout, index):
    """Keep the pane's solved position for children drawing independently."""
    frame = layout.coordinates
    base = origin(cache, layout.owner)
    ox, oy = cache.geometry.position(layout.owner)
    _, _, width, height = cache.graph.rect(layout.owner)
    x, y, w, h = cache.geometry.cell_rect(layout, index)
    rect = x-ox, y-oy, width-(x-ox)-w, height-(y-oy)-h
    layers = []
    for j, (_, depth) in enumerate((frame or base).layers):
        under = base.layers[min(j, len(base.layers)-1)][0] if base.layers else ZERO
        layers.append((under + rect, depth))
    if not layers:
        layers.append((rules.Sides(rect), 0))
    return Frame(tuple(layers), via=('cell', layout.identity, index))


def inside(cache, layout, index, entries):
    frame = cell(cache, layout, index)
    layers, extra = offsets(entries, frame, ZERO)
    return Frame(layers, via=frame.via, shift=extra), (extra if any(extra) else None)


Clip = namedtuple('Clip', 'key parent kind name was now shift depth')


def tree(cache):
    """Resolved clips in tree order: rectangles are in window
    coordinates, `was` as written and `now` as placed. `shift` is how far
    each side moved inward against the clip that holds it."""
    levels, graph, geometry = cache.levels, cache.graph, cache.geometry
    found = {}

    def position(node):
        # Use the same translation as pointer routing, including enclosing raw clips.
        dx, dy = graph.local(node, 0., 0.)
        return -dx, -dy
    for node, frame in levels.coordinates.items():
        record = cache.records.get(node)
        if record is None:
            continue
        x, y = position(node)
        _, _, w, h = graph.rect(node)
        above = graph.parent(node)
        was = None
        if frame.was is not None:
            was = x-frame.shift[0], y-frame.shift[1], frame.was[2], frame.was[3]
        found['view', node] = [frame.via or ('view', above), 'view', record[2].__name__, was, (x, y, w, h),
                               frame.shift or ZERO]
    for node, capture in cache.captures.items():
        log = capture._clip_log
        if not log:
            continue
        x, y = position(node)
        for index, parent, was, now, shift, container in log:
            above = ('raw', node, parent) if parent >= 0 else container or ('view', node)
            found['raw', node, index] = [above, 'raw', 'push', *(
                (x+r[0], y+r[1], r[2]-r[0], r[3]-r[1]) for r in (was, now)), shift]
    for layout in geometry.layouts.values():
        if not layout.clips:
            continue
        scope = layout._parent
        above = ('cell', scope[0].identity, scope[1]) if scope and scope[0].owner == layout.owner else ('view', layout.owner)
        for index in range(len(layout)):
            x, y, w, h = geometry.cell_rect(layout, index)
            x, y = x-geometry.offset[0], y-geometry.offset[1]
            l, t, r, b = layout.outer
            found['cell', layout.identity, index] = [above, 'pane', ('column', 'row')[layout.axis] + f' {index}',
                                                      (x-l, y-t, w+l+r, h+t+b), (x, y, w, h),
                                                      layout.coordinates.shift]
    # Parents first, each clip directly under the one that holds it.
    kids = {}
    for key, row in found.items():
        kids.setdefault(row[0] if row[0] in found else None, []).append(key)
    rows = []

    # Interleave retained calls and explicit pushes without counting the
    # compositor's image crops as style levels.
    def order(key):
        if key[0] == 'raw':
            return key[2]
        if key[0] == 'view':
            return levels.coordinates[key[1]].order
        return 0

    for siblings in kids.values():
        siblings.sort(key=order)

    def walk(key, depth):
        rows.append(Clip(key, *found[key], depth))
        for kid in kids.get(key, ()):
            walk(kid, depth+1)

    for key in kids.get(None, ()):
        walk(key, 0)
    return rows
