"""Scroll either revision and the other follows the changes near it. The chip over the gap sets the pace.

Even gives each wheel step to the pane with further to go, Lead moves the pane under the wheel, Apart frees both.
Both buffers are disposable."""
from bisect import bisect_right
from difflib import SequenceMatcher
from functools import lru_cache

from meltygui import Source, columns, gui, imgui, os_window
from meltygui.rust import draw_button, draw_editor
from scroll_sample import revisions

REACH = 3       # viewports of shared rows read each way from the leading pane's middle
BAND = 1 / 3    # the part of the viewport, around its middle, a change crosses while it joins in Even: Lead uses 1
INK = {"insert": (.04, .72, .33, .55), "delete": (1., .12, .08, .52), "replace": (.09, .57, 1., .59)}
before, after = (Source(text, "camera.py") for text in revisions())


class Link:
    active = True       # the panes scroll together
    even = True         # a wheel step goes to the pane with further to go, so neither outruns the wheel
    lead = 0            # the side that moved last: 0 before, 1 after
    seen = None         # what the last frame left, to tell who moved


@lru_cache(maxsize=1)
def changes(a, a_version, b, b_version):
    """Once per text version: the diff, and its cuts as (own line, other line) for each side."""
    opcodes = SequenceMatcher(None, a.rows(0, a.lines), b.rows(0, b.lines)).get_opcodes()
    cuts = [(i, p) for _, i, _, p, _ in opcodes] + [(a.lines, b.lines)]
    return opcodes, (cuts, [(p, i) for i, p in cuts])


def edge(ed, line):
    """Content y of a line's top, folds included."""
    return ed.rows.before(line) * ed.lh


def under(ed, cuts, y):
    """Index of the diff block at content y of the side these cuts are for."""
    line = ed.rows.line(min(max(int(y // ed.lh), 0), ed.rows.count - 1))
    return min(bisect_right(cuts, (line, float("inf"))) - 1, len(cuts) - 2)


def reach(ed, height):
    """The furthest a pane scrolls."""
    return max(ed.rows.count * ed.lh - height, 0.)


def follow(lead, other, cuts, height, band=None):
    """The scroll of `other` that matches `lead`, from the cuts near the leading pane's middle.

    Both scrolls are x plus the unshared rows above, where x counts only the rows both texts show.
    A change joins in while it crosses a band of the viewport, so both panes stay on one curve whichever leads."""
    top = lead.pane.scroll_offset[1]
    middle = top + height / 2
    first = last = under(lead, cuts, middle)
    spots = {}

    def place(pair):
        """Content y of a line pair on both sides."""
        if pair not in spots:
            spots[pair] = edge(lead, pair[0]), edge(other, pair[1])
        return spots[pair]

    def shared(low, high):
        return min(high[0] - low[0], high[1] - low[1])

    def level(start, end):
        """The points of one block from its start. As many lines on both sides but another height
        means a fold: the block is halved until each part is level."""
        low, high, lines = place(start), place(end), end[0] - start[0]
        if lines != end[1] - start[1] or lines < 2 or high[0] - low[0] == high[1] - low[1]:
            return [low]
        half = start[0] + lines // 2, start[1] + lines // 2
        return level(start, half) + level(half, end)

    def run(index):
        return level(cuts[index], cuts[index + 1]) + [place(cuts[index + 1])]

    def rows(points):
        return sum(shared(low, high) for low, high in zip(points, points[1:]))

    # Read outwards from the block under the middle until REACH viewports of shared rows lie each way.
    points, room = run(first), REACH * height
    above = sum(min(shared(low, high), max(middle - low[0], 0.)) for low, high in zip(points, points[1:]))
    below = sum(min(shared(low, high), max(high[0] - middle, 0.)) for low, high in zip(points, points[1:]))
    while first > 0 and above < room:
        first -= 1
        more = run(first)
        above += rows(more)
        points = more[:-1] + points
    while last < len(cuts) - 2 and below < room:
        last += 1
        more = run(last)
        below += rows(more)
        points = points[:-1] + more
    # Each change is a block: where it sits in x and the rows only one side shows.
    x, blocks = 0., []
    low = 0. if first == 0 else float("-inf")
    for start, end in zip(points, points[1:]):
        both = shared(start, end)
        own, its = end[0] - start[0] - both, end[1] - start[1] - both
        if own or its:
            blocks.append((x + both / 2, own, its))
        x += both
    high = x - height if last == len(cuts) - 2 else float("inf")
    limit = int(reach(other, height))
    if high - low < 1.:
        # Under a viewport of shared rows there is no x to ramp over: the panes go from end to end together.
        return float(min(round(top * limit / max(reach(lead, height), 1.)), limit))
    # It joins while x crosses [start, start + span]: its way through the band, kept inside the document's ends.
    ramps, span = [], (band or BAND) * height
    for at, own, its in blocks:
        start = max(min(at - (height + span) / 2, high - span), low)
        ramps.append((start, max(min(span, high - start), 1.), own, its))
    # Walk the leading side's ramps up to its scroll: that is x.
    events = sorted([(start, own / span) for start, span, own, _ in ramps if own]
                    + [(start + span, -own / span) for start, span, own, _ in ramps if own])
    x, slope = events[0][0] if events else 0., 1.
    scroll = points[0][0] + x
    for at, change in events:
        if scroll + (at - x) * slope >= top:
            break
        scroll += (at - x) * slope
        x, slope = at, slope + change
    x += (top - scroll) / slope
    its = points[0][1] + x + sum(its * min(max((x - start) / span, 0.), 1.) for start, span, _, its in ramps)
    return float(min(max(round(its), 0), limit))


def panes(cache, old, new):
    """(node, editor, rect) for both sides, once both editors have run."""
    found = {ed.source: (node, ed, cache.window_rect(node)) for node, ed in cache.editors.items() if ed.pane is not None}
    return (found[old], found[new]) if old in found and new in found else ()


def scroll(cache, side, y):
    """Move a pane, no further than its own editor would. It runs once more to declare the rows now in sight."""
    node, ed, rect = side
    y = float(min(max(y, 0.), int(reach(ed, rect[3]))))
    if y != ed.pane.scroll_offset[1]:
        ed.pane.scroll_offset = (0., y)
        cache.wake(node)


def sync(cache):
    """Before the editors run: the pane that moved leads and the other is scrolled to match."""
    sides = panes(cache, before, after)
    if not sides:
        return
    _, eds, rects = zip(*sides)
    height = min(rect[3] for rect in rects)

    def marks():
        return ([(ed.pane.scroll_offset[1], ed.rows.stamp) for ed in eds], height, Link.active, Link.even,
                [ed.doc.version for ed in eds])

    now, seen = marks(), Link.seen
    wheel = -40. * imgui.get_io().mouse_wheel       # the step the wheel asked for, before a pane's end cut it short
    # (In Even a wheel over a pane already at its end still counts: the other may have a little left.)
    if now == seen and not (wheel and Link.even):
        return
    moved = [side for side in (0, 1) if not seen or (now[0][side], now[4][side]) != (seen[0][side], seen[4][side])]
    if moved and Link.lead not in moved:
        Link.lead = moved[0]
    # Typing alone moves nothing: the other pane realigns with the next scroll, fold or resize.
    if Link.active and (not seen or now[:4] != seen[:4] or wheel):
        cuts = changes(eds[0].doc, eds[0].doc.version, eds[1].doc, eds[1].doc.version)[1]
        side, band = Link.lead, BAND if Link.even else 1.
        target = follow(eds[side], eds[1 - side], cuts[side], height, band)
        if Link.even and wheel and abs(target - now[0][1 - side][0]) > abs(wheel):
            # The other pane has further to go: it takes the wheel's step and this one follows it.
            side = 1 - side
            scroll(cache, sides[side], now[0][side][0] + wheel)
            target = follow(eds[side], eds[1 - side], cuts[side], height, band)
        scroll(cache, sides[1 - side], target)
    Link.seen = marks()


def ribbons(cache, old, new):
    """After the editors: a ribbon across the gap for each change in sight of either pane."""
    sides = panes(cache, old, new)
    if not sides:
        return
    (_, a, (x, y, w, h)), (_, b, (u, v, _, k)) = sides
    ox, oy = cache.origin
    left, right = x + w + ox, u + ox
    dl = imgui.get_window_draw_list()
    dl.push_clip_rect(left, oy + max(y, v), right, oy + min(y + h, v + k), True)
    opcodes, cuts = changes(a.doc, a.doc.version, b.doc, b.doc.version)

    def at(ed, top, index):
        return oy + top + edge(ed, index) - ed.pane.scroll_offset[1]

    sight = [under(ed, cuts[side], ed.pane.scroll_offset[1] + down)
             for side, (ed, tall) in enumerate(((a, h), (b, k))) for down in (0., tall)]
    for kind, i, j, p, q in opcodes[max(min(sight) - 1, 0):max(sight) + 2]:
        if kind != "equal":
            dl.add_quad_filled(left, at(a, y, i), right, at(b, v, p),
                               right, at(b, v, q), left, at(a, y, j), INK[kind])
    dl.pop_clip_rect()
    # The chip over the gap: Even paces both panes to the wheel, Lead moves the pane under it, Apart frees them.
    label = "Apart" if not Link.active else "Even" if Link.even else "Lead"
    pressed, _ = draw_button(label, name="link", left=(left + right) / 2 - ox - 36, top=max(min(y, v) - 34, 0.), width=72.)
    if pressed:
        Link.active, Link.even = label != "Lead", label != "Even"


@gui
def versions(input_value, split: list):
    with columns(("before", "after"), sizes=split or None, padding=42) as panes:
        with panes.cell("before"):
            draw_editor(before, name="Before")
        with panes.cell("after"):
            draw_editor(after, name="After")
        split[:] = panes.sizes()


if __name__ == "__main__":
    @os_window(name="Local anchors", app_id="meltygui-local-anchors", width=1120, height=720, use_cache=False)
    def demo(cache=None):
        sync(cache)
        versions(None)
        ribbons(cache, before, after)
