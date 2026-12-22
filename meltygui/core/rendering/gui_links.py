"""Late drawing from the graph's existing aliases, child keys and geometry."""
from meltygui.core.rendering.keyed import KeyPath, LiveKeys

# Renderer -> extra ink after placement. Nothing here owns a view or an input.
overlays = {}


def inside(box, point):
    return box and box[0] <= point[0] < box[2] and box[1] <= point[1] < box[3]


def screen(box, origin):
    x, y = origin
    return box[0] + x, box[1] + y, box[2] + x, box[3] + y


def clipped(graph, node, local):
    if local:
        x, y, r, s = screen(local, graph.origin(node))
        a, b, c, d = graph.clip_rect(node)
        if max(x, a) < min(r, c) and max(y, b) < min(s, d):
            return max(x, a), max(y, b), min(r, c), min(s, d)


def pages(cache, source):
    for ed in source.each():
        for node in cache._peers(ed):
            if cache.states[node] is ed.pane and ed.seen == source.head:
                yield node, ed


def literal(branch, path):
    tree = branch.tree
    node = branch.entry()
    for key in path:
        found = tree.source.native.tree_find(node, key) if node >= 0 else None
        if found is None:
            return
        node = found[0]
    return tree.where(branch.path + path[:-1], path[-1], node)


def fields(cache, owner):
    collection = overlays.get(cache.records[owner][2]) is links
    for node, *_ in cache.graph.visible_children(owner):
        key = cache.declarations[node].key
        if isinstance(key, KeyPath):
            yield key.parts, node
        elif not collection and key is not None:
            # A custom control may name several inputs, e.g. area uses (width, height).
            for part in key if isinstance(key, tuple) else (key,):
                yield (part,), node


def field_box(cache, node):
    owner = cache.graph.parent(node)
    box = cache.graph.clip_rect(node)
    if overlays.get(cache.records[owner][2]) is links:
        return (cache.graph.clip_rect(owner)[0], *box[1:])
    return box


def connections(cache, owner):
    graph = cache.graph
    value = cache.invocations[owner][0]
    for peer in cache._peers(value):
        if peer <= owner and cache.records[peer][2] is cache.records[owner][2]:
            continue
        controls = dict(fields(cache, owner))
        for path, node in fields(cache, peer):
            if path in controls:
                yield controls[path], field_box(cache, node), None, None

    # Use the branch the collection drew. Reading Source.tree here could land a newer parse.
    rows = cache.states[owner].tree.rows
    if rows and isinstance(rows.top.keys, LiveKeys):
        from meltygui.model.tree_model import Keys
        if not isinstance(rows.top.keys, Keys):
            return
        branch = rows.top.keys.branch
        for page, ed in pages(cache, branch.tree.source):
            for path, node in fields(cache, owner):
                span = literal(branch, path)
                if span and span[0] < span[1]:
                    yield node, clipped(graph, page, ed.literal(*span)), ed, span[0]


def links(cache, owner, dl, origin):
    point = cache.imgui.get_mouse_pos()
    grab = cache.imgui_input.grab
    for node, box, ed, start in connections(cache, owner):
        field = screen(field_box(cache, node), origin)
        peer = box and screen(box, origin)
        hot = grab == node if grab and ed else inside(field, point) or inside(peer, point)
        if hot and ed and cache.imgui.is_mouse_clicked(2):
            line, col = ed.doc.place(start)
            ed.handle.jump(ed.numbers.number(line), column=col)
        if not peer:
            continue
        a, b = sorted((field, peer))
        ink = (.19, .82, 1., .96 if hot else .28)
        if hot:
            for rect in (a, b):
                dl.add_rect_filled(*rect, (.19, .82, 1., .14), 3.)
                dl.add_rect(*rect, ink, 3.)
        x, y, r, s = a[2], a[3] - 1., b[0], b[3] - 1.
        if r > x:
            # Bend together near the gap so unequal literal widths don't cross the tracks.
            start = max(x, r - 192.)
            weight = 2. if hot else 1.
            if start > x:
                dl.add_line(x, y, start, y, ink, weight)
            mid = (start + r) / 2
            dl.add_bezier_cubic(start, y, mid, y, mid, s, r, s, ink, weight, 24)
        elif hot and (a[3] <= b[1] or b[3] <= a[1]):
            top, bottom = sorted((a, b), key=lambda box: box[1])
            dl.add_line(top[0], top[3], bottom[0], bottom[1], ink, 2.)


# The revision example adds full-width bands between real editors.
COLORS = {'insert': (.20, 1., .63), 'replace': (1., .65, .24),
          'delete': (1., .29, .42), 'equal': (.19, .82, 1.)}


def band(graph, page, ed, first, stop):
    top = ed.rows.before(first) * ed.lh - ed.handle.scroll[1]
    bottom = ed.rows.before(stop) * ed.lh - ed.handle.scroll[1]
    if first == stop:
        top, bottom = top - 1, top + 1
    return clipped(graph, page, (0., top, graph.rect(page)[2], bottom))


def ribbons(cache, owner, dl, origin):
    from meltygui.model.comparison_model import changes
    graph = cache.graph
    left, right = cache.invocations[owner][0]
    pair = [(n, ed) for source in (left, right) for n, ed in pages(cache, source)
            if graph.parent(graph.parent(n)) == owner]
    if len(pair) != 2:
        return
    (p, a), (q, b) = pair
    x, y = cache.imgui.get_mouse_pos()
    point = x - origin[0], y - origin[1]
    for kind, i, j, k, end in changes(cache.states[owner].work, left, right, cache.request_frame):
        u, v = band(graph, p, a, i, j), band(graph, q, b, k, end)
        hot = inside(u, point) or inside(v, point)
        if (i == j and not v) or (k == end and not u):
            continue
        if kind == 'equal':
            if not hot:
                continue
            page, ed, base = (p, a, i) if inside(u, point) else (q, b, k)
            row = int((point[1] - graph.origin(page)[1] + ed.handle.scroll[1]) // ed.lh)
            offset = ed.rows.line(row) - base
            i, k = i + offset, k + offset
            u, v = band(graph, p, a, i, i + 1), band(graph, q, b, k, k + 1)
        if hot and cache.imgui.is_mouse_clicked(2):
            peer, line = (b, k) if inside(u, point) else (a, i)
            peer.handle.jump(peer.numbers.number(min(line, peer.doc.lines - 1)))
        color = COLORS[kind]
        for box in (u, v):
            if box:
                dl.add_rect_filled(*screen(box, origin), (*color, .24 if hot else .10))
        if u and v:
            first, second = sorted((u, v))
            if first[2] >= second[0]:
                continue
            _, top, x, bottom = screen(first, origin)
            r, high, _, low = screen(second, origin)
            dl.add_quad_filled(x, top, r, high, r, low, x, bottom, (*color, .49 if hot else .23))
            for start, stop in ((top, high), (bottom, low)):
                dl.add_line(x, start, r, stop, (*color, .92 if hot else .55), 1.)
