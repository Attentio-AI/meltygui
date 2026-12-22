"""Two revisions on shared rows. Equal lines stay level: empty rows stand in where one side has no counterpart.

    .venv/bin/python examples/aligned_rows.py

Scroll, edit, select or jump in either pane and the other follows. Both buffers are disposable.
The diff runs once per version (`changes`), the levelling once per version and fold state (`level`),
and each frame only projects the changes in sight (`ribbons`). The empty rows themselves are
`meltygui.editor.rows.Spaced`. "Fold long runs" collapses what one side has far more of, so a
long insertion takes one row in both panes until its chip is clicked.
"""
from bisect import bisect_left, bisect_right
from difflib import SequenceMatcher
from functools import lru_cache

from meltygui import Source, columns, gui, imgui, os_window
from meltygui.editor.rows import Spaced
from meltygui.rust import draw_editor
from scroll_sample import revisions

old_text, new_text = revisions()
before, after = Source(old_text, "before.py"), Source(new_text, "after.py")
INK = {"insert": (.04, .72, .33), "delete": (1., .12, .08), "replace": (.09, .57, 1.)}
LABEL = 3       # empty rows in sight before a run of them says what it stands for
MARGIN = 3      # rows kept above a change that was jumped to
FOLD = 8        # rows one side of a change may run past the other before "Fold long runs" collapses the rest


class Link:
    """What two panes share: the versions and folds last levelled (`key`) and where each pane
    stood at the end of the last frame (`kept`, see `place`)."""
    key = None
    kept = (None, None)


link = Link()


@lru_cache(maxsize=1)
def changes(a, av, b, bv):
    """The diff, once per pair of versions: the changed runs (kind, i, j, p, q) and each of their columns."""
    codes = SequenceMatcher(None, a.rows(0, a.lines), b.rows(0, b.lines)).get_opcodes()
    found = [code for code in codes if code[0] != "equal"]
    return found, tuple(zip(*found)) or ((),) * 5


@lru_cache(maxsize=1)
def surplus(a, av, b, bv):
    """Fold ranges (head, last) for each side, the same lists until a text changes: the lines of a
    change that run more than FOLD rows past the other side's."""
    sides = ([], [])
    for _, i, j, p, q in changes(a, av, b, bv)[0]:
        for ranges, first, last, other in ((sides[0], i, j, q - p), (sides[1], p, q, j - i)):
            if last - first - other > FOLD:
                ranges.append((first + max(other, 1) - 1, last - 1))
    return sides


def pair(cache, old, new):
    """The (node, session) of the editor on each source, once both have run."""
    panes = {ed.source: (node, ed) for node, ed in cache.editors.items()}
    if old in panes and new in panes and all(panes[source][1].pane is not None for source in (old, new)):
        return panes[old], panes[new]


def versions(sides):
    """What `changes` and `surplus` are computed for: each side's text and its version."""
    return [part for _, ed in sides for part in (ed.doc, ed.doc.version)]


def place(cache, node, ed):
    """Where a pane stands: its scroll offset, the line that keeps its place when the rows are
    levelled anew, and the pane's offset from that line's row. The line is the caret's when the
    pane has the keyboard and the caret is in sight, else the top one."""
    top = ed.pane.scroll_offset[1]
    line, caret = ed.rows.line(int(top // ed.lh)), ed.doc.line_of(ed.doc.caret)
    if ed.focused and top <= ed.rows.row(caret) * ed.lh < top + cache.window_rect(node)[3]:
        line = caret
    return top, line, top - ed.rows.row(line) * ed.lh


def scroll(cache, node, ed, top):
    """Scroll a pane from outside its view. Its pixels move now and it runs in the next frame.
    Past the rows it has declared (a far jump) it runs in this frame, so nothing shows empty."""
    ed.pane.scroll_offset = (0., top)
    first, last = (int(edge // ed.lh) for edge in (top, top + cache.window_rect(node)[3]))
    (cache.wake_next if ed.held[0] <= first and last <= ed.held[1] else cache.wake)(node)


def anchors(a, b, found, columns):
    """Pairs of lines that must share a row: where the texts meet again after each change, the
    line after each collapsed fold that both sides have, and their ends."""
    _, starts, ends, begins, stops = columns
    pairs = {(j, q) for _, _, j, _, q in found} | {(a.doc.lines, b.doc.lines)}
    for ed, firsts, lasts, mine in ((a, starts, ends, 0), (b, begins, stops, 1)):
        for _, last in ed.rows.closed(0) + ed.rows.closed(1):
            line = last + 1
            at = bisect_right(lasts, line)      # the changes that end at or above it
            if at == len(found) or line < firsts[at]:
                drift = stops[at - 1] - ends[at - 1] if at else 0
                pairs.add((line - drift * mine, line + drift * (1 - mine)))
    return sorted(pairs)


def level(texts, pairs):
    """Spacers for each side, (text row, empty rows above it), that put every pair of lines on one row."""
    spacers, added = ([], []), [0, 0]
    for pair in pairs:
        rows = [text.before(line) for text, line in zip(texts, pair)]
        gap = rows[0] + added[0] - rows[1] - added[1]
        if gap:
            behind = gap > 0        # the second side when the first is further down
            spacers[behind].append((rows[behind], abs(gap)))
            added[behind] += abs(gap)
    return spacers


def share(cache, old, new, link, shared=True):
    """Call after the two editors each frame. Levels their rows once per version and fold state and
    keeps both on one scroll offset. Returns their (node, session) pairs once both have run."""
    sides = pair(cache, old, new)
    if sides is None:
        return None
    for _, ed in sides:
        if not isinstance(ed.rows, Spaced):
            ed.rows = Spaced(ed.rows)       # (a session that starts over on its text has plain rows again)
    (_, a), (_, b) = sides
    texts = (a.rows.text, b.rows.text)
    # (`stamp` rises with every scope fold. Caller folds have none: their collapsed ranges are part of the key.)
    key = (shared, a.doc.version, b.doc.version, *((text.count, text.stamp, *text.closed(1)) for text in texts))
    fresh = key != link.key
    # The panes that scrolled in their own run since the last frame: the wheel, the caret, a jump.
    scrolled = [ed for (_, ed), kept in zip(sides, link.kept) if not kept or kept[0] != ed.pane.scroll_offset[1]]
    if fresh:
        link.key = key
        pairs = anchors(a, b, *changes(*versions(sides))) if shared else ()
        for (node, ed), spacers, kept in zip(sides, level(texts, pairs), link.kept):
            # A line keeps its place: the one the last frame left, unless the pane scrolled since.
            _, line, past = place(cache, node, ed) if ed in scrolled else kept
            ed.rows.space(spacers)
            if kept:
                # (A pane levelled for the first time stays where it opened: at the top, or where it was saved.)
                ed.pane.scroll_offset = (0., max(ed.rows.row(line) * ed.lh + past, 0.))
            ed.touch()
            cache.wake_next(node)
    # A pane that scrolled leads the other. After a fresh levelling one always leads. Of two, the one with the keyboard.
    leads = scrolled or ([a, b] if fresh else [])
    if shared and leads:
        top = next((ed for ed in leads if ed.focused), leads[0]).pane.scroll_offset[1]
        for node, ed in sides:
            if ed.pane.scroll_offset[1] != top:
                scroll(cache, node, ed, top)
    link.kept = [place(cache, node, ed) for node, ed in sides]
    return sides


def jump(cache, sides, step):
    """Scroll both panes to the next (`step` 1) or the previous (-1) change from the top of the first."""
    (_, a), _ = sides
    found, _ = changes(*versions(sides))
    tops = [a.rows.before(first) for _, first, *_ in found]
    here = a.pane.scroll_offset[1] // a.lh + MARGIN
    at = bisect_right(tops, here) if step > 0 else bisect_left(tops, here) - 1
    if 0 <= at < len(found):
        for (node, ed), line in zip(sides, found[at][1::2]):
            scroll(cache, node, ed, max(ed.rows.before(line) - MARGIN, 0) * ed.lh)


def ribbons(cache, sides, names):
    """Tint each change in sight in both panes and join the two across the gap."""
    (left, a), (right, b) = sides
    found, (_, starts, ends, begins, stops) = changes(*versions(sides))
    x, y, w, h = cache.window_rect(left)
    u, v, s, k = cache.window_rect(right)
    ox, oy = cache.origin
    top, bottom = oy + max(y, v), oy + min(y + h, v + k)
    dl = imgui.get_window_draw_list()
    dl.push_clip_rect(ox + x, top, ox + u + s, bottom, True)

    def sight(ed, tall, firsts, lasts):
        """The changes between this pane's first and last line in sight, as indices of `found`."""
        scroll = ed.pane.scroll_offset[1]
        first, last = (ed.rows.line(int(edge // ed.lh)) for edge in (scroll, scroll + tall))
        return bisect_left(lasts, first), bisect_right(firsts, last)

    def edges(ed, corner, first, last):
        """Window y of a changed run: its top, where its empty rows start, and its bottom."""
        scroll = ed.pane.scroll_offset[1]
        return [oy + corner + row * ed.lh - scroll
                for row in (ed.rows.before(first), ed.rows.before(last), ed.rows.before(last, True))]

    (low, high), (first, last) = sight(a, h, starts, ends), sight(b, k, begins, stops)
    for kind, i, j, p, q in found[min(low, first):max(high, last)]:
        ink = INK[kind]
        runs = ((a, ox + x, w, edges(a, y, i, j), names[1]), (b, ox + u, s, edges(b, v, p, q), names[0]))
        for ed, near, wide, (y0, empty, y1), other in runs:
            dl.add_rect_filled(near, y0, near + wide, y1, (*ink, .05))
            shown = min(y1, bottom) - max(empty, top)
            if shown >= LABEL * ed.lh:
                # A tall run of empty rows names what it stands for, wherever it is in sight.
                text = f"{round((y1 - empty) / ed.lh)} lines only in {other}"
                dl.add_text(near + (wide + ed.gutter - imgui.calc_text_size(text).x) / 2,
                            max(empty, top) + (shown - ed.lh) / 2, (*ink, 1.), text)
        (y0, _, y1), (v0, _, v1) = runs[0][3], runs[1][3]
        dl.add_quad_filled(ox + x + w, y0, ox + u, v0, ox + u, v1, ox + x + w, y1, (*ink, .55))
    dl.pop_clip_rect()


@gui
def compare(input_value, split: list, hidden=(None, None)):
    with columns(("before", "after"), sizes=split or None, padding=42) as panes:
        with panes.cell("before"):
            draw_editor(before, name="Before", folds=hidden[0])
        with panes.cell("after"):
            draw_editor(after, name="After", folds=hidden[1])
        split[:] = panes.sizes()


@os_window(name="Aligned rows", app_id="meltygui-aligned-rows", width=1120, height=640, use_cache=False)
def demo(shared=True, fold=False, cache=None, draw_state=None):
    changed, shared = imgui.checkbox("Shared rows", shared)
    if changed:
        draw_state.shared = shared
    imgui.same_line()
    changed, fold = imgui.checkbox("Fold long runs", fold)
    if changed:
        draw_state.fold = fold
    imgui.same_line()
    back = imgui.button("Previous change")
    imgui.same_line()
    forth = imgui.button("Next change")
    sides = pair(cache, before, after)
    compare(None, hidden=surplus(*versions(sides)) if fold and sides else (None, None))
    sides = share(cache, before, after, link, shared)
    if sides:
        if back or forth:
            jump(cache, sides, forth - back)
        ribbons(cache, sides, ("Before", "After"))
