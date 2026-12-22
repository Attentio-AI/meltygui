"""Edit either revision of the same function. Both buffers are disposable."""
from difflib import SequenceMatcher
from functools import lru_cache

from meltygui import Source, columns, gui, imgui, os_window
from meltygui.rust import draw_editor

before = Source("""def grade(signal):
    gain = 1.5
    bias = 0.1
    debug = True
    print(signal)
    result = signal * gain + bias

    return result
""", "grade.py")
after = Source("""def grade(signal):
    gain = 1.75
    bias = 0.1
    result = signal * gain + bias

    if result < 0.0:
        return 0.0
    return result
""", "grade.py")


@lru_cache(maxsize=1)
def changes(a, av, b, bv):
    return SequenceMatcher(None, a.rows(0, a.lines), b.rows(0, b.lines)).get_opcodes()


def ribbons(cache, old, new):
    panes = {ed.source: (ed, cache.window_rect(node)) for node, ed in cache.editors.items()}
    if old not in panes or new not in panes:
        return
    a, (x, y, w, h) = panes[old]
    b, (u, v, _, k) = panes[new]
    ox, oy = cache.origin
    left, right = x + w + ox, u + ox
    dl = imgui.get_window_draw_list()
    dl.push_clip_rect(left, oy + max(y, v), right, oy + min(y + h, v + k), True)
    ink = {"insert": (.04, .72, .33, .55), "delete": (1., .12, .08, .52), "replace": (.09, .57, 1., .59)}

    def edge(ed, top, index):
        return oy + top + ed.rows.before(index) * ed.lh - ed.pane.scroll_offset[1]

    for kind, i, j, p, q in changes(a.doc, a.doc.version, b.doc, b.doc.version):
        if kind != "equal":
            dl.add_quad_filled(left, edge(a, y, i), right, edge(b, v, p),
                               right, edge(b, v, q), left, edge(a, y, j), ink[kind])
    dl.pop_clip_rect()


@gui
def revisions(input_value, split: list):
    with columns(("before", "after"), sizes=split or None, padding=42) as panes:
        with panes.cell("before"):
            draw_editor(before, name="Before")
        with panes.cell("after"):
            draw_editor(after, name="After")
        split[:] = panes.sizes()


@os_window(name="Revision ribbons", app_id="meltygui-revision-ribbons", width=1120, height=410, use_cache=False)
def demo(cache=None):
    revisions(None)
    ribbons(cache, before, after)
