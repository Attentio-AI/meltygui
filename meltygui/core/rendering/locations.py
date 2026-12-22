"""Retained data addresses. Rectangles live for one presentation only."""
from bisect import bisect_left, bisect_right
from collections import defaultdict
from functools import lru_cache
from typing import NamedTuple


class Span(NamedTuple):
    line: int
    col: int
    last: int
    end: int


class Mark(NamedTuple):
    node: int
    rect: tuple
    clip: tuple
    part: tuple
    hidden: str = ''
    tail: float = 0.


def address(value):
    from meltygui.model.source_scope_model import Scope
    from meltygui.model.tree_model import Branch
    if isinstance(value, Scope):
        return value.file, value.key_path
    if isinstance(value, Branch):
        return value.tree.source, value.path
    return value, ()


def inside(rect, point):
    x, y = point
    return rect[0] <= x < rect[2] and rect[1] <= y < rect[3]


def intersect(a, b):
    x, y = max(a[0], b[0]), max(a[1], b[1])
    r, s = min(a[2], b[2]), min(a[3], b[3])
    if r > x and s > y:
        return x, y, r, s


def direct(cache, parent):
    """Recognize direct constant subscriptions of a view's input, without re-evaluating code."""
    import sys
    fn = cache.records[parent][2]
    code = getattr(fn, '__code__', None)
    if code is None:
        return
    frame = sys._getframe(1)
    while frame and frame.f_code is not code:
        frame = frame.f_back
    if frame:
        return reads(code).get(frame.f_lasti)


@lru_cache(128)
def reads(code):
    import dis
    ops = list(dis.get_instructions(code))
    result = {}
    for i, op in enumerate(ops):
        if op.opname != 'LOAD_FAST' or op.arg != 0 or not i or ops[i-1].opname not in ('LOAD_GLOBAL', 'LOAD_ATTR'):
            continue
        keys = []
        j = i + 1
        while j + 1 < len(ops) and ops[j].opname == 'LOAD_CONST' and ops[j+1].opname == 'BINARY_SUBSCR':
            keys.append(ops[j].argval)
            j += 2
        if not keys:
            continue
        # Reject computed values, extra calls, dynamic keys and control flow.
        start = j
        while j < len(ops) and ops[j].opname in ('LOAD_CONST', 'LOAD_FAST'):
            j += 1
        argc = 1 + j - start
        if j < len(ops) and ops[j].opname == 'KW_NAMES':
            j += 1
        if j < len(ops) and ops[j].opname == 'CALL' and ops[j].arg == argc:
            # CPython may report an inline cache following the CALL while it is suspended.
            stop = ops[j+1].offset if j + 1 < len(ops) else ops[j].offset + 2
            for offset in range(ops[j].offset, stop, 2):
                result[offset] = tuple(keys)
    return result


class Locations:
    def __init__(self):
        self.views = {}
        self.fields = {}
        self.inputs = {}
        self.by_identity = defaultdict(set)
        self.shared = set()
        self.comparisons = {}
        self.held = self.pin = None

    def bind(self, cache, node, parent, parts, value, scalar):
        if node in self.inputs or node in self.fields:
            self.retire(node)
        if scalar and not parts and parent in cache.invocations and type(cache.invocations[parent][0]) in (dict, list):
            parts = direct(cache, parent)
        if parts:
            self.fields[node] = parent, parts
        elif not scalar:
            root = self.inputs[node] = id(value)
            group = self.by_identity[root]
            group.add(node)
            if len(group) > 1:
                self.shared.add(root)

    def retire(self, node):
        self.views.pop(node, None)
        self.fields.pop(node, None)
        self.comparisons.pop(node, None)
        root = self.inputs.pop(node, None)
        if root is not None:
            group = self.by_identity[root]
            group.remove(node)
            if len(group) < 2:
                self.shared.discard(root)
            if not group:
                del self.by_identity[root]

    def compare(self, cache, model):
        self.comparisons[cache.current] = model, model.changes(cache), model.versions

    def present(self, cache, dl, origin, windows):
        if not (self.shared or len(self.views) > 1 or self.comparisons) or (windows and cache.focus.stack):
            return
        from meltygui.core.rendering.connections import paint
        imgui = cache.imgui
        frame = Frame(self, cache, origin)
        point = tuple(imgui.get_mouse_pos())
        hit = frame.at(point)
        if imgui.is_mouse_clicked(0):
            self.held = hit
            self.pin = None
        elif not imgui.is_mouse_down(0):
            self.held = None
        if imgui.is_mouse_clicked(2):
            self.pin = None if self.pin == hit else hit
            if self.pin:
                frame.follow(self.pin, point)
        active = self.held or self.pin or hit
        paint(dl, frame.links(active, point))


class Frame:
    """Bidirectional map for this surface. Read native clips after the last layout flush."""

    def __init__(self, locations, cache, origin):
        self.cache, self.graph, self.origin = cache, cache.graph, origin
        self.locations = locations
        self.views = defaultdict(dict)
        self.marks = defaultdict(list)
        self.tables = {}
        for node, view in locations.views.items():
            if self.clip(node):
                self.views[id(view.root)][node] = view
        for node, (parent, path) in locations.fields.items():
            if rect := self.clip(node):
                owner = locations.views.get(parent)
                if owner is None:
                    root = cache.invocations[parent][0]
                    mark = Mark(node, rect, rect, path)
                else:
                    root, path = owner.root, owner.prefix + path
                    mark = Mark(parent, rect, self.clip(parent), path)
                    self.tables[parent, path] = mark
                self.marks[id(root), path].append(mark)
        for root in locations.shared:
            for node in locations.by_identity[root]:
                if node not in locations.views and (rect := self.clip(node)):
                    self.marks[root, ()].append(Mark(node, rect, rect, ()))

        self.ribbons = tuple(self.differences())
    def clip(self, node):
        a, b, c, d = self.graph.clip_rect(node)
        x, y = self.origin
        if c > a and d > b:
            return x+a, y+b, x+c, y+d

    def at(self, point):
        """Pick a field before its parent. A table's key and control denote the same data."""
        for key, marks in self.marks.items():
            if key[1] and any(m.rect[1] <= point[1] < m.rect[3] and inside(m.clip, point) for m in marks):
                return key
        for root, owners in self.views.items():
            for node, view in owners.items():
                if hasattr(view, 'at') and inside(self.clip(node), point):
                    x, y = self.origin
                    part = view.at(*self.graph.local(node, point[0] - x, point[1] - y))
                    if part:
                        if not isinstance(part, Span):
                            for n in range(len(part)-1, 0, -1):
                                marks = self.marks.get((root, part[:n]), ())
                                if any(m.rect[0] - m.clip[0] > 40 for m in marks):
                                    return root, part[:n]
                        return root, part
        for _, a, b in self.ribbons:
            if over_ribbon(point, a, b):
                target = b if a.hidden else a
                return id(self.locations.views[target.node].root), target.part
        for key, marks in self.marks.items():
            if not key[1] and any(inside(m.rect, point) for m in marks):
                return key

    def where(self, key, hidden=False):
        """All representations. Resolve unmounted rows only on demand."""
        root, path = key
        yield from self.marks.get(key, ())
        for node, view in self.views.get(root, {}).items():
            clip = self.clip(node)
            if not path:
                yield Mark(node, clip, clip, ())
            elif hasattr(view, 'span'):
                span = view.span(path)
                if span is None:
                    continue
                x, y = self.graph.origin(node)
                x, y = x + self.origin[0], y + self.origin[1]
                (l, t, r, b), reason = view.where(span, *self.graph.rect(node)[2:])
                rect = intersect((l+x, t+y, r+x, b+y), clip)
                if rect:
                    tail = view.tail(span) if not reason and not isinstance(path, Span) else 0.
                    yield Mark(node, rect, clip, span, reason, min(clip[2] - 3., x + tail) if tail else 0.)
            elif hidden and not isinstance(path, Span) and (node, path) not in self.tables:
                for n in range(len(path)-1, 0, -1):
                    if ancestor := self.tables.get((node, path[:n])):
                        yield Mark(node, ancestor.rect, clip, path, 'closed')
                        break
                else:
                    if target := view.row(path):
                        below = target[0] * view.line > self.cache.states[node].scroll_offset[1]
                        y = clip[3] - 5 if below else clip[1] + 1
                        yield Mark(node, (clip[0]+6, y, clip[0]+25, y+4), clip, path, 'below' if below else 'above')

    def follow(self, key, point):
        targets = list(self.where(key, True))
        for _, left, right in self.ribbons:
            if self.matches(targets, point, left, right):
                targets.extend((left, right))
        for mark in targets:
            if mark.hidden and not inside(mark.clip, point):
                self.locations.views[mark.node].reveal(self.cache, mark.node, mark.part)

    def differences(self):
        for model, changes, versions in self.locations.comparisons.values():
            if not changes or versions != model.versions:
                continue
            roots = tuple(map(id, model.files))
            indices = set()
            for side, root in enumerate(roots, 1):
                for node, view in self.views.get(root, {}).items():
                    if hasattr(view, 'extents'):
                        for low, high in view.extents(self.graph.rect(node)[3]):
                            first = bisect_left(changes, low, key=lambda pair: pair[side][2])
                            stop = bisect_right(changes, high, key=lambda pair: pair[side][0])
                            indices.update(range(first, stop))
            for i in sorted(indices):
                kind, a, b = changes[i]
                for left in self.where((roots[0], Span(*a))):
                    for right in self.where((roots[1], Span(*b))):
                        if not (left.hidden and right.hidden):
                            yield kind, left, right

    @staticmethod
    def matches(targets, point, left, right):
        if over_ribbon(point, left, right):
            return True
        for side in (left, right):
            if inside(side.clip, point) and side.rect[1] <= point[1] < side.rect[3]:
                return True
            if any(m.node == side.node and overlaps(m.part, side.part) for m in targets):
                return True
        return False

    def links(self, active, point):
        focus = list(self.where(active, True)) if active else []
        related = []
        for kind, a, b in self.ribbons:
            hot = self.matches(focus, point, a, b)
            if hot:
                related.extend((a, b))
            yield kind, a, b, hot
        focused = []
        for key in self.marks.keys() | ({active} if active else set()):
            if key != active and (not key[1] or (len(focus) >= 2 and not related)):
                continue
            visible = focus.copy() if key == active else [m for m in self.where(key) if not m.hidden]
            visible.sort(key=lambda m: m.rect[0])
            for a, b in zip(visible, visible[1:]):
                if intersect(a.clip, b.clip) or a.node == b.node:
                    continue
                hot = key == active or any(m.node == s.node and overlaps(m.part, s.part)
                                           for m in (a, b) for s in related)
                if hot:
                    focused.append(('field', a, b, True))
                elif len(focus) < 2 and not related and key[1] and any(isinstance(m.part, Span) for m in (a, b)):
                    # Branch chevrons and their synthetic sections may all share one header.
                    if not any(m.rect[0] < m.clip[0] + 40 and not isinstance(m.part, Span) for m in (a, b)):
                        yield 'field', a, b, False
        yield from focused


def over_ribbon(point, left, right):
    if left.clip[0] > right.clip[0]:
        left, right = right, left
    x, y = point
    start, stop = left.clip[2], right.clip[0]
    if not start < x < stop:
        return False
    p = (x - start) / (stop - start)
    t = p * p * (3 - 2 * p)
    top = left.rect[1] * (1-t) + right.rect[1] * t
    bottom = left.rect[3] * (1-t) + right.rect[3] * t
    return top - 2 <= y <= bottom + 2


def overlaps(a, b):
    if not isinstance(a, Span) or not isinstance(b, Span):
        return False
    if a[:2] == a[2:]:
        return b[:2] <= a[:2] <= b[2:]
    return a[:2] < b[2:] and b[:2] < a[2:]
