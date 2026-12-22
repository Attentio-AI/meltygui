"""Resolve comparison data against the retained graph at presentation, after placement and clipping."""
from collections import defaultdict
from functools import lru_cache
import sys
from itertools import combinations

from meltygui.core.rendering.gui_prototype import ABSENT
from meltygui.model.comparison_model import Match, properties

COLORS = {
    'insert': (.20, 1., .63),
    'replace': (1., .65, .24),
    'delete': (1., .29, .42),
    'equal': (.38, .72, 1.),
    'link': (.19, .82, 1.),
}
CHANGES = ('insert', 'replace', 'delete')


def intersect(a, b):
    x, y, r, s = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    if r > x and s > y:
        return x, y, r, s


def inside(box, point):
    return box and box[0] <= point[0] < box[2] and box[1] <= point[1] < box[3]


def screen(box, origin):
    x, y = origin
    return box[0] + x, box[1] + y, box[2] + x, box[3] + y


@lru_cache(128)
def subscripts(code):
    """Direct calls like view(settings["height"]). Ignore computed keys and transformed values."""
    import dis
    ops = list(dis.get_instructions(code))
    keys = {}
    for i, op in enumerate(ops[:-1]):
        if op.opname != 'CALL' or op.arg != 1 or i < 3:
            continue
        base, index, read = ops[i - 3:i]
        if (base.opname == 'LOAD_FAST' and base.arg == 0 and index.opname == 'LOAD_CONST'
                and read.opname == 'BINARY_SUBSCR'):
            # CPython can suspend in the inline caches of a CALL.
            for offset in range(op.offset, ops[i + 1].offset, 2):
                keys[offset] = (index.argval,)
    return keys


def subscript(owner):
    code = getattr(owner, '__code__', None)
    keys = code and subscripts(code)
    if keys:
        frame = sys._getframe(1)
        while frame and frame.f_code is not code:
            frame = frame.f_back
        if frame:
            return keys.get(frame.f_lasti)


class View:
    """One visible projection of a value. Keys locate child views, a page locates text."""
    def __init__(self, graph, node, page=None):
        self.clip = graph.clip_rect(node)
        self.origin = graph.origin(node)
        self.width = graph.rect(node)[2]
        self.page = page
        self.fields = {}

    def box(self, address):
        if isinstance(address, tuple):
            return self.fields.get(address)
        if self.page:
            local = self.page.bounds(address, self.width)
            if local:
                return intersect(self.clip, screen(local, self.origin))

    def hit(self, box, point):
        if self.page or not box:
            return inside(box, point)
        return inside((self.clip[0], *box[1:]), point)

    def line(self, point):
        if self.page and inside(self.clip, point):
            return self.page.line_at(point[1] - self.origin[1])


class Links:
    def __init__(self):
        self.paths = {}
        self.pages = {}
        self.comparisons = {}
        self.held = None

    def retire(self, node):
        self.paths.pop(node, None)
        self.pages.pop(node, None)
        self.comparisons.pop(node, None)

    def views(self, cache):
        graph = cache.graph
        tables = {}
        for node, (owner, path) in self.paths.items():
            box = graph.clip_rect(node)
            if box[2] <= box[0] or box[3] <= box[1]:
                continue
            if owner not in tables:
                tables[owner] = View(graph, owner)
            tables[owner].fields[path] = box
        for owner, view in tables.items():
            yield cache.invocations[owner][0], view
        for node, (source, page) in self.pages.items():
            if graph.visible(node):
                yield source, View(graph, node, page)

    def matches(self, cache, point):
        # One object can already have several projections, even with no comparison supplied.
        views = defaultdict(list)
        for value, view in self.views(cache):
            views[id(value)].append(view)
            if view.fields and self.pages:
                for source, references in properties(value, view.fields):
                    for node, (document, page) in self.pages.items():
                        if source is document and cache.graph.visible(node):
                            code = View(cache.graph, node, page)
                            for pair in references:
                                yield code, view, pair
        for siblings in views.values():
            for a, b in combinations(siblings, 2):
                for key in a.fields.keys() & b.fields.keys():
                    yield a, b, Match(key, key)
        for owner, comparison in self.comparisons.items():
            if not cache.graph.visible(owner):
                continue
            for a in views.get(id(comparison.left), ()):
                for b in views.get(id(comparison.right), ()):
                    lines = a.line(point), b.line(point)
                    for pair in comparison.read(cache.request_frame):
                        if pair.kind == 'equal':
                            for side, line in enumerate(lines):
                                if line is not None and (row := pair.at(line, side)):
                                    yield a, b, row
                        else:
                            yield a, b, pair

    def peer(self, cache, point, alias):
        # Any two independent calls sharing a non-scalar input. Skip implementation children.
        graph = cache.graph
        for node, *_ in graph.hits(*point)[1]:
            value = cache.invocations[node][0]
            if value is ABSENT or type(value) in (bool, int, float, str, bytes, type(None)) or node in self.pages:
                continue
            peers = {n for n in graph.peers(alias(value)) if n in cache.invocations and cache.invocations[n][0] is value}
            if len(peers) < 2 or graph.parent(node) in peers:
                continue
            for other in peers - {node}:
                if graph.parent(other) not in peers and graph.visible(other):
                    a, b = graph.clip_rect(node), graph.clip_rect(other)
                    if not intersect(a, b):
                        return a, b

    def paint(self, cache, dl, origin, windows, alias):
        imgui = cache.imgui
        x, y = imgui.get_mouse_pos()
        point = x - origin[0], y - origin[1]
        if not imgui.is_mouse_down(0):
            self.held = None
        # Popovers own their pixels and pointer. No connections drawn across a menu.
        if any(not cache.title_height(n) for n in windows):
            return
        hot = []
        found = False
        for a, b, pair in self.matches(cache, point):
            if windows and intersect(a.clip, b.clip):
                # These two windows have no clear passage between them.
                found = True
                continue
            left, right = a.box(pair.left), b.box(pair.right)
            if not left and not right:
                continue
            if (a.fields and not left) or (b.fields and not right):
                continue
            key = next((part for part in (pair.left, pair.right) if isinstance(part, tuple)), None)
            hit = a.hit(left, point) or b.hit(right, point)
            if key and self.held is not None:
                hit = key == self.held
            if hit:
                if key and imgui.is_mouse_clicked(0):
                    self.held = key
                if imgui.is_mouse_clicked(2):
                    target, part = (b, pair.right) if a.hit(left, point) else (a, pair.left)
                    if target.page:
                        target.page.reveal(part)
            if pair.kind in CHANGES:
                for part in pair.parts:
                    if part.kind != 'equal':
                        for area in (a.box(part.left), b.box(part.right)):
                            if area:
                                dl.add_rect_filled(*screen(area, origin), (*COLORS[pair.kind], .22), 2.)
            if hit:
                hot.append((left, right, pair.kind, a, b))
            elif pair.kind in CHANGES or (left and right):
                paint(dl, origin, False, left, right, pair.kind, a, b)
            found = True
        for args in hot:
            paint(dl, origin, True, *args)
        if not found and (peer := self.peer(cache, point, alias)):
            paint(dl, origin, True, *peer, 'link')


def paint(dl, origin, active, a, b, kind, first=None, second=None):
    color = COLORS[kind]
    edge = (*color, 1. if active else .68)
    fill = (*color, .126 if active else .053)
    a, b = a and screen(a, origin), b and screen(b, origin)
    if a and b and b[0] < a[0]:
        a, b = b, a
        first, second = second, first
    for box in (a, b):
        if box and (active or kind != 'link'):
            dl.add_rect_filled(*box, fill, 3.)
            if active:
                dl.add_rect(*box, edge, 3., 0, 1.4)
    if not a or not b:
        return
    x, top, bot, r, high, low = a[2], a[1], a[3], b[0], b[1], b[3]
    if r <= x:
        return
    if kind == 'link':
        # Leave text along the baseline. Arrive below a field's label, directly at its control.
        y, end = bot - 1.5, low - 1.5
        p = x + max(0., (first.clip[2] + origin[0] - x) * .52) if first and first.page else x
        q = second.clip[0] + origin[0] if second and second.fields else r
        if q <= p:
            p, q = x, r
        ink = (*color, .96 if active else .25)
        weight = 2. if active else 1.
        handle = (q - p) * .45
        if p > x:
            dl.add_line(x, y, p, y, ink, weight)
        dl.add_bezier_cubic(p, y, p + handle, y, q - handle, end, q, end, ink, weight, 32)
        if q < r:
            dl.add_line(q, end, r, end, ink, weight)
        for px, py in ((x, y), (r, end)):
            dl.add_circle_filled(px, py, 3. if active else 1.8, ink, 12)
    else:
        band(dl, x, top, bot, r, high, low, color, edge, active)


def band(dl, x, top, bot, r, high, low, color, edge, active):
    import meltygui_imgui as imgui
    tint = (*color, .32 if active else .17)
    steps = 24
    px, py, pz = x, top, bot
    # The internal seams of the strip must share pixels exactly. Smooth only the outer curves.
    flags = dl.flags
    dl.flags &= ~imgui.DRAW_LIST_ANTI_ALIASED_FILL
    try:
        for i in range(1, steps + 1):
            t = i / steps
            u = t * t * (3 - 2 * t)
            rx, ry, rz = x + t * (r - x), top + (high - top) * u, bot + (low - bot) * u
            dl.add_quad_filled(px, py, rx, ry, rx, rz, px, pz, tint)
            px, py, pz = rx, ry, rz
    finally:
        dl.flags = flags
    third = (r - x) / 3
    for start, end in ((top, high), (bot, low)):
        dl.add_bezier_cubic(x, start, x + third, start, r - third, end, r, end, edge, 1.2, steps)
    dl.add_rect_filled(x - 3, top, x, bot, edge)
    dl.add_rect_filled(r, high, r + 3, low, edge)
