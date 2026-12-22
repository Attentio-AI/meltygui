"""Shared vertical layout for two retained views.

Views publish row addresses, never screen coordinates. A second view of the
same object can look them up. Solve in document space, then project the last
*drawn* spacing through the current viewport at presentation.
"""
from bisect import bisect_right
from dataclasses import dataclass
from functools import lru_cache
from difflib import SequenceMatcher
from itertools import combinations
from typing import NamedTuple


class Track:
    """Nonnegative extra space before rows. The inverse includes the gap in the next row."""

    def __init__(self, step, gaps=()):
        self.step = step
        self.gaps = gaps
        self.rows = [i for i, _ in gaps]
        self.shifts = [0.] + [s for _, s in gaps]
        self.starts = [i * step + s for i, s in gaps]

    def y(self, row):
        return row * self.step + self.shifts[bisect_right(self.rows, row)]

    def at(self, y):
        i = bisect_right(self.starts, y)
        row = int((y - self.shifts[i]) // self.step)
        return min(row, self.rows[i]) if i < len(self.rows) else row


class Site(NamedTuple):
    first: int
    stop: int
    left: float
    right: float
    reveal: object = None


@dataclass
class Sheet:
    model: object
    track: Track
    viewport: object
    stamp: tuple
    fields: object = None       # () -> {path: site}
    find: object = None         # path -> site
    revision: object = None     # name of the text shared between versions
    lines: object = None        # () -> sequence of lines
    span: object = None         # (first, stop) -> site
    fixed: bool = False
    revision_stamp: tuple = ()


@lru_cache(maxsize=128)
def _keys(code):
    """Only direct view(model[constant]) calls on the first argument are unambiguous."""
    import dis
    ops = list(dis.get_instructions(code))
    result = {}
    for i in range(3, len(ops) - 1):
        owner, key, sub, call = ops[i-3:i+1]
        if (owner.opname == 'LOAD_FAST' and owner.arg == 0 and key.opname == 'LOAD_CONST'
                and sub.opname == 'BINARY_SUBSCR' and call.opname == 'CALL' and call.arg == 1):
            # The suspended caller can point inside CALL's inline cache.
            for offset in range(call.offset, ops[i+1].offset, 2):
                result[offset] = (key.argval,)
    return result


def differences(a, b):
    left, right = a.lines(), b.lines()
    if left is None or right is None:
        return
    for kind, i, j, k, l in SequenceMatcher(None, left, right).get_opcodes():
        if kind != 'equal':
            x, y = a.span(i, j), b.span(k, l)
            if x and y:
                yield (i, k), x, y, kind


def correspond(a, b):
    if a.model is not b.model:
        yield from differences(a, b)
        return
    if a.fields is None:
        for key, x, y, kind in correspond(b, a):
            yield key, y, x, kind
        return
    find = b.fields().get if b.fields else b.find
    for key, x in a.fields().items():
        y = find(key)
        if y:
            yield key, x, y, 'field'


def spacing(pairs, first, second):
    """Align compatible starts and ends. Leave crossings and large voids to the curves."""
    left, right = first.track.step, second.track.step
    a, b = [], []
    da = db = 0.
    previous = (-1, -1)
    for _, x, y, kind in pairs:
        if x.reveal or y.reveal:
            continue
        boundaries = [(x.first, y.first)]
        if kind != 'field':
            boundaries.append((x.stop, y.stop))
        for i, j in boundaries:
            if i < previous[0] or j < previous[1]:
                continue
            if kind == 'field' and (i == previous[0] or j == previous[1]):
                continue
            # Centre controls of different heights. A missing range occupies the
            # slot before the next real row, including at end of file.
            xa, yb = (i + x.stop) / 2, (j + y.stop) / 2
            if kind != 'field':
                xa, yb = i, j
            delta = round(yb * right + db - xa * left - da)
            limit = max(left, right) * (10 if previous == (-1, -1) else 4)
            if delta > 0 and not first.fixed:
                da += min(delta, limit)
                a.append((i, da))
            elif delta < 0 and not second.fixed:
                db += min(-delta, limit)
                b.append((j, db))
            previous = i, j
    return tuple(a), tuple(b)


class Links:
    def __init__(self):
        self.sheets = {}
        self.direct = {}
        self.inset = set()
        self.plans = {}
        self.matches = {}
        self.held = self.jump = None
        self.compact = False
        self.switch = False

    def observe(self, func, parent, node):
        """Remember the operand of the actual call, independent of labels or equal values."""
        import sys
        code = getattr(func, '__code__', None)
        if code is None or not (keys := _keys(code)):
            return
        frame = sys._getframe(1)
        while frame and frame.f_code is not code:
            frame = frame.f_back
        if frame and (path := keys.get(frame.f_lasti)):
            self.direct[node] = parent, path

    def controls(self, cache):
        # A hand-written layout keeps its positions. A flexible peer can match them.
        groups = {}
        for node, (parent, path) in self.direct.items():
            if not cache.graph.visible(node):
                continue
            x, y = cache.position(node, relative_to=parent)
            _, _, w, h = cache.graph.rect(node)
            groups.setdefault(parent, {})[path] = Site(y, y + h, x, x + w)
        for node, sites in groups.items():
            model = cache.invocations[node][0]
            stamp = id(model), tuple(sites.items())
            yield node, Sheet(model, Track(1), None, stamp, fields=lambda sites=sites: sites, fixed=True)

    def track(self, node, step):
        return Track(step, self.plans.get(node, ()))

    def retire(self, node):
        self.sheets.pop(node, None)
        self.direct.pop(node, None)
        self.inset.discard(node)
        self.plans.pop(node, None)

    def present(self, cache, dl, origin, windows):
        graph, imgui = cache.graph, cache.imgui
        mouse = tuple(imgui.get_mouse_pos())
        if not self.sheets and not self.direct:
            self.matches.clear()
            self.shared_input(cache, dl, origin)
            return
        from meltygui.core.windowing.window_constants import KEY_F6
        switch = KEY_F6 in cache.imgui_input.pressed_keys
        if switch and not self.switch:
            self.compact = not self.compact
        self.switch = switch
        active = {n: sheet for n, sheet in self.sheets.items() if graph.visible(n)}
        active.update(self.controls(cache))
        current, plans, inset = {}, {}, set()
        if not imgui.is_mouse_down(0):
            self.held = None
        for i, j in combinations(active, 2):
            a, b = active[i], active[j]
            if a.model is b.model:
                if not (a.fields or b.fields):
                    continue
            elif not (a.revision and a.revision == b.revision):
                continue
            stamp = ((i, j, a.stamp, b.stamp) if a.model is b.model
                     else (i, j, a.revision_stamp, b.revision_stamp))
            if stamp not in self.matches:
                pairs = list(correspond(a, b))
                self.matches[stamp] = pairs, spacing(pairs, a, b)
            pairs, gaps = current[stamp] = self.matches[stamp]
            if not self.compact and pairs and i not in plans and j not in plans:
                plans[i], plans[j] = gaps
                if a.fields and b.fields:
                    inset.add(min((i, j), key=lambda n: cache.position(n)[0]))
            if pairs:
                settled = a.track.gaps == plans.get(i, ()) and b.track.gaps == plans.get(j, ())
                self.paint(cache, dl, origin, windows, mouse, i, j, pairs, active, settled)
        self.matches = current
        if self.jump and not all(n in active for n in self.jump[0][:2]):
            self.jump = None
        for node, sheet in self.sheets.items():
            gaps = plans.get(node, ())
            if ((gaps != sheet.track.gaps and self.plans.get(node) != gaps)
                    or (node in inset) != (node in self.inset)):
                cache.wake_next(node)
        self.plans, self.inset = plans, inset
        if cache.imgui_input.hover not in active:
            self.shared_input(cache, dl, origin)

    def shared_input(self, cache, dl, origin):
        """Hover a retained view to find another use of the very same object."""
        graph = cache.graph
        node = cache.imgui_input.hover
        while node in cache.invocations:
            if node in self.sheets or node in self.direct:
                return
            value = cache.invocations[node][0]
            if type(value) not in (int, float, str, bool, bytes, type, type(None)):
                boxes = []
                for other, (item, _) in cache.invocations.items():
                    if item is not value or not graph.visible(other):
                        continue
                    if other != node and (cache.geometry.descendant(other, node) or cache.geometry.descendant(node, other)):
                        continue
                    if box := viewport(cache, origin, other):
                        boxes.append((box, graph.parent(other)))
                if len(boxes) > 1:
                    boxes.sort()
                    for (a, left), (b, right) in zip(boxes, boxes[1:]):
                        if a[2] > b[0]:
                            continue
                        for box in (a, b):
                            dl.add_rect(*box, (*FIELD, .94), 4., 0, 2.)
                        if left not in self.sheets or right not in self.sheets:
                            curve(dl, a[2], (a[1] + a[3]) / 2, 2, b[0], (b[1] + b[3]) / 2, 2, FIELD, True)
                    return
            node = graph.parent(node)

    def paint(self, cache, dl, origin, windows, mouse, i, j, pairs, active, settled):
        left, right = viewport(cache, origin, i), viewport(cache, origin, j)
        if not left or not right:
            return
        reverse = left[0] > right[0]
        if reverse:
            i, j, left, right = j, i, right, left
        if left[2] > right[0]:
            return
        owners = {cache.graph.portal_owner(i), cache.graph.portal_owner(j)}
        for node in windows:
            if node not in owners:
                x, y, w, h = cache.window_rect(node)
                if x + origin[0] < right[2] and x + w + origin[0] > left[0]:
                    if y + origin[1] < max(left[3], right[3]) and y + h + origin[1] > min(left[1], right[1]):
                        return
        a, b = active[i], active[j]
        ax, ay = cache.position(i)
        bx, by = cache.position(j)
        ax, ay, bx, by = ax + origin[0], ay + origin[1], bx + origin[0], by + origin[1]
        visible, hits, ends = [], [], {}
        for key, x, y, kind in pairs:
            if reverse:
                x, y = y, x
            l = locate(a, x, left, ax, ay)
            r = locate(b, y, right, bx, by)
            token = (i, j, key)
            if l.shown and not a.fields:
                ends[l.mid] = max(l.right, ends.get(l.mid, 0))
            # Unfolding changes the plan. Align only after both views have drawn it.
            if settled and self.jump and self.jump[0] == token and not x.reveal and not y.reveal:
                self.align(cache, i, j, l, r, self.jump[1])
                self.jump = None
            if not l.shown and not r.shown:
                continue
            for side, end, site, other in ((1, l, x, y), (-1, r, y, x)):
                if site.reveal or not end.hit(mouse):
                    continue
                # Prefer the narrowest containing token when a row holds several fields.
                distance = max(end.left - mouse[0], mouse[0] - end.right, 0)
                hits.append(((distance, end.right - end.left), token, side, other, l, r))
            visible.append((token, l, r, kind, bool(x.reveal or y.reveal)))

        focus = self.held
        if hits and focus is None:
            _, focus, side, other, l, r = min(hits, key=lambda hit: hit[0])
            if cache.imgui.is_mouse_clicked(0):
                self.held = focus
            if cache.imgui.is_mouse_clicked(2):
                if other.reveal or not settled:
                    if other.reveal:
                        other.reveal()
                        cache.wake_next(j if side > 0 else i)
                    self.jump = focus, side
                else:
                    self.align(cache, i, j, l, r, side)
        channel = max((l.right for _, l, _, kind, closed in visible
                       if l.shown and not closed and kind == 'field'), default=0)
        for token, l, r, kind, closed in sorted(visible, key=lambda row: row[0] == focus):
            hot = token == focus
            if not hot and (closed or not (l.shown and r.shown) or (focus and kind == 'field')):
                continue
            rgb = (.98, .66, .24) if closed else COLORS[kind]
            for end in (l, r):
                if end.shown:
                    end.mark(dl, rgb, hot, kind)
            u, v = left[2], right[0]
            if kind == 'field':
                u = left[2] - 4 if not l.shown else l.right
                v = right[0] + 4 if b.fields or not r.shown else r.left
                if l.shown and ends.get(l.mid, 0) > l.right:
                    # Continue the underline beneath the rest of an expression.
                    if not hot:
                        continue
                    dl.add_line(u, l.bottom - 1, ends[l.mid] + 6, l.bottom - 1, (*rgb, .85), 1.5)
                    u = ends[l.mid] + 6
                    l = l._replace(tip=l.bottom - 1)
                if not a.fields and l.shown and abs(l.tip - r.tip) > 2:
                    turn = min(max(u, channel + 14), left[2] - 8)
                    if turn > u:
                        dl.add_line(u, l.tip, turn, l.tip, (*rgb, .88 if hot else .22), 2. if hot else 1.)
                        u = turn
                if hot and b.fields and r.shown and not closed:
                    dl.add_circle_filled(r.left, r.mid, 3., rgb)
            if v > u:
                curve(dl, u, l.tip, l.weight(kind), v, r.tip, r.weight(kind), rgb, hot)
            for end, x in ((l, u), (r, v)):
                if not end.shown:
                    dy = 6 if end.mid < end.tip else -6
                    dl.add_triangle_filled(x, end.tip, x - 5, end.tip + dy, x + 5, end.tip + dy, rgb)


    def align(self, cache, i, j, l, r, side):
        node, delta = (j, r.mid - l.mid) if side > 0 else (i, l.mid - r.mid)
        if node not in self.sheets:
            return
        viewport = self.sheets[node].viewport
        sx, sy = viewport.scroll_offset
        viewport.scroll_offset = (sx, max(0., sy + delta))
        cache.wake_next(node)


def viewport(cache, origin, node):
    """Clip to the current retained parents, stopping at a floating window."""
    left, top, right, bottom = *origin, *cache.imgui.get_io().display_size
    while node:
        x, y = cache.position(node)
        x, y = x + origin[0], y + origin[1]
        _, _, w, h = cache.graph.rect(node)
        left, top = max(left, x), max(top, y)
        right, bottom = min(right, x + w), min(bottom, y + h)
        if cache.graph.is_portal(node):
            break
        node = cache.graph.parent(node)
    if left < right and top < bottom:
        return left, top, right, bottom


FIELD = (.23, .78, .92)
COLORS = {'field': FIELD, 'insert': (.19, .91, .50), 'delete': (1., .32, .24), 'replace': (.61, .51, 1.)}


class End(NamedTuple):
    box: tuple
    left: float
    right: float
    top: float
    bottom: float
    mid: float
    tip: float
    shown: bool
    empty: bool

    def hit(self, mouse):
        x, y = mouse
        return self.shown and self.box[0] <= x < self.box[2] and self.top <= y <= self.bottom

    def weight(self, kind):
        if self.empty or not self.shown:
            return 1.
        return 1.3 if kind == 'field' else (self.bottom - self.top) * .46

    def mark(self, dl, rgb, hot, kind):
        dl.push_clip_rect(*self.box, True)
        if self.empty:
            for x in range(int(self.left), int(self.right) - 5, 10):
                dl.add_line(x, self.mid, x + 5, self.mid, (*rgb, .38))
        else:
            alpha = (.14 if hot else .018) if kind == 'field' else (.15 if hot else .07)
            dl.add_rect_filled(self.left, self.top, self.right, self.bottom, (*rgb, alpha), 3.)
            if hot:
                dl.add_rect(self.left, self.top, self.right, self.bottom, (*rgb, .92), 3.)
            elif kind != 'field':
                dl.add_rect_filled(self.left, self.top, self.left + 3, self.bottom, (*rgb, .82))
            else:
                dl.add_line(self.left, self.bottom - 1, self.right, self.bottom - 1, (*rgb, .21))
        dl.pop_clip_rect()


def locate(sheet, site, box, x, y):
    left, top, right, bottom = box
    track = sheet.track
    if not sheet.fixed:
        y -= sheet.viewport.scroll_offset[1]
    empty = site.first == site.stop
    if empty:
        before = track.y(site.first - 1) + track.step
        mid = y + (before + track.y(site.first)) / 2
        y0, y1 = mid - 3, mid + 3
    else:
        y0 = y + track.y(site.first) + 1
        y1 = y + track.y(site.stop - 1) + track.step - 1
        mid = (y0 + y1) / 2
    x0, x1 = max(left, x + site.left), min(right, x + site.right)
    shown = y0 < bottom and y1 > top and x1 > x0
    if shown:
        y0, y1 = max(top, y0), min(bottom, y1)
        mid = (y0 + y1) / 2
    tip = mid if shown else min(bottom - 4, max(top + 4, mid))
    return End(box, x0, x1, y0, y1, mid, tip, shown, empty)


def curve(dl, x, y, a, u, v, b, rgb, hot):
    """Cubic with horizontal tangents and linearly tapering width."""
    if max(a, b) < 3:
        run = (u - x) * .46
        dl.add_bezier_cubic(x, y, x + run, y, u - run, v, u, v, (*rgb, .9 if hot else .22), 2. if hot else 1.)
        for px, py in ((x, y), (u, v)):
            dl.add_circle_filled(px, py, 3. if hot else 1.6, (*rgb, .96 if hot else .5))
        return
    previous = x, y, a
    steps = 1 if y == v else 22
    for k in range(1, steps + 1):
        t = k / steps
        px, py, w = previous
        q = x + t * (u - x)
        r = y + (3 - 2 * t) * t * t * (v - y)
        h = a + t * (b - a)
        dl.add_quad_filled(px, py - w, q, r - h, q, r + h, px, py + w, (*rgb, .37 if hot else .19))
        previous = q, r, h
    for sign in (-1, 1):
        dl.add_bezier_cubic(x, y + sign*a, x + (u-x)/3, y + sign*(2*a+b)/3,
                            u - (u-x)/3, v + sign*(a+2*b)/3, u, v + sign*b, (*rgb, .72 if hot else .42), 1.)
