"""Read two versions of one file together. Both buffers are disposable.

    .venv/bin/python examples/reading_together.py

Wheel over either side or between them. One reading position moves through both texts and
each pane shows its side of it, level with the other at the knot in the gap. Where one side
has nothing (an insertion, a deletion, a fold) it waits while the other is read. Type, page,
search or drag a scrollbar in either pane as usual and the other follows. Press the knot to
let the panes go their own ways.
"""
from bisect import bisect_right
from functools import lru_cache

from meltygui import Source, columns, gui, imgui, os_window
from meltygui.rust import draw_button, draw_editor

from edit_path import EditPath, Reading
from scroll_sample import revisions

before_text, after_text = revisions()
before, after = Source(before_text, "response.py"), Source(after_text, "response.py")

FOCUS = .5      # Lever: the level where the two texts are held together, as a share of the panes' height.
GAP = 42        # Lever: room on each side of the divider for the ribbons.
KNOT = 30       # Lever: width of the button that ties and unties the panes.
WHEEL = 40.     # Pixels a wheel step scrolls a pane (gui_imgui_input.py).
INK = {"insert": (.04, .72, .33, .55), "delete": (1., .12, .08, .52), "replace": (.09, .57, 1., .59)}


class Side:
    """One editor as the reading position sees it (a pane of edit_path.py). Lines become pixels
    through the editor's own rows, so folds need nothing here."""

    def __init__(self, cache, node, ed):
        self.cache, self.node, self.ed = cache, node, ed
        self.x, self.y, self.width, self.height = cache.window_rect(node)
        self.rows, self.pitch, self.last = ed.rows, ed.lh, ed.doc.lines - 1
        self.reach = max(self.rows.count * self.pitch - self.height, 0.)
        self.focus = 0.

    @property
    def scroll(self):
        return self.ed.pane.scroll_offset[1]

    @scroll.setter
    def scroll(self, offset):
        self.ed.pane.scroll_offset = (0., offset)
        # Its body chooses the rows to paint: in this frame when it has not run yet, else in the next.
        # Past the rows it has declared (a jump of more than editor.REACH) it runs again at once.
        low, high = self.ed.held
        if low <= offset // self.pitch and (offset + self.height) // self.pitch <= high:
            self.cache.wake(self.node)
        else:
            self.cache.invalidate_id(self.node)

    def top(self, line):
        whole = min(int(line), self.last)
        above = self.rows.before(whole)
        return (above + (line - whole) * (self.rows.before(whole + 1) - above)) * self.pitch

    def line(self, y):
        row = min(max(y / self.pitch, 0.), self.rows.count)
        whole = min(int(row), self.rows.count - 1)
        return self.rows.line(whole) + row - whole

    def screen(self, line):
        """Where a line's top is drawn, from the window's content origin."""
        return self.y + self.top(line) - self.scroll


@lru_cache(maxsize=1)
def route(old, old_version, new, new_version):
    """The diff, once per pair of versions. Everything else is per frame and about lines in view."""
    return EditPath(old.rows(0, old.lines), new.rows(0, new.lines))


def together(cache, reading, old, new):
    """Call after both editors: ties their scrolling to one reading position and draws the ribbons."""
    found = {ed.source: Side(cache, node, ed) for node, ed in cache.editors.items() if ed.pane is not None}
    if old not in found or new not in found:
        return
    panes = old, new = found[old], found[new]
    path = route(old.ed.doc, old.ed.doc.version, new.ed.doc, new.ed.doc.version)
    ox, oy = cache.origin
    left, right = old.x + old.width, new.x
    top, bottom = max(old.y, new.y), min(old.y + old.height, new.y + new.height)
    level = top + round(FOCUS * (bottom - top))
    for pane in panes:
        pane.focus = level - pane.y
    x, y = imgui.get_mouse_pos()
    over = old.x <= x - ox < new.x + new.width and top <= y - oy < bottom and not cache.focus.stack
    wheel = -imgui.get_io().mouse_wheel * WHEEL if over else 0.
    for pane, offset in zip(panes, reading.frame(path, panes, wheel, prefer=int(new.ed.focused))):
        if pane.scroll != offset:
            pane.scroll = offset
    dl = imgui.get_window_draw_list()
    dl.push_clip_rect(left + ox, top + oy, right + ox, bottom + oy, True)
    # Only the chunks in view: from the one at the upper edge of either pane until both sides are below.
    first = min(bisect_right(starts, pane.line(pane.scroll)) for starts, pane in zip(path.starts, panes)) - 1
    for at in range(max(first, 0), len(path.chunks)):
        kind, i, j, p, q = path.chunks[at]
        a, b = old.screen(i), new.screen(p)
        if a > bottom and b > bottom:
            break
        if kind != "equal":
            dl.add_quad_filled(left + ox, a + oy, right + ox, b + oy,
                               right + ox, new.screen(q) + oy, left + ox, old.screen(j) + oy, INK[kind])
    if reading.tied:
        dl.add_line(left + ox, level + oy, right + ox, level + oy, (.8, .9, 1., .4), 1.)
    dl.pop_clip_rect()
    pressed, _ = draw_button(f"\uf0c1" if reading.tied else f"\uf127", name="knot",
                             left=(left + right - KNOT) / 2, top=level - 11, width=KNOT, height=22)
    if pressed:
        reading.tied = not reading.tied


@gui
def sides(input_value, split: list):
    with columns(("before", "after"), sizes=split or None, padding=GAP) as panes:
        with panes.cell("before"):
            draw_editor(before, name="Before")
        with panes.cell("after"):
            draw_editor(after, name="After")
        split[:] = panes.sizes()


reading = Reading()


@os_window(name="Reading together", app_id="meltygui-reading-together", width=1120, height=720, use_cache=False)
def demo(cache=None):
    sides(None)
    together(cache, reading, before, after)
