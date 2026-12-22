"""Relationship styles project onto retained calls after layout.

F6 cycles the surface style. F7 twice joins two views by identity, again
on an endpoint removes the pair. F8 follows an endpoint to source.
"""
from collections import defaultdict
from typing import NamedTuple

from meltygui.core.conversion.dict_conversion import DictConversion
from meltygui.core.rendering.keyed import KeyPath
from meltygui.core.windowing import window_constants as keys


INK = {
    'field': (.30, .80, .98), 'same': (.36, .62, .82), 'pair': (.82, .58, 1.),
    'change': (1., .74, .31), 'insert': (.22, .94, .63), 'delete': (1., .39, .46),
}
MODES = ('all', 'hover', 'off')


class Choices(DictConversion):
    def __init__(self):
        super().__init__()
        self.mode = None
        self.pairs = []


class Link(NamedTuple):
    key: tuple
    kind: str
    a: tuple
    b: tuple
    mode: str


def contains(box, x, y):
    return box and box[0] <= x < box[2] and box[1] <= y < box[3]


def ports(a, b):
    """Exit at the edges facing the other view, in either orientation."""
    if a[2] <= b[0]:
        return a[2], (a[1]+a[3])/2, b[0], (b[1]+b[3])/2
    if b[2] <= a[0]:
        return a[0], (a[1]+a[3])/2, b[2], (b[1]+b[3])/2
    return (a[0]+a[2])/2, a[3], (b[0]+b[2])/2, b[1]


def bridge(dl, a, b, color, kind, hot, thickness=None):
    x, y, u, v = ports(a, b)
    if x == u and y == v:
        return
    gap = abs(u-x)
    bend = gap * .44
    if u < x:
        bend = -bend
    data = x, y, x+bend, y, u-bend, v, u, v
    if kind in ('change', 'delete', 'insert'):
        # Two cubic boundaries converge to an insertion point at the empty side.
        start, stop = (min(h, 20)*.40 for h in thickness)
        px, py, ph = x, y, start
        for step in range(1, 25):
            t = step / 24
            s = t*t*(3 - 2*t)
            nx = x + (u-x)*s + 3*t*(1-t)*(1-2*t)*bend
            ny, nh = y + (v-y)*s, start + (stop-start)*s
            dl.add_quad_filled(px, py-ph, nx, ny-nh, nx, ny+nh, px, py+ph, (*color, .26 if hot else .105))
            px, py, ph = nx, ny, nh
    else:
        dl.add_bezier_cubic(*data, (*color, .16 if hot else .055), 8 if hot else 5)
    dl.add_bezier_cubic(*data, (*color, .94 if hot else .44), 2 if hot else 1.3)
    for px, py in ((x, y), (u, v)):
        dl.add_circle_filled(px, py, 3.4 if hot else 2., (*color, 1. if hot else .72))


def offset(box, ox, oy):
    if box:
        return box[0]+ox, box[1]+oy, box[2]+ox, box[3]+oy


def route(dl, box, edges, side, ox, color, hot):
    """Run the part over text under its baseline, outside it use the full band."""
    if not edges:
        return box
    start = box[side * 2]
    end = edges[side] + ox
    if (start-end if not side else end-start) < 7:
        return box
    y = box[3]-1
    x = start + (2 if not side else -2)
    if dl is not None:
        dl.add_line(x, y, end, y, (*color, .84 if hot else .41), 1.5)
        dl.add_circle_filled(x, y, 2.4 if hot else 1.5, (*color, .85))
    return end, y-1, end, y+1


def follows(link, mx, my):
    """Keep a highlighted connection while travelling along the cubic."""
    a, b = link.a[0], link.b[0]
    if not (a and b):
        return False
    if a[2] <= b[0] or b[2] <= a[0]:
        a = route(None, a, link.a[2], int(a[2] <= b[0]), 0, None, False)
        b = route(None, b, link.b[2], int(b[2] <= a[0]), 0, None, False)
    x, y, u, v = ports(a, b)
    if not min(x, u) <= mx <= max(x, u) or x == u:
        return False
    low, high = 0., 1.
    t = (mx-x)/(u-x)
    for _ in range(8):
        mid = (low+high)/2
        s = mid*mid*(3-2*mid)
        if s + 1.32*mid*(1-mid)*(1-2*mid) < t:
            low = mid
        else:
            high = mid
    return abs(my - (y + (v-y)*s)) < 9


def draw(dl, link, hot, dim, ox, oy):
    color = INK[link.kind]
    a, b = offset(link.a[0], ox, oy), offset(link.b[0], ox, oy)
    aligned = a and b and not link.a[2] and not link.b[2] and a[1::2] == b[1::2]
    if aligned and not dim:
        # Along a row of controls, keep the stroke below their captions.
        x, y, u = (a[0]+a[2])/2, a[3]-1, (b[0]+b[2])/2
        dl.add_line(x, y, u, y, (*color, .95 if hot else .3), 2. if hot else 1.)
        for px in (x, u):
            dl.add_circle_filled(px, y, 2.5, color)
    elif a and b and not dim:
        start, stop = a, b
        if a[2] <= b[0] or b[2] <= a[0]:
            start = route(dl, a, link.a[2], int(a[2] <= b[0]), ox, color, hot)
            stop = route(dl, b, link.b[2], int(b[2] <= a[0]), ox, color, hot)
        dl.push_clip_rect(min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]), True)
        bridge(dl, start, stop, color, link.kind, hot, (a[3]-a[1], b[3]-b[1]))
        dl.pop_clip_rect()
    for box in (a, b):
        if not box:
            continue
        alpha = .24 if hot else .035 if dim else .10
        dl.add_rect_filled(*box, (*color, alpha), 4.)
        if hot or not dim:
            dl.add_rect(*box, (*color, .98 if hot else .32), 4., 0, 1.6 if hot else 1.)
        if hot and ((not a and link.a[1]) or (not b and link.b[1])) and box[2]-box[0] > 75:
            dl.add_text(box[2]-32, box[1]+1, color, 'F8')


def equivalent(a, b):
    # Don't call user code or materialize arrays for an overlay.
    return a is b or type(a) is type(b) and type(a) in (float, int, str, bool) and a == b


def control(cache, node):
    rect = cache.graph.clip_rect(node)
    if rect[0] >= rect[2] or rect[1] >= rect[3]:
        return None, None, None
    edges = None
    if type(cache.link_keys.get(node)) is KeyPath:
        edges = cache.graph.clip_rect(cache.graph.parent(node))[0]+9, rect[2]
    return rect, None, edges


def alike(cache, a, b):
    from meltygui.core.rendering.gui_prototype import FILLED
    av, aa = cache.invocations[a]
    bv, ba = cache.invocations[b]
    if not equivalent(av, bv):
        return False
    return all(equivalent(aa.get(name), ba.get(name))
               for name in set(cache.caller_keys[a]).union(cache.caller_keys[b]) if name not in FILLED)

class Links:
    def __init__(self, scope=None):
        if scope and scope[0]:
            from meltygui.core.runtime.app import persisted
            self.choices = persisted('links/' + str(scope[1]), Choices)
        else:
            self.choices = Choices()
        self.start = self.held = self.hover = self.comparison = None

    def close(self):
        if self.comparison:
            self.comparison.close()
            self.comparison = None

    def mode(self, cache, node):
        return cache.levels.links.get(node, self.choices.mode)

    def controls(self, cache, nodes, pages):
        # A keyed child supplies its actual field rectangle and full path,
        # regardless of which view was selected to draw the value.
        groups = defaultdict(dict)
        branches = {}
        shared = defaultdict(list)
        for node in nodes:
            if node not in cache.link_keys and node not in cache.link_paths:
                continue
            key = cache.link_keys.get(node)
            parent = cache.graph.parent(node)
            mode = self.mode(cache, node)
            if not parent or mode == 'off':
                continue
            path = key.parts if type(key) is KeyPath else cache.link_paths.get(node)
            if path and cache.link_paths:
                shared[id(cache.invocations[parent][0]), path].append(node)
            if type(key) is KeyPath and pages:
                from meltygui.editor.links import owner, literal
                if parent not in branches:
                    branches[parent] = owner(cache.invocations[parent][0])
                branch = branches[parent]
                if branch is not None:
                    for page in pages:
                        if page.ed.source is not branch.tree.source:
                            continue
                        span = literal(branch, key.parts)
                        if span and span[0] < span[1]:
                            yield Link((page.node, node), 'field', page.field(span), control(cache, node),
                                       mode or self.mode(cache, page.node) or 'all')
            if mode and parent in cache.records and node in cache.link_keys:
                ancestor = parent
                while ancestor and ancestor not in cache.link_panes:
                    ancestor = cache.graph.parent(ancestor)
                if not ancestor:
                    groups[parent][key] = node

        related = set()
        for pair in shared.values():
            if len(pair) == 2 and any(n in cache.link_paths for n in pair):
                a, b = pair
                related.add((a, b))
                yield Link((a, b), 'field', control(cache, a), control(cache, b),
                           self.mode(cache, a) or self.mode(cache, b) or 'all')

        # Keyed children shared by exactly two siblings. A collection supplies
        # actual paths, which take precedence over its incidental named controls.
        siblings = defaultdict(list)
        for parent, fields in groups.items():
            paths = any(type(key) is KeyPath for key in fields)
            family = cache.graph.parent(parent), cache.records[parent][2]
            for key, node in fields.items():
                if not paths or type(key) is KeyPath:
                    siblings[family, key].append(node)
        for pair in siblings.values():
            if len(pair) != 2 or tuple(pair) in related:
                continue
            a, b = pair
            kind = 'same' if alike(cache, a, b) else 'change'
            yield Link((a, b), kind, control(cache, a), control(cache, b), self.mode(cache, a))

    def diff(self, cache, pages):
        from meltygui.editor.links import Comparison
        stamp = tuple((p.doc.store, p.doc.version) for p in pages)
        if self.comparison is None or self.comparison.stamp != stamp:
            self.close()
            self.comparison = Comparison(cache, pages)
        left, right = pages
        mode = self.mode(cache, left.node) or self.mode(cache, right.node) or 'all'
        for i, kind, a, b in self.comparison.visible(pages):
            yield Link((left.node, right.node, i), kind, a, b, mode)

    def relations(self, cache, nodes):
        pages = []
        if cache.link_panes:
            from meltygui.editor.links import Page
            pages = [Page(cache, node) for node in nodes
                     if node in cache.link_panes and self.mode(cache, node) != 'off']
            pages = [p for p in pages if p.ed.seen == p.doc.version]
        yield from self.controls(cache, nodes, pages)
        if len(pages) == 2:
            yield from self.diff(cache, pages)
        else:
            self.close()
        if self.choices.pairs:
            visible = {cache.uniques[n]: n for n in nodes}
            for i, j in self.choices.pairs:
                if i in visible and j in visible:
                    a, b = visible[i], visible[j]
                    modes = self.mode(cache, a), self.mode(cache, b)
                    if 'off' not in modes:
                        yield Link((a, b), 'pair', control(cache, a), control(cache, b),
                                   'hover' if 'hover' in modes else 'all')

    def choose(self, unique):
        pairs = self.choices.pairs
        if self.start is None:
            for pair in pairs:
                if unique in pair:
                    pairs.remove(pair)
                    return
            self.start = unique
        else:
            if self.start != unique:
                pairs.append((self.start, unique))
            self.start = None

    def paint(self, cache, events):
        imgui = cache.imgui
        if cache.focus.stack:
            self.held = self.hover = None
            return
        mx, my = imgui.get_mouse_pos()
        ox, oy = cache.origin
        shortcuts = {key for key, mods in events if not mods}
        if keys.KEY_F6 in shortcuts:
            mode = self.choices.mode or ('all' if cache.link_panes or cache.link_paths else 'off')
            self.choices.mode = MODES[(MODES.index(mode) + 1) % len(MODES)]
        if keys.KEY_ESCAPE in shortcuts:
            self.start = None
        if keys.KEY_F7 in shortcuts:
            node = cache.imgui_input.hit((mx, my))
            if node and self.mode(cache, node) != 'off':
                self.choose(cache.uniques[node])
        if not self.start and not cache.levels.links:
            auto = cache.link_panes or cache.link_paths
            if self.choices.mode == 'off' or not (auto or self.choices.pairs or self.choices.mode):
                self.close()
                return
        nodes = cache.graph.visible_nodes()
        links = list(self.relations(cache, nodes))
        hot = None
        for link in links:
            for side, other in ((link.a, link.b), (link.b, link.a)):
                hit = side[0]
                if hit and side[2] and not side[1]:
                    hit = side[2][0], *hit[1:]
                if contains(hit, mx-ox, my-oy):
                    hot = link.key
                    if keys.KEY_F8 in shortcuts and other[1]:
                        pane, line, column = other[1]
                        pane.jump(line, column=column)
        if hot is None:
            hot = next((link.key for link in links if (link.mode == 'all' or link.key == self.hover)
                        and follows(link, mx-ox, my-oy)), None)
        if imgui.is_mouse_clicked(0):
            self.held = hot
        if not imgui.is_mouse_down(0):
            self.held = None
        hot = self.hover = self.held or hot
        dl = imgui.get_window_draw_list()
        for link in sorted(links, key=lambda link: link.key == hot):
            active = hot == link.key
            if not active and (link.mode == 'hover' or not link.a[0] or not link.b[0]):
                continue
            draw(dl, link, active, bool(hot and not active), ox, oy)
        if self.start:
            for node in nodes:
                if cache.uniques[node] == self.start:
                    x, y, r, b = cache.graph.clip_rect(node)
                    dl.add_rect(x+ox, y+oy, r+ox, b+oy, INK['pair'], 4., 0, 2.)
                    bridge(dl, (x+ox, y+oy, r+ox, b+oy), (mx, my, mx, my), INK['pair'], 'pair', True)
