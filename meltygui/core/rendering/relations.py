"""Join fields by owner identity and typed key path, after layout and before presentation."""
from itertools import combinations
from typing import NamedTuple


class Ribbon(NamedTuple):
    before: tuple
    after: tuple
    color: tuple


def projection(graph, node, origin):
    l, t, r, b = graph.clip_rect(node)
    x, y = graph.origin(node)
    dx, dy = origin

    def project(box):
        if box is None:
            return l + dx, t + dy, r + dx, b + dy
        left, top = max(l, x + box[0]), max(t, y + box[1])
        right, bottom = min(r, x + box[2]), min(b, y + box[3])
        if left < right and top < bottom:
            return left + dx, top + dy, right + dx, bottom + dy
    return project


def pairs(cache, origin):
    groups = {}
    for node, (owner, fields) in cache.relations.items():
        groups.setdefault(id(owner), []).append((node, fields))
    graph = cache.graph
    for group in groups.values():
        for (a, first), (b, second) in combinations(group, 2):
            if not graph.visible(a) or not graph.visible(b):
                continue
            a_keys = () if callable(first) else first
            if callable(first):
                first = first(() if callable(second) else second)
            if callable(second):
                second = second(a_keys)
            common = first.keys() & second.keys()
            if not common:
                continue
            project_a, project_b = projection(graph, a, origin), projection(graph, b, origin)
            for path in common:
                left, right = project_a(first[path]), project_b(second[path])
                if left and right:
                    yield path, left, right


def paint(cache, dl, origin, mouse, show_all=False):
    mx, my = mouse
    for path, a, b in pairs(cache, origin):
        hot = any(l <= mx < r and t <= my < d for l, t, r, d in (a, b))
        if a[0] > b[0]:
            a, b = b, a
        if isinstance(path, Ribbon):
            for box in (a, b):
                dl.add_rect_filled(*box, (*path.color, .23 if hot else .09))
            dl.add_quad_filled(a[2], a[1], b[0], b[1], b[0], b[3], a[2], a[3],
                               (*path.color, .65 if hot else .32))
        elif hot or show_all:
            color = (.18, .85, 1.25, .92 if hot else .24)
            for box in (a, b):
                if hot:
                    dl.add_rect_filled(*box, (*color[:3], .11), 3.)
                dl.add_rect(*box, color, 3.)
            if a[2] <= b[0]:
                x, y = a[2], (a[1] + a[3]) / 2
                u, v = b[0], (b[1] + b[3]) / 2
                mid = (x + u) / 2
                dl.add_bezier_cubic(x, y, mid, y, mid, v, u, v, color, 2.)
            else:
                if a[1] > b[1]:
                    a, b = b, a
                x, y = (a[0] + a[2]) / 2, a[3]
                u, v = (b[0] + b[2]) / 2, b[1]
                mid = (y + v) / 2
                dl.add_bezier_cubic(x, y, x, mid, u, mid, u, v, color, 2.)
