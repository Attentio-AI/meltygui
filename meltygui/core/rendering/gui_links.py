"""Links: a ribbon between the places where views show the same thing.

    link(token)                     # in a view's body: this view shows `token`
    link(token, (x, y, w, h))       # ... in this part of it, in the view's own coordinates
    link(token, ())                 # it names a relation and shows no end of it itself
    link(model, where)              # it shows any part of `model`: where(part) -> (x, y, w, h) or None

A token is any hashable value. Views that give equal tokens are linked, whatever they are and
wherever they stand. `place(container, key)` is the token of one item of a dict, a list, a Source.
A tuple token reads (model, part, model, part ...): a view that gave `link(model, where)` is asked
where each of its parts is, when the window is presented. So a relation between two texts is
`link((old, range(3, 7), new, range(3, 9)), (), color)` and both editors find their lines.

A link is drawn while the pointer is over one of its ends; one with a `color` is drawn always.

Nothing is stored but what the bodies said on their last run (`RetainedGui.links`: node -> [the
run it is of, (token, rect, color) ...]). The window draws the ribbons where it presents (`draw`),
from where the graph has each view now: a scroll, a divider or a resize moves a ribbon without
running a view, and so does the pointer.

Levers: `TINT`, `FILL`, `EDGE`, `STEPS`.
Not here: a link from an immediate root (it has no node), ribbons across OS windows.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import _window

TINT = (.35, .65, 1.)       # a ribbon's colour where no link gives one
FILL, EDGE = .22, .9        # the alpha of its band, and of its edges and the frames of its ends
STEPS = 16                  # pieces a ribbon's curve is drawn in


def place(container, key):
    """The token of the item under `key` of `container`: its own name for it (`__link__`), else its identity and the key."""
    named = getattr(container, '__link__', None)
    return (id(container), key) if named is None else named(key)


def link(token, rect=None, color=None):
    """Say, in a view's body, that the view shows `token` (see the module's text). `color` is (r, g, b)."""
    window = _window.get()
    cache = window.cache if window is not None else None
    if cache is None or not cache.stack:
        return
    node, runs = cache.stack[-1], cache.executor
    found = cache.links.get(node)
    if found is None or runs.ran_since(node, found[0]):
        found = cache.links[node] = [runs.runs]         # the first link of this run: the last run's are gone
    found.append((token, rect, color))


def box(graph, origin, node, rect):
    """((left, top, right, bottom), clip) of `rect` of the view `node` in the window: across it stays
    inside what is seen of the view (`clip`), up and down it is where the part is, in sight or not."""
    clip = tuple(edge + origin[at % 2] for at, edge in enumerate(graph.clip_rect(node)))
    x, y = graph.origin(node)
    if rect is None:
        rect = (0., 0.) + graph.rect(node)[2:]
    left, top = x + rect[0] + origin[0], y + rect[1] + origin[1]
    left, right = max(left, clip[0]), min(left + rect[2], clip[2])
    return (left, top, max(right, left), top + rect[3]), clip


def ribbon(dl, a, b, across, color):
    """A band between the facing sides of the boxes `a` and `b`: `across` from the right of one to
    the left of the other, else down from the bottom of one to the top of the other."""
    if not across:
        a, b = (a[1], a[0], a[3], a[2]), (b[1], b[0], b[3], b[2])       # the same curve, with x and y swapped
    if a[0] > b[0]:
        a, b = b, a
    low, high = [], []
    for step in range(STEPS + 1):
        t = step / STEPS
        ease = t * t * (3. - 2. * t)
        x, top, bottom = a[2] + (b[0] - a[2]) * t, a[1] + (b[1] - a[1]) * ease, a[3] + (b[3] - a[3]) * ease
        low.append((x, top) if across else (top, x))
        high.append((x, bottom) if across else (bottom, x))
    for at in range(STEPS):
        dl.add_quad_filled(*low[at], *low[at + 1], *high[at + 1], *high[at], (*color, FILL))
    for edge in (low, high):
        dl.add_polyline(edge, (*color, EDGE), 0, 1.5)


def draw(cache, dl, origin):
    """Draw the ribbons of the surface `cache`: called where it presents, while a view of it gave a link."""
    links, graph, runs = cache.links, cache.graph, cache.executor
    ends, finders = {}, {}
    for node, found in tuple(links.items()):
        if found[0] < cache.linked and (node not in cache.records or runs.ran_since(node, cache.linked)):
            del links[node]             # its view is gone, or ran again and said nothing
            continue
        for token, rect, color in found[1:]:
            (finders if callable(rect) else ends).setdefault(token, []).append((node, rect, color))
    cache.linked = runs.runs
    px, py = imgui.get_mouse_pos()
    for token, found in ends.items():
        for at in range(0, len(token) - 1, 2) if finders and type(token) is tuple else ():
            for node, where, color in finders.get(token[at], ()):
                found.append((node, where(token[at + 1]), color))
        shown = sorted(((*box(graph, origin, node, rect), color) for node, rect, color in found if rect is None or rect),
                       key=lambda end: end[0])
        color = next((color for _, _, color in shown if color is not None), None)
        if len(shown) < 2 or color is None and not any(
                max(a[0], clip[0]) <= px < min(a[2], clip[2]) and max(a[1], clip[1]) <= py < min(a[3], clip[3])
                for a, clip, _ in shown):
            continue
        for (a, clip_a, _), (b, clip_b, _) in zip(shown, shown[1:]):
            # Side by side or one above the other: as the two views stand (as the two parts do, in one view).
            (l, t, r, d), (l2, t2, r2, d2) = (clip_a, clip_b) if clip_a != clip_b else (a, b)
            dl.push_clip_rect(min(clip_a[0], clip_b[0]), min(clip_a[1], clip_b[1]),
                              max(clip_a[2], clip_b[2]), max(clip_a[3], clip_b[3]), True)
            ribbon(dl, a, b, max(l2 - r, l - r2) >= max(t2 - d, t - d2), color or TINT)
            dl.pop_clip_rect()
        for a, clip, _ in shown:
            dl.push_clip_rect(*clip, True)
            dl.add_rect(a[0] - 1, a[1], a[2] + 1, a[3], (*(color or TINT), EDGE), 3.)
            dl.pop_clip_rect()
