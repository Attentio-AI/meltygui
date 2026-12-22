"""Links between the places one datum is shown, found again at every presentation.

    draw_editor(source); draw_any(source)         # a literal and its control: nothing to write
    draw_any(mix); draw_any(mix, name='copy')     # two views of one dict
    changes = Comparison(before, after)           # model/comparison_model.py: editors of both get ribbons

Kept between frames: `RetainedGui.fields` alone, node -> (holder, what). The wrapper writes a collection's
row as (the collection's node, its keys) and draw_editor writes itself as (0, its session). A place is
(anchor, keys): code by its file and the keys from the module down, any other value by the container
that holds it (`address`). Rectangles are read from the graph and the editor at each presentation, so a
scroll, a fold, an edit or a resize needs nothing here.

Levers: `address` (what is the same datum), `box` (where text is), `curve` and `ribbon` (the looks).
Not here: a place that is not in sight has no mark (examples/links_lost_hidden.py).
"""
from meltygui.core.rendering.keyed import keyed
from meltygui.model.comparison_model import Comparison
from meltygui.model.source_model import Source
from meltygui.model.source_scope_model import Scope
from meltygui.model.tree_model import Branch
from meltygui_imgui import DRAW_LIST_ANTI_ALIASED_FILL as SMOOTH

FIELD = (.24, .76, 1.12)
COMPUTED = (.86, .52, 1.16)     # a link to what a value was computed from
CHANGE = {'replace': (1.18, .63, .18), 'insert': (.19, 1., .64), 'delete': (1.12, .28, .36)}
STEPS = 16      # quads in a ribbon's curve
BEND = 200.     # the most a field's link bends over
# Bonus, off in the minimum (examples/links_lost_hidden.py turns it on): text that is out of sight keeps a
# tick on its editor's edge, and a middle click on any of its places has the editor go there.
FOLLOW = False
TICK = 14.      # how wide that tick is


def address(value, keys):
    """Where `keys` lead under `value`: (file, keys from the module) in code, else (id of the container
    that holds the item, (its key,)), so a view of a part and a view of the whole agree."""
    if isinstance(value, Scope):
        return value.file, value.key_path + keys
    if isinstance(value, Branch):
        return value.tree.source, value.path + keys
    if isinstance(value, Source):
        return value, keys
    try:
        for key in keys[:-1]:
            value = keyed(value.__class__).get(value, key)
    except (LookupError, AttributeError):
        return None, keys
    return id(value), keys[-1:]


def span(file, keys):
    """(low, high) offsets of the value at `keys` in the text as it is now, or None."""
    tree, entry = file.grown, 0
    if tree is None or tree.shape is None:
        return None
    for key in keys:
        found = file.native.tree_find(entry, key)
        if found is None:
            return None
        entry = found[0]
    return tree.where(keys[:-1], keys[-1], entry)


def box(ed, low, high):
    """The editor's own rectangle of the text `low .. high` on its first line. Folded away, it is
    the end of the line its fold shows, where the badge stands."""
    (line, column), (last, end) = ed.doc.place(low), ed.doc.place(high)
    row, (left, top) = ed.rows.row(line), ed.handle.scroll
    hidden = ed.rows.hidden(line)
    if hidden:
        line = ed.rows.line(row)
    if hidden or last != line:
        end = ed.doc.end(line) - ed.doc.start(line)
    start = ed.x(line, end if hidden else column) - left
    return start, row * ed.lh - top, max(ed.x(line, end) - left, start + ed.cw), (row + 1) * ed.lh - top


def band(ed, first, stop, sight, shift):
    """The lines `first .. stop` of an editor as a rectangle on the surface, held inside the editor's
    own (`sight`), and whether any of it is in sight. `shift`: the editor's top on the surface."""
    rows = ed.rows
    top, bottom = ((rows.row(line) if line < ed.doc.lines else rows.count) * ed.lh + shift - ed.handle.scroll[1]
                   for line in (first, stop))
    held = sight[0], min(max(top, sight[1]), sight[3]), sight[2], min(max(bottom, sight[1]), sight[3])
    return held, top < sight[3] and bottom > sight[1]


def inside(rect, x, y):
    return rect[0] <= x < rect[2] and rect[1] <= y < rect[3]


def curve(dl, a, b, hot, color=FIELD):
    x, y, u, v = a[2], (a[1] + a[3]) / 2, b[0], (b[1] + b[3]) / 2
    ink, weight = (*color, .9 if hot else .2), 2. if hot else 1.
    # Along its own row first: the bend stays near the far end, clear of the text between.
    bend = max(x, u - BEND)
    middle = (bend + u) / 2
    dl.add_line(x, y, bend, y, ink, weight)
    dl.add_bezier_cubic(bend, y, middle, y, middle, v, u, v, ink, weight)
    for rect, (p, q) in ((a, (x, y)), (b, (u, v))):
        dl.add_circle_filled(p, q, 3.5 if hot else 2., ink)
        if hot:
            dl.add_rect(*rect, ink, 3., 0, 1.5)


def ribbon(dl, a, b, color, hot):
    """Two bands of lines, tinted, and the smooth step that joins them."""
    for rect in (a, b):
        dl.add_rect_filled(*rect, (*color, .09 if hot else .04))
    x, top, bottom = a[2], a[1], max(a[3], a[1] + 1.)
    ink, flags = (*color, .42 if hot else .19), dl.flags
    # Quads that share an edge show a seam when each is antialiased.
    dl.flags &= ~SMOOTH
    for step in range(1, STEPS + 1):
        f = step / STEPS
        t = f * f * (3. - 2. * f)
        u, v, w = a[2] + (b[0] - a[2]) * f, a[1] + (b[1] - a[1]) * t, a[3] + (max(b[3], b[1] + 1.) - a[3]) * t
        dl.add_quad_filled(x, top, u, v, u, max(w, v + 1.), x, bottom, ink)
        x, top, bottom = u, v, max(w, v + 1.)
    dl.flags = flags


def present(cache, dl, origin):
    """Paint every link among the fields and editors in sight. The pointer picks one out."""
    fields = cache.fields
    if len({holder or node for node, (holder, _) in fields.items()}) < 2:
        return      # one collection or one editor: nothing to join
    graph, (ox, oy) = cache.graph, origin
    imgui = cache.imgui
    x, y = imgui.get_mouse_pos()
    if imgui.is_mouse_down(0):
        # A drag keeps the link it began on: the pointer counts where it was pressed.
        moved = imgui.get_mouse_drag_delta(0, 0.)
        x, y = x - moved[0], y - moved[1]

    def clip(node):
        if node not in sights:
            a, b, c, d = graph.clip_rect(node)
            sights[node] = (a + ox, b + oy, c + ox, d + oy) if c > a and d > b else None
        return sights[node]

    # Who shows what, before any rectangle is asked for: most fields share their place with nobody.
    sights, editors, places = {}, {}, {}
    for node, (holder, what) in fields.items():
        if holder:
            places.setdefault(address(cache.invocations[holder][0], what), []).append((node, holder, True))
        elif holder is None:
            # A scalar a view read from a container: exact when it is that item, else what it was computed from.
            for container, key in what[1]:
                try:
                    places.setdefault(address(container, (key,)), []).append((node, 0, what[0]))
                except TypeError:
                    pass        # a key that cannot be hashed (an array as an index) is no place
        elif clip(node):
            px, py = graph.origin(node)
            editors.setdefault(what.source, []).append((node, what, clip(node), px + ox, py + oy))

    # --- ribbons: what differs between two texts that are both in sight ---
    for file in editors:
        for model in file.each(file.models):
            if not isinstance(model, Comparison) or model.files[1] is not file or model.files[0] not in editors:
                continue
            node = editors[file][0][0]
            changes = model.read(lambda node=node: cache.wake(node))
            for _, old, before, _, top in editors[model.files[0]]:
                for _, new, after, _, other in editors[file]:
                    for kind, i, j, k, l in changes:
                        a, seen = band(old, i, j, before, top)
                        b, shown = band(new, k, l, after, other)
                        if seen or shown:
                            a, b = (a, b) if a[0] < b[0] else (b, a)
                            ribbon(dl, a, b, CHANGE[kind], a[1] <= y < max(a[3], a[1] + 1) and a[0] <= x < a[2]
                                   or b[1] <= y < max(b[3], b[1] + 1) and b[0] <= x < b[2])

    # --- fields: every place of one address, joined left to right ---
    found = []
    for (anchor, keys), shown in places.items():
        text = span(anchor, keys) if anchor in editors else None
        # Something has to show the datum itself: two values computed from it do not join each other.
        if anchor is None or len(shown) + bool(text) < 2 or not (text or any(exact for _, _, exact in shown)):
            continue
        marks = []
        for node, holder, exact in shown:
            sight = clip(node)
            if sight:
                # A row is its key and its value: from the collection's left edge to the value's right.
                marks.append((node, (clip(holder)[0], *sight[1:]) if holder else sight, exact))
        away = []
        for node, ed, sight, px, py in editors.get(anchor, ()) if text else ():
            left, top, right, bottom = box(ed, *text)
            a, b, c, d = max(left + px, sight[0]), max(top + py, sight[1]), min(right + px, sight[2]), min(bottom + py, sight[3])
            if c > a and d > b:
                marks.append((node, (a, b, c, d), True))
            elif FOLLOW:
                # Out of sight: a tick on the edge it lies beyond, which a middle click on any of its places brings in.
                a, b = min(max(left + px, sight[0]), sight[2] - TICK), min(max(top + py, sight[1]), sight[3] - 3.)
                marks.append((node, (a, b, a + TICK, b + 3.), True))
                away.append(ed)
        if len(marks) > 1:
            marks.sort(key=lambda mark: mark[1][0])
            hot = any(inside(rect, x, y) for _, rect, _ in marks)
            found.append((hot, marks))
            if hot and away and imgui.is_mouse_clicked(2):
                for ed in away:
                    line, column = ed.doc.place(text[0])
                    ed.handle.jump(ed.numbers.number(line), column=column)
    picked = any(hot for hot, _ in found)
    for hot, marks in found:
        if hot or not picked:
            same = [mark for mark in marks if mark[2]]
            for (one, a, _), (other, b, _) in zip(same, same[1:]):
                if one != other:
                    curve(dl, a, b, hot)
            # A computed value reaches a place of its input, never another computed value.
            for _, rect, exact in marks if same else ():
                if not exact:
                    curve(dl, *sorted((rect, same[0][1])), hot, COMPUTED)
