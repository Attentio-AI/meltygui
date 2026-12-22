"""Scroll either revision. Both editors use disposable copies."""
from bisect import bisect_left
from difflib import SequenceMatcher
from functools import lru_cache

from meltygui import Source, columns, gui, imgui, os_window
from meltygui.core.input.event import SCROLL
from meltygui.rust import draw_editor
from scroll_sample import revisions

EARLY_SCROLL = False  # False runs on the original field-link prototype.

before_text, after_text = revisions()
before = Source(before_text, "before.py")
after = Source(after_text, "after.py")


@lru_cache(maxsize=1)
def changes(a, av, b, bv):
    return SequenceMatcher(None, a.rows(0, a.lines), b.rows(0, b.lines)).get_opcodes()


@lru_cache(maxsize=1)
def track(a, b, av, bv, af, bf, ah, bh):
    # Shared distance, left pixels, right pixels. Travel the longer edge of each ribbon.
    diff = changes(a.doc, av, b.doc, bv)
    path = [(0, 0, 0)]
    for _, _, i, _, j in diff:
        t, x, y = path[-1]
        u, v = a.rows.before(i) * ah, b.rows.before(j) * bh
        path.append((t + max(u - x, v - y), u, v))
    return diff, path


def follow(cache, nodes, height, path, last):
    """A wheel step moves along the shared path. A jump looks up the new center on that path."""
    def seek(axis, offset):
        center = max(0, min(offset, path[-1][axis] - height)) + height / 2
        i = bisect_left(path, center, 1, len(path) - 1, key=lambda point: point[axis])
        start, end = path[i - 1], path[i]
        fraction = min(1, (center - start[axis]) / max(1, end[axis] - start[axis]))
        for k, (low, high, size) in enumerate(zip(start, end, path[-1])):
            top = low + fraction * (high - low) - height / 2
            last[k] = max(0, min(top, size - height))
        for node, y in zip(nodes, last[1:]):
            pane = cache.editors[node].pane
            if pane.scroll_offset[1] != int(y):
                pane.scroll_offset = (0., int(y))
                cache.wake(node)

    def wheel(node, dy):
        if node in nodes:
            seek(0, last[0] + dy)
            return True

    router = cache.imgui_input
    if EARLY_SCROLL and hasattr(router, "on_scroll"):
        router.on_scroll = wheel
    elif imgui.get_io().mouse_wheel and not any(imgui.get_io().mouse_down):
        node = router.owner(router.hit(imgui.get_mouse_pos()), SCROLL)
        wheel(node, -40 * imgui.get_io().mouse_wheel)
    for axis, node in enumerate(nodes, 1):
        y = cache.editors[node].pane.scroll_offset[1]
        if y != int(last[axis]):  # Native scrollbar, caret or search jump.
            if y == 0:
                return seek(0, 0)
            if y == int(path[-1][axis] - height):
                return seek(0, path[-1][0])
            return seek(axis, y)
    seek(0, last[0])


def ribbons(cache, old, new, last):
    panes = {ed.source: (node, ed, cache.window_rect(node)) for node, ed in cache.editors.items()}
    if old not in panes or new not in panes:
        return
    first, a, (x, y, w, h) = panes[old]
    second, b, (u, v, _, k) = panes[new]
    diff, path = track(a, b, a.doc.version, b.doc.version, a.rows.stamp, b.rows.stamp, a.lh, b.lh)
    follow(cache, (first, second), h, path, last)
    ox, oy = cache.origin
    left, right = x + w + ox, u + ox
    dl = imgui.get_window_draw_list()
    dl.push_clip_rect(left, oy + max(y, v), right, oy + min(y + h, v + k), True)
    ink = {"insert": (.04, .72, .33, .55), "delete": (1., .12, .08, .52), "replace": (.09, .57, 1., .59)}

    top = y + oy - a.pane.scroll_offset[1]
    other = v + oy - b.pane.scroll_offset[1]
    start = bisect_left(path, oy + max(y, v), 1, key=lambda p: max(top + p[1], other + p[2]))
    for n in range(start, len(path)):
        _, ay, by = path[n - 1]
        if min(top + ay, other + by) > oy + min(y + h, v + k):
            break
        kind = diff[n - 1][0]
        if kind != "equal":
            _, end_a, end_b = path[n]
            dl.add_quad_filled(left, top + ay, right, other + by,
                               right, other + end_b, left, top + end_a, ink[kind])
    dl.pop_clip_rect()


@gui
def comparison(input_value, split: list):
    with columns(("before", "after"), sizes=split or None, padding=42) as panes:
        with panes.cell("before"):
            draw_editor(before, name="Before")
        with panes.cell("after"):
            draw_editor(after, name="After")
        split[:] = panes.sizes()


@os_window(name="Minimal scroll", app_id="meltygui-minimal-scroll", width=1120, height=670, use_cache=False)
def demo(input_value, last: list, cache=None):
    if not last:
        last.extend((0, 0, 0))
    comparison(None)
    ribbons(cache, before, after, last)
