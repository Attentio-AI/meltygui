"""Connections between rendered views. Trace a path and open its field beside the pointer."""
from collections import defaultdict
from difflib import SequenceMatcher
from typing import NamedTuple

import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.gui_any import default_for
from meltygui.core.rendering.keyed import keyed
from meltygui.core.rendering.render_output import Box
from meltygui.editor.rows import Page
from meltygui.model.source_model import Source
from meltygui.model.source_scope_model import Scope
from meltygui.model.tree_model import Branch


BLUE = (.22, .70, 1.2)
MINT = (.19, .91, .67)
GOLD = (1.15, .69, .21)
ROSE = (1.16, .33, .47)
IRIS = (.77, .53, 1.1)
TINTS = (BLUE, MINT, IRIS, GOLD)


class Row(NamedTuple):
    line: object
    origin: tuple
    box: Box

    def span(self, low, high):
        line, x = self.line, self.origin[0]
        left = line.x(low)
        right = line.x(high - 1) + line.cell if high > low else left + line.cell
        return self.box.cut(x + left - 2, self.box.y, x + right + 2, self.box.bottom)


class Field(NamedTuple):
    owner: int
    path: tuple
    tint: tuple


class Link(NamedTuple):
    key: tuple
    label: str
    tint: tuple
    a: Box
    b: Box
    path: list
    ribbon: bool
    field: Field | None
    jump: tuple | None = None


def connect(key, label, tint, a, b, rail=None, ribbon=False, field=None, clear=0.):
    if a.x > b.x:
        a, b = b, a
        rail = None
    x, y, end, target = a.right, a.mid, b.x, b.mid
    path = []
    if rail is not None and x < rail < end - 32:
        end, target = rail + 12, b.bottom - 1
        # Leave earlier literals along the row edge, clear the rest of the expression before turning.
        if clear > x + 8:
            y = a.y + 1 if target < y else a.bottom - 1
            path.append(((a.x + a.right) * .5, y))
            x = min(clear + 8, rail)
    length = end - x
    for step in range(33):
        t = step / 32
        s = t * t * (3 - 2 * t)
        path.append((x + length * (t * 1.45 - s * .45), y + s * (target - y)))
    if end != b.x:
        path.extend([(b.x - 14, target), (b.x - 9, target - 2), (b.x - 6, b.mid + 2), (b.x, b.mid)])
    return Link(key, label, tint, a, b, path, ribbon, field)


def pages(views):
    result = defaultdict(dict)
    for v in views:
        if not isinstance(v.output, Page):
            continue
        x, y = v.origin
        for line in v.output.lines:
            box = v.clip.cut(x + line.gutter, y + line.y, v.clip.right, y + line.y + line.height)
            if box:
                result[v.output.source][line.number] = Row(line, v.origin, box)
    return result


def literal(branch, path, rows):
    tree, entry = branch.tree, branch.entry()
    if entry < 0:
        return
    native = tree.source.native
    for key in path:
        found = native.tree_find(entry, key)
        if not found:
            return
        entry = found[0]
    # The tree can still describe the previous edit. Use the same splice map as a property write.
    where = tree.where(branch.path + path[:-1], path[-1], entry)
    if not where:
        return
    line, start = native.place(where[0])
    last, stop = native.place(where[1])
    row = rows.get(line)
    if row:
        box = row.span(start, stop if last == line else len(row.line.text))
        if box:
            return box, row.origin[0] + row.line.x(len(row.line.text)), None
    return None, 0., (tree.source, line + 1, start)


def properties(views, docs):
    roots = {v.node: v for v in views}
    seen = {}
    for v in views:
        if not v.path or v.parent not in roots:
            continue
        owner = roots[v.parent]
        value = owner.value
        label = '.'.join(map(str, v.path))
        key = owner.identity, v.path
        writable = v.editable and owner.editable
        if key in seen:
            earlier = seen[key]
            field = Field(earlier.parent, v.path, IRIS) if earlier.editable and writable else None
            yield connect(key, label, IRIS, earlier.clip, v.clip, owner.clip.x, field=field)
        seen[key] = v
        if not docs:
            continue
        branch = value.tree if isinstance(value, (Source, Scope)) else value if isinstance(value, Branch) else None
        if branch is not None and branch.tree.source in docs:
            found = literal(branch, v.path, docs[branch.tree.source])
            if found:
                box, clear, jump = found
                color = TINTS[sum(label.encode()) % len(TINTS)]
                key = v.parent, v.path
                if jump:
                    yield Link(key, label, color, v.clip, v.clip, [], False, None, jump)
                else:
                    field = Field(v.parent, v.path, color) if writable else None
                    yield connect(key, label, color, box, v.clip, owner.clip.x, field=field, clear=clear)


def extent(rows, start, stop, left=False):
    if start == stop:
        # The other document has a gap. Taper to the boundary, including after its last line.
        row = rows.get(start) or rows.get(start - 1)
        if row:
            y = row.origin[1] + row.line.y + (0 if start in rows else row.line.height)
            if row.box.y <= y <= row.box.bottom:
                x = row.box.x
                if left:
                    x = max(x, min(row.box.right - 6, row.origin[0] + row.line.x(len(row.line.text))))
                return Box(x, y, x + 5, y)
        return
    boxes = []
    for number, row in rows.items():
        if start <= number < stop:
            text = row.line.text
            box = row.span(len(text) - len(text.lstrip()), len(text))
            if box:
                boxes.append(box)
    if boxes:
        return Box(min(b.x for b in boxes), min(b.y for b in boxes),
                   max(b.right for b in boxes), max(b.bottom for b in boxes))


class Comparison:
    def __init__(self):
        self.stamp = None
        self.edits = ()

    def changes(self, docs):
        if len(docs) != 2:
            self.stamp, self.edits = None, ()
            return
        left, right = sorted(docs, key=lambda s: next(iter(docs[s].values())).box.x)
        stamp = left, left.head, right, right.head
        if stamp != self.stamp:
            # Only compare small buffers synchronously in the experiment.
            if max(left.native.size, right.native.size) > 131072 or max(left.native.lines, right.native.lines) > 2048:
                return
            lines = [s.native.texts(0, s.native.lines) for s in (left, right)]
            self.edits = []
            for kind, i, j, k, m in SequenceMatcher(None, *lines).get_opcodes():
                if kind == 'equal':
                    continue
                if kind == 'replace':
                    n = min(j - i, m - k)
                    self.edits.append(('replace', i, i + n, k, k + n))
                    i, k = i + n, k + n
                if i != j or k != m:
                    self.edits.append(('insert' if i == j else 'delete', i, j, k, m))
            self.stamp = stamp
        for kind, i, j, k, m in self.edits:
            a, b = extent(docs[left], i, j, True), extent(docs[right], k, m)
            if a and b:
                label, color = {'insert': ('Added', MINT), 'delete': ('Removed', ROSE),
                                'replace': ('Changed', GOLD)}[kind]
                yield connect((kind, i, k), label, color, a, b, ribbon=True)


def paint(link, hot):
    dl = imgui.get_window_draw_list()
    color, path = link.tint, link.path
    ink = (*color, 1. if hot else .39)
    if link.jump:
        b = link.b
        dl.add_circle(b.x, b.mid, 3., ink, 12, 1.5)
        if hot:
            dl.add_rect(*b, ink, 3.)
            text = f'Line {link.jump[1]}'
            dl.add_text(b.x - imgui.core._box_text(text).x - 10, b.mid - imgui.get_text_line_height() / 2,
                        ink, text)
        return
    for box in (link.a, link.b):
        if box.bottom == box.y:
            dl.add_line(box.x, box.y, box.right + 10, box.y, ink, 2.)
            continue
        if link.ribbon or hot:
            dl.add_rect_filled(*box, (*color, .09 if hot else .046), 3.)
        else:
            dl.add_line(box.x, box.bottom - 1, box.right, box.bottom - 1, (*color, .19), 1.)
        if hot:
            dl.add_rect(*box, ink, 3., 0, 1.6)
        elif link.ribbon:
            dl.add_line(box.x, box.y, box.x, box.bottom, ink, 2.)
    if link.ribbon:
        a, b = link.a, link.b
        r, s = (a.bottom - a.y) * .5, (b.bottom - b.y) * .5
        top, bottom = [], []
        for at, (x, y) in enumerate(path):
            t = at / (len(path) - 1)
            radius = r + (s - r) * t * t * (3 - 2 * t)
            top.append((x, y - radius))
            bottom.append((x, y + radius))
        for i in range(1, len(top)):
            dl.add_quad_filled(*top[i - 1], *top[i], *bottom[i], *bottom[i - 1], (*color, .15 if hot else .064))
        for edge in (top, bottom):
            dl.add_polyline(edge, ink, 0, 1.6 if hot else 1.)
    else:
        if hot:
            dl.add_polyline(path, (*color, .18), 0, 7.)
        dl.add_polyline(path, ink, 0, 2.5 if hot else 1.3)
        for point in (path[0], path[-1]):
            dl.add_circle_filled(*point, 4. if hot else 2.8, ink)


@gui(listen=(), no_save=('diff',))
def draw_links(input_value: tuple, diff: Comparison, cache=None):
    docs = pages(input_value)
    links = (*properties(input_value, docs), *diff.changes(docs))
    for link in links:
        paint(link, False)
    cache.publish(links)


def pick(links, x, y, held):
    for link in links:
        if held == link.key or (held is None and (link.a.contains(x, y) or link.b.contains(x, y))):
            return link
    nearest, distance = None, 6.
    for link in links:
        if not link.a.right <= x <= link.b.x:
            continue
        for (u, v), (w, z) in zip(link.path, link.path[1:]):
            if u <= x < w:
                dy = abs(y - (v + (z - v) * (x - u) / (w - u)))
                if link.ribbon:
                    t = (x - link.a.right) / (link.b.x - link.a.right)
                    dy -= ((1 - t) * (link.a.bottom - link.a.y) + t * (link.b.bottom - link.b.y)) * .5
                if dy < distance:
                    nearest, distance = link, dy
                break
    return nearest


@gui(listen=())
def draw_trace(input_value: tuple, width=0., height=0., cache=None):
    link, stack, peers = input_value
    cache.publish((link.jump or link.field) if link else None)
    dl = imgui.get_window_draw_list()
    if link:
        paint(link, True)
    if stack:
        box = stack[-1].clip
        for peer in peers:
            dl.add_rect(*peer, (*IRIS, .9), 3., 0, 1.8)
        dl.add_rect(*box, (*BLUE, .85), 3., 0, 1.8)
        text = '  /  '.join(v.name for v in stack)
        if link:
            text += '    ' + link.label
        size = imgui.core._box_text(text)
        x = max(4, min(box.x, width - size.x - 24))
        y = box.y - size.y - 16 if box.y > size.y + 20 else min(box.bottom + 4, height - size.y - 16)
        dl.add_rect_filled(x, y, x + size.x + 20, y + size.y + 12, (.04, .08, .15, .96), 6.)
        dl.add_text(x + 10, y + 6, (.82, .94, 1.), text)


@gui(width=240, height=66)
def draw_probe(input_value: object, field=None, width=0., height=0.):
    """Open the field published by the trace. Reuse its actual value view and mapping."""
    dl = imgui.get_window_draw_list()
    dl.add_rect_filled(0., 0., width, height, (.045, .055, .082), 6.)
    dl.add_rect(0., 0., width, height, field.tint, 6.)
    dl.add_text(10., 7., field.tint, '.'.join(map(str, field.path)))
    owner = input_value
    try:
        for part in field.path[:-1]:
            owner = keyed(type(owner)).get(owner, part)
        kind, key = keyed(type(owner)), field.path[-1]
        value = kind.get(owner, key)
    except (AttributeError, LookupError, TypeError):
        return False, input_value
    if kind.put is None:
        return False, input_value
    changed, value = default_for(value, key)(value, left=8., top=31., width=max(width - 16, 1.),
                                             height=max(height - 39, 1.))
    if changed:
        kind.put(owner, key, value)
    return changed, input_value


class Links:
    """Read the displayed views, then the rendered paths, then the highlighted field."""

    def __init__(self):
        self.held = self.trace = self.probe = None
        self.middle = False

    def draw(self, views, layer, cache, width, height):
        (x, y), buttons, _, modifiers, _ = cache.imgui_input.sample
        x, y = x - cache.origin[0], y - cache.origin[1]
        middle = buttons[2] and not self.middle and not cache.imgui_input.grab
        self.middle = buttons[2]
        links = layer(draw_links, views) if cache.paths or any(v.output is not None for v in views) else ()
        covered = cache.graph.windows() and cache.graph.hits(x, y)[0] is not None
        inspect = modifiers[1] and not covered
        if self.probe and cache.focus.stack:
            active = next((link for link in links if link.field == self.probe), None)
        else:
            active = None if covered else pick(links, x, y, self.held if buttons[0] else None)
        self.held = active.key if active and buttons[0] else None
        target = None
        if active or inspect:
            stack = tuple(v for v in views if v.clip.contains(x, y)) if inspect else ()
            peers = ()
            if stack and not isinstance(stack[-1].value, (int, float, str, bytes, type(None))):
                peers = tuple(v.clip for v in views if v.value is stack[-1].value and not v.clip.contains(x, y))
            trace = active, stack, peers
            if trace != self.trace:
                self.trace = trace
            target = layer(draw_trace, self.trace)
        else:
            self.trace = None
        opened = middle and isinstance(target, Field)
        position = {}
        if opened:
            self.probe = target
            position = dict(left=max(0., min(x - 120, width - 240)), top=max(0., min(y + 14, height - 66)))
        elif middle and target:
            source, line, column = target
            source.jump(line, column)
        if self.probe:
            owner = next((v for v in views if v.node == self.probe.owner), None)
            if owner:
                _, _, state = draw_probe(owner.value, field=self.probe, popup=opened, movable=True,
                                         resizable=True, initial=position, return_extras=True, **position)
                if opened and state is not None:
                    # Keep a resized probe, but reopen it at this press.
                    state.left, state.top = position['left'], position['top']
            if not owner or not cache.focus.stack:
                self.probe = None
