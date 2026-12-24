"""Resolve each real clip against its enclosing clip, including coincident sides.

Retained views run in their new bounds. A raw push translates the drawing
already written in its caller's space. The capture owns its drawing and hits.
"""
from collections import namedtuple

from . import relative_style as rules


ZERO = rules.NO_SIDES
Frame = namedtuple('Frame', 'layers was via shift order', defaults=(None, None, ZERO, 0))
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
    return Frame(((rules.Sides((x, y, x+w, y+h)), 0),))


def extents(entries, frame, rect, wraps=(False, False)):
    """Resolve left and top first, then measure the far edges from that corner."""
    layers = []
    delta = rules.Sides(rect)
    for i, entry in enumerate(entries):
        if i < len(frame.layers):
            reference, depth = frame.layers[i]
        else:
            reference, depth = frame.layers[-1][0] if frame.layers else ZERO, 0
        x, y = reference[:2]
        if entry[0] == 'add':
            moved = delta + entry[1]
        else:
            # A rule may name all four sides. The second pair receives the
            # resolved child origin, so parent + delta preserves the span.
            parent = rules.Sides((x, y, x+delta[0], y+delta[1]))
            result = rules.space(entry, parent, delta, parent + delta, depth, kind='clip')
            moved = delta if result is None else result - parent
            if moved[:2] != delta[:2]:
                parent = rules.Sides((x, y, x+moved[0], y+moved[1]))
                result = rules.space(entry, parent, delta, parent + delta, depth, kind='clip')
                far = delta if result is None else result - parent
                moved = rules.Sides((*moved[:2], *far[2:]))
        l, t, w, h = moved
        if wraps[0] or wraps[1]:
            w, h = rect[2] if wraps[0] else w, rect[3] if wraps[1] else h
            moved = rules.Sides((l, t, w, h))
        layers.append((rules.Sides((x+l, y+t, x+l+w, y+t+h)), depth+1))
        delta = moved
    return tuple(layers), delta - rect


def _insets(shift):
    """Convert position and size changes to the solver's four inward distances."""
    x, y, w, h = shift
    return rules.Sides((x, y, -x-w, -y-h))


class Drawing:
    """Resolve explicit pushes as they happen. The binding tracks push and pop."""
    __slots__ = 'entries', 'frame', 'regions', 'log', 'work', 'pane'

    def __init__(self, entries, frame, log, work=None, pane=None):
        self.entries, self.frame = entries, frame
        self.log, self.work = log, work
        self.regions = {}
        self.pane = pane

    def __call__(self, index, parent, rect, outer):
        if self.pane is not None:
            # The pane already took its level. Only ImGui measurement needs
            # the open-ended edge on a wrapping axis.
            pane, self.pane = self.pane, None
            return pane
        frame, placed, _ = self.regions.get(parent, (self.frame, outer, None))
        l, t, r, b = rect
        local = l-outer[0], t-outer[1], r-l, b-t
        layers, shift = extents(self.entries, frame, local)
        x, y = placed[0]+local[0]+shift[0], placed[1]+local[1]+shift[1]
        now = x, y, x+max(0., local[2]+shift[2]), y+max(0., local[3]+shift[3])
        self.regions[index] = Frame(layers), now, rect
        self.log.append((index, parent if parent in self.regions else -1,
                         rect, now, shift, self.frame.via if self.work else None))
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
    grow = node in cache.levels.coordinates and not cache.graph.is_scrollable(node)
    cache.imgui.core._clip_stack(capture, drawing, bool(context.hierarchy), grow=grow)


def place(cache, parent, entries, rect, wraps):
    """Only the change in local distance belongs on the child."""
    x, y, w, h = rect
    drawing = cache.levels.drawing.get(parent)
    raw = drawing.current(cache.imgui) if drawing else None
    if raw:
        index, (frame, _, (left, top, _, _)), order = raw
        local = x-left, y-top, w, h
        via = 'raw', parent, index
    else:
        frame = origin(cache, parent)
        local = rect
        via = None
        order = len(drawing.log) if drawing else 0
    layers, shift = extents(entries, frame, local, wraps)
    dx, dy, dw, dh = shift
    result = x+dx, y+dy, min(8192., max(1., w+dw)), max(0., h+dh)
    return result, Frame(layers, rect, via, shift, order)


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
    if capture._clip_log is None:
        capture._clip_log = []
    frame, _ = extent_cell(layout, index)
    drawing = Drawing(context.clips, frame, capture._clip_log, work, (x, y, x+width, y+height))
    imgui.core._clip_stack(capture, drawing, inspect, work)
    try:
        imgui.push_clip_rect(*rect, True)
    except BaseException:
        imgui.core._clip_stack(capture, previous, inspect, restore)
        raise
    cache.levels.drawing[owner] = drawing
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


def extent_cell(layout, index):
    """Place a cell in the local space of its enclosing view or nested pane."""
    manager = layout.manager
    x, y, w, h = manager.cell_bounds(layout, index)
    pad = layout.padding
    key = 'cell', layout.identity, index
    scope = layout._parent
    if scope and scope[0].owner == layout.owner:
        parent, owner_index = scope
        parent_frame, parent_insets = extent_cell(parent, owner_index)
        px, py, _, _ = manager.cell_bounds(parent, owner_index)
        left, top = px + parent.padding, py + parent.padding
        carry = parent_insets[0]-parent.padding, parent_insets[1]-parent.padding
    else:
        parent_frame = origin(manager.cache, layout.owner)
        left, top = manager.position(layout.owner)
        carry = 0., 0.
    rect = x+pad-left, y+pad-top, max(0., w-2*pad), max(0., h-2*pad)
    layers, shift = extents(layout.clips, parent_frame, rect)
    if not layers:
        layers = ((rules.Sides((x+pad, y+pad, x+w-pad, y+h-pad)), 0),)
    total = shift + (carry[0], carry[1], 0., 0.)
    return Frame(layers, via=key, shift=shift), _insets(total) + pad


def inside(cache, layout, index, entries):
    frame, _ = extent_cell(layout, index)
    _, _, w, h = cache.geometry.cell_rect(layout, index)
    layers, shift = extents(entries, frame, (0., 0., w, h))
    return Frame(layers, via=frame.via, shift=shift), (_insets(shift) if any(shift) else None)


Clip = namedtuple('Clip', 'key parent kind name was now shift depth clamped')


def tree(cache):
    """Resolved clips in tree order: rectangles are in window
    coordinates. Keep the authored, placed and containing bounds separate."""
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
            shift = extent_cell(layout, index)[0].shift
            was = x-shift[0], y-shift[1], w-shift[2], h-shift[3]
            found['cell', layout.identity, index] = [above, 'pane', ('column', 'row')[layout.axis] + f' {index}',
                                                      was, (x, y, w, h), shift]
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
        index = len(rows)
        rows.append(None)
        x, y, w, h = found[key][4]
        right, bottom = x+w, y+h
        wall = key[0] == 'view' and graph.is_scrollable(key[1])
        for kid in kids.get(key, ()):
            a, b, cw, ch = walk(kid, depth+1)
            if not wall and cw > 0 and ch > 0:
                x, y = min(x, a), min(y, b)
                right, bottom = max(right, a+cw), max(bottom, b+ch)
        bounds = x, y, right-x, bottom-y
        rows[index] = Clip(key, *found[key], depth, bounds)
        return bounds

    for key in kids.get(None, ()):
        walk(key, 0)
    return rows
