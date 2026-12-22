"""Inspect relationships after layout. The address of a field is (owner, path), never its value."""
from collections import defaultdict
from functools import lru_cache
import dis
import sys
from typing import NamedTuple

from meltygui_imgui import DRAW_LIST_ANTI_ALIASED_FILL
from meltygui.hdr_color import pack_color

INK = {'insert': (.24, .92, .62), 'delete': (1., .36, .34), 'replace': (.94, .68, .26),
       'field': (.27, .78, 1.), 'shared': (.28, .91, .72), 'manual': (.86, .54, 1.)}


@lru_cache(maxsize=128)
def accesses(code):
    """Recognize draw(value['key']), draw(value[key]) and draw(value.field).
    Read only compiled direct accesses. Never run a property or re-evaluate an expression.
    """
    found = {}
    ops = list(dis.get_instructions(code))
    for index, op in enumerate(ops):
        if op.opname != 'CALL' or not op.arg:
            continue
        i = index - 1
        while i >= 0 and ops[i].opname in ('KW_NAMES', 'PRECALL'):
            i -= 1
        # Additional simple positional or keyword arguments.
        tail = ops[i+2-op.arg:i+1]
        if any(arg.opname not in ('LOAD_FAST', 'LOAD_CONST') for arg in tail):
            continue
        i -= op.arg - 1
        path = []
        while i > 0:
            if ops[i].opname == 'LOAD_ATTR':
                path.append((False, ops[i].argval))
                i -= 1
            elif ops[i].opname == 'BINARY_SUBSCR' and ops[i-1].opname in ('LOAD_CONST', 'LOAD_FAST'):
                path.append((ops[i-1].opname == 'LOAD_FAST', ops[i-1].argval))
                i -= 2
            else:
                break
        if path and i >= 0 and ops[i].opname == 'LOAD_FAST' and ops[i].arg == 0:
            end = ops[index+1].offset if index+1 < len(ops) else op.offset+2
            for offset in range(op.offset, end, 2):
                found[offset] = tuple(reversed(path))
    return found


def access(func):
    code = getattr(func, '__code__', None)
    if code and (sites := accesses(code)):
        frame = sys._getframe(1)
        while frame is not None and frame.f_code is not code:
            frame = frame.f_back
        if frame is not None and (site := sites.get(frame.f_lasti)):
            path = tuple(frame.f_locals.get(key) if local else key for local, key in site)
            if all(type(key) in (str, int) for key in path):
                return path

class Site(NamedTuple):
    box: tuple | None
    marks: tuple = ()
    reveal: object = None
    tail: float = 0.


class Frame(NamedTuple):
    origin: tuple
    clip: tuple


class Link(NamedTuple):
    key: tuple
    kind: str
    a: Site
    b: Site
    route: tuple = ()
    transfer: object = None


def intersect(box, clip):
    if box is not None:
        x, y, r, b = box
        x, y, r, b = max(x, clip[0]), max(y, clip[1]), min(r, clip[2]), min(b, clip[3])
        if r > x and b > y:
            return x, y, r, b


def crop(site, frame):
    return Site(intersect(site.box, frame.clip),
                tuple(rect for mark in site.marks if (rect := intersect(mark, frame.clip))), site.reveal, site.tail)


def contains(rect, point):
    return rect and rect[0] <= point[0] <= rect[2] and rect[1] <= point[1] <= rect[3]


def mid(box):
    return (box[1] + box[3]) / 2


def ends(a, b):
    if a[0] > b[0]:
        a, b = b, a
    return a[2], mid(a), b[0], mid(b)


def pick(links, point):
    # A literal wins over a line continuing from an earlier literal on the same row.
    for link in links:
        if contains(link.a.box, point) or contains(link.b.box, point):
            return link
    return next((link for link in links if near(link, point)), None)


def margins(a, b):
    return max(a[0], a[2]-86), min(b[2], b[0]+18)


def near(link, point):
    a, b = link.a.box, link.b.box
    if link.route and link.route[2] <= point[0] < b[0] and b[1] <= point[1] < b[3]:
        return True
    if a and b:
        if link.route:
            x, y, r, h = link.route
            if a[2] < point[0] <= x:
                return abs(point[1]-y) < 5
        elif link.kind in ('insert', 'delete', 'replace'):
            x, r = margins(a, b)
            if x < point[0] < r:
                t = (point[0]-x)/(r-x)
                s = t*t*(3-2*t)
                return a[1]+(b[1]-a[1])*s <= point[1] <= a[3]+(b[3]-a[3])*s
            return False
        else:
            x, y, r, h = ends(a, b)
        if x < point[0] < r:
            t = (point[0] - x) / (r - x)
            return abs(point[1] - y - (h - y) * t*t*(3-2*t)) < 5
    return False


def wire(draw, a, b, color, weight, route=()):
    x, y, r, h = ends(a, b)
    if route:
        start, y, stop, bottom = route
        draw.add_line(x, y, start, y, color, weight)
        draw.add_bezier_cubic(start, y, (2*start+stop)/3, y, (start+2*stop)/3, bottom, stop, bottom, color, weight)
        turn = max(stop, r-38)
        draw.add_line(stop, bottom, turn, bottom, color, weight)
        draw.add_bezier_cubic(turn, bottom, (turn+r)/2, bottom, (turn+r)/2, h, r, h, color, weight)
    elif r <= x:
        # Vertically stacked or overlapping views.
        if mid(a) > mid(b):
            a, b = b, a
        x, y, r, h = (a[0]+a[2])/2, a[3], (b[0]+b[2])/2, b[1]
        draw.add_bezier_cubic(x, y, x, (2*y+h)/3, r, (y+2*h)/3, r, h, color, weight)
    else:
        draw.add_bezier_cubic(x, y, (2*x+r)/3, y, (x+2*r)/3, h, r, h, color, weight)
    for u, v in ((x, y), (r, h)):
        draw.add_circle_filled(u, v, 1.2 + weight, color)


def paint(draw, link, hot, quiet):
    a, b = link.a.box, link.b.box
    rgb = INK[link.kind]
    def tint(strength):
        return pack_color(*rgb, strength * (.36 if quiet else 1.))
    if link.kind in ('field', 'manual', 'shared'):
        if a and b:
            wire(draw, a, b, tint(.98 if hot else .39), 2.2 if hot else 1., link.route)
        elif not hot:
            return
        for box in (a, b):
            if box and hot:
                if link.kind == 'field':
                    draw.add_rect_filled(*box, tint(.12), 4)
                draw.add_rect(*box, tint(.86), 4, 0, 1.5)
            elif box:
                draw.add_line(box[0], box[3]-1, box[2], box[3]-1, tint(.24))
        return

    # Leave room for code. Only the inner margins carry the full ribbon.
    for site in (link.a, link.b):
        if site.box:
            draw.add_rect_filled(*site.box, tint(.18 if hot else .08))
            for mark in site.marks:
                draw.add_rect_filled(*mark, tint(.40 if hot else .25), 2)
            x, y, r, h = site.box
            side = r-3 if site is link.a else x
            draw.add_rect_filled(side, y, side+3, h, tint(.95))
    if not a or not b or b[0] < a[2]:
        return
    x, r = margins(a, b)
    last = x, a[1], a[3]
    color = tint(.42 if hot else .21)
    flags = draw.flags
    draw.flags = flags & ~DRAW_LIST_ANTI_ALIASED_FILL
    try:
        for i in range(1, 25):
            t = i / 24
            s = t*t*(3-2*t)
            u, v, w = x+(r-x)*t, a[1]+(b[1]-a[1])*s, a[3]+(b[3]-a[3])*s
            p, q, z = last
            draw.add_quad_filled(p, q, u, v, u, w, p, z, color)
            last = u, v, w
    finally:
        draw.flags = flags
    for i in (1, 3):
        draw.add_bezier_cubic(x, a[i], (2*x+r)/3, a[i], (x+2*r)/3, b[i], r, b[i], tint(.75 if hot else .44), 1.)


class Links:
    def __init__(self):
        self.paths = {}
        self.maps = {}
        self.held = self.pin = self.start = None
        self.manual = set()

    def retire(self, node):
        self.paths.pop(node, None)
        self.maps.pop(node, None)
        if self.manual:
            self.manual = {pair for pair in self.manual if node not in pair}

    def collect(self, cache, origin, mouse, draw):
        graph, calls = cache.graph, cache.invocations
        ox, oy = origin
        frames = {}
        def frame(node):
            if node not in frames:
                x, y, r, b = graph.clip_rect(node)
                a, c = graph.origin(node)
                frames[node] = Frame((ox+a, oy+c), (ox+x, oy+y, ox+r, oy+b))
            return frames[node]

        def control(node):
            rect = frame(node).clip
            return Site(intersect(rect, rect))

        links = []
        owners = defaultdict(list)
        paired = set()
        for node, path in self.paths.items():
            parent = graph.parent(node)
            if parent not in calls or not (site := control(node)).box or site.box[3] - site.box[1] < 5:
                continue
            value = calls[parent][0]
            address = (id(value), path)
            for previous in owners[address]:
                if graph.parent(previous) != parent:
                    paired.update((parent, graph.parent(previous), previous, node))
                    links.append(Link((previous, node), 'shared', control(previous), site))
            owners[address].append(node)
            for other, projection in self.maps.items():
                projected = projection.field(value, path, frame(other))
                if projected:
                    source = crop(projected, frame(other))
                    if source.box and source.box[3] - source.box[1] < 5:
                        source = Site(None, reveal=projected.reveal)
                    # Join under the label, with the bend in the trailing whitespace.
                    route = ()
                    stop = frame(parent).clip[0]
                    if source.box and source.box[2] < stop < site.box[0]:
                        start = max(source.box[2], (frame(other).clip[0] + stop) * .5, min(stop, source.tail))
                        y = source.box[3] - 1 if source.tail else mid(source.box)
                        route = start, y, stop, site.box[3] - .5
                    links.append(Link((other, parent, path), 'field', source, site, route))

        # Diff independent projections of the same kind. The model supplies ranges, each
        # projection supplies only its own sites. Only one pair is unambiguous.
        if len(self.maps) == 2:
            a, b = sorted(self.maps, key=lambda n: frame(n).origin)
            first, second = self.maps[a], self.maps[b]
            if type(first) is type(second) and hasattr(first, 'compare'):
                changes = first.compare(second, lambda: cache.wake(a))
                if len(changes) > 96:
                    visible = first.visible(changes, 1, frame(a)) | second.visible(changes, 2, frame(b))
                    changes = [changes[i] for i in sorted(visible)]
                for op, left, right in changes:
                    x = crop(first.region(left, frame(a)), frame(a))
                    y = crop(second.region(right, frame(b)), frame(b))
                    if x.box or y.box:
                        action = first.transfer(second, left, right)
                        links.append(Link((a, b, left[0], right[0], first.key), op, x, y, transfer=action))

        # Shared first arguments in arbitrary views. Primitive equality is never evidence.
        hovered = None
        if mouse[0] >= ox and mouse[1] >= oy:
            _, hits = graph.hits(mouse[0]-ox, mouse[1]-oy)
            if self.maps and any(node in self.maps for node, _, _ in hits):
                hovered = hits[0][0]
                hits = ()
            for node, _, _ in hits:
                if node not in calls:
                    continue
                if hovered is None:
                    hovered = node
                value = calls[node][0]
                if node in paired:
                    break
                if type(value) in (str, int, float, bool, bytes, type(None)) or node in self.maps:
                    continue
                for other, (peer, _) in calls.items():
                    if peer is value and other != node and other not in self.maps:
                        a, b = control(node), control(other)
                        if a.box and b.box and not intersect(a.box, b.box):
                            links.append(Link(tuple(sorted((node, other))), 'shared', a, b))
                if len(links) and links[-1].kind == 'shared':
                    break

        ui = cache.imgui
        if ui.is_mouse_clicked(2):
            change = pick(links, mouse)
            self.start = hovered, mouse, change.key if change and change.transfer else None
        copying = None
        if self.start:
            node, (x, y), key = self.start
            dragged = (x-mouse[0])**2 + (y-mouse[1])**2 > 36
            down = ui.is_mouse_down(2)
            if key and dragged:
                change = next((link for link in links if link.key == key), None)
                if change and change.transfer:
                    first, second = key[:2]
                    forward = contains(frame(first).clip, (x, y))
                    target = frame(second if forward else first).clip
                    copying = key
                    if contains(target, mouse):
                        if down:
                            draw.add_rect(*target, pack_color(*INK[change.kind], .9), 2, 0, 2.)
                            px, py = mouse[0]+13, mouse[1]-27
                            draw.add_rect_filled(px, py, px+130, py+24, 0xff201715, 4.)
                            draw.add_text(px+6, py+3, pack_color(*INK[change.kind], 1.), 'Apply change')
                        else:
                            change.transfer(forward)
            elif down:
                if dragged and node in calls and (start := control(node)).box:
                    wire(draw, start.box, (*mouse, *mouse), pack_color(*INK['manual'], .95), 2.)
            else:
                if dragged and node in calls and hovered and node != hovered:
                    pair = tuple(sorted((node, hovered)))
                    self.manual.symmetric_difference_update((pair,))
                elif not dragged:
                    hit = pick(links, mouse)
                    self.pin = hit.key if hit and hit.key != self.pin else None
                    if hit:
                        for site in (hit.a, hit.b):
                            if not site.box and site.reveal:
                                self.pin = hit.key
                                site.reveal()
            if not down:
                self.start = None
        # A pinned identity stays visible when the pointer leaves either view.
        if self.pin and len(self.pin) == 2:
            a, b = self.pin
            if a in calls and b in calls and calls[a][0] is calls[b][0] and control(a).box and control(b).box:
                if not any(link.key == self.pin for link in links):
                    links.append(Link(self.pin, 'shared', control(a), control(b)))
        for a, b in self.manual:
            if control(a).box and control(b).box:
                links.append(Link((a, b), 'manual', control(a), control(b)))
        active = self.held if ui.is_mouse_down(0) else copying
        if active is None:
            selected = pick(links, mouse)
            active = selected.key if selected else None
        self.held = active if ui.is_mouse_down(0) else None
        hot = []
        for link in links:
            if link.key == active or link.key == self.pin:
                hot.append(link)
            else:
                paint(draw, link, False, active is not None)
        for link in hot:
            paint(draw, link, True, False)
