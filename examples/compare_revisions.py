"""Two revisions of a text in two editors, and a third view between them that relates the two.

    .venv/bin/python examples/compare_revisions.py

The app is the last ten lines: two `draw_editor` calls and `changes(old, new)` between them. Nothing
is passed from the editors to the third view. It is given the same two sources and asks where each is
drawn (`shown`): the answer is the running editors, their boxes and the lines on their rows.

Try: turn the wheel anywhere, over either editor or the strip between them. It moves through the
comparison, with the two texts level at the faint line across the strip: through lines only one text
has, the other waits. A change longer than the window says how many of its rows are above and below.
The band down the middle of the strip is a map of the whole comparison, old text left and new right,
with a frame around the part in sight: press or drag on it to go there. Click a ribbon to bring that
change to the level line, or the strip above or below the line for the previous or next change.
Type in either editor: both are real, and the ribbons, the washes and the map follow.

The two files are disposable copies (their folder is printed at launch).
"""
import shutil
import tempfile
from bisect import bisect_right
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

from meltygui import Source, columns, gui, imgui, os_window, shown
from meltygui.editor.marks import Mark, Marks
from meltygui.rust import draw_editor

GONE, CAME = (.58, .24, .25), (.23, .52, .32)   # washes: what the old text lost and the new one gained
LOST, WON = (1., .36, .38), (.30, .92, .52)     # the same two as lines and numbers (above white is fine)
WASH = .16          # how strong a ribbon is: the editor's own line wash (`paint_band`), so the two read as one
LEVEL = .4          # how far down the views the two texts are kept level, as a share of the height
STEP = 40.          # pixels through the comparison for one wheel step, as a scroll view moves for one
GRID = 64           # the comparison's place is kept to this many parts of a pixel
STRIPS = 28         # pieces a ribbon's curve is drawn in
SPINE = 5.          # half the width of the map of the whole comparison, down the middle of the strip
GRIP = 12.          # how far from the middle a press still takes the map
ALIKE = .5          # two lines at least this alike have their differing words washed
READER = ThreadPoolExecutor(1)


def compare(old, new):
    """What differs between two texts: [(kind, old first, old end, new first, new end)] over all their lines,
    and for each text the marks on its changed lines."""
    old, new = old.split('\n'), new.split('\n')
    ops, marks = [], ([], [])
    found = SequenceMatcher(None, old, new, autojunk=False).get_opcodes()
    for at, (kind, a0, a1, b0, b1) in enumerate(found):
        # Blank lines that two changes happen to share are no landmark: the three are one change.
        weak = kind == 'equal' and 0 < at < len(found) - 1 and not ''.join(old[a0:a1]).strip()
        if ops and ops[-1][0] != 'equal' and (weak or kind != 'equal'):
            ops[-1] = ('replace', ops[-1][1], a1, ops[-1][3], b1)
        else:
            ops.append((kind, a0, a1, b0, b1))
    for kind, a0, a1, b0, b1 in ops:
        if kind == 'equal':
            continue
        words = [[], []]
        for a, b in zip(range(a0, a1), range(b0, b1)):
            pair = SequenceMatcher(None, old[a], new[b])
            if pair.ratio() >= ALIKE:
                for part, i0, i1, j0, j1 in pair.get_opcodes():
                    if part != 'equal':
                        words[0] += [(a, Mark('wash', i0, i1, GONE))] * (i1 > i0)
                        words[1] += [(b, Mark('wash', j0, j1, CAME))] * (j1 > j0)
        for side, (first, end, color) in enumerate(((a0, a1, GONE), (b0, b1, CAME))):
            marks[side].extend(sorted([(line, Mark('band', color=color)) for line in range(first, end)] + words[side],
                                      key=lambda mark: (mark[0], mark[1].low)))
    return ops, marks


class Link:
    """What the view keeps between runs: the changes as last read and how far through them the views are."""

    def __init__(self):
        self.ops, self.marks, self.read = [], ([], []), None    # the changes, each side's marks, the texts' versions they are of
        self.reading = self.asked = self.dressed = self.shape = self.spans = None
        self.edited = ()                                     # which texts moved on between the last two readings
        self.at, self.lead, self.t = [None, None], 0, 0.     # where each text was, which one led last, how far through

    def follow(self, texts, wake):
        """Read the changes again when a text moved on, off this thread. True in the run they arrive in."""
        versions = [(text.head, getattr(text, 'loaded', True)) for text in texts]
        fresh = self.reading is not None and self.reading.done()
        if fresh:
            self.edited = [at for at in (0, 1) if self.read is None or self.read[at] != self.asked[at]]
            (self.ops, self.marks), self.read, self.reading = self.reading.result(), self.asked, None
        if self.reading is None and versions != self.read:
            self.asked, self.reading = versions, READER.submit(compare, *(text.text for text in texts))
            self.reading.add_done_callback(lambda _: wake())
        return fresh


def edge(pane, line):
    """The pixel in an editor's text where line `line` (from 0) starts: the end of the text past its last line."""
    row = pane.row(line + 1)
    return (pane.rows if row is None else row) * pane.line_height


def lay(ops, panes):
    """Each change and each stretch between two as (t, tops, heights, kind) in pixels of both texts. `t` is how far
    through the comparison it starts: a change is as long as its longer side, so the shorter one waits while it passes."""
    spans, t = [], 0.
    for kind, a0, a1, b0, b1 in ops or [('equal', 0, 1 << 30, 0, 1 << 30)]:
        tops = edge(panes[0], a0), edge(panes[1], b0)
        tall = edge(panes[0], a1) - tops[0], edge(panes[1], b1) - tops[1]
        spans.append((t, tops, tall, kind))
        t += max(tall)
    return spans


def index(spans, side, y):
    """Which span pixel `y` of one text is in."""
    return max(bisect_right(spans, y, key=lambda span: span[1][side]) - 1, 0)


def through(spans, side, y):
    """How far through the comparison pixel `y` of one text is."""
    t, tops, tall, _ = spans[index(spans, side, y)]
    return t + (y - tops[side]) * max(tall) / tall[side] if tall[side] else t


def where(spans, t):
    """The pixel of each text `t` far through the comparison."""
    start, tops, tall, _ = spans[max(bisect_right(spans, t, key=lambda span: span[0]) - 1, 0)]
    part = (t - start) / max(tall) if max(tall) else 0.
    return [tops[side] + part * tall[side] for side in (0, 1)]


def ribbon(dl, width, tops, ends, kind, near):
    """One change across the strip: from its lines on the left to its lines on the right. `near`: it is the
    one at the level line, drawn with brighter edges."""
    colors = (CAME if kind == 'insert' else GONE), (GONE if kind == 'delete' else CAME)
    ease = [(part / STRIPS) ** 2 * (3 - 2 * part / STRIPS) for part in range(STRIPS + 1)]
    upper, lower = ([(width * part / STRIPS, pair[0] + (pair[1] - pair[0]) * ease[part]) for part in range(STRIPS + 1)]
                    for pair in (tops, ends))
    smooth, dl.flags = dl.flags, dl.flags & ~imgui.DRAW_LIST_ANTI_ALIASED_FILL     # (the strips would show their joints)
    for part in range(STRIPS):
        mix = (part + .5) / STRIPS
        color = (*(a + (b - a) * mix for a, b in zip(*colors)), WASH)
        dl.add_quad_filled(*upper[part], *upper[part + 1], *lower[part + 1], *lower[part], color)
    dl.flags = smooth
    for curve in (upper, lower):
        dl.add_polyline(curve, (*(WON if kind != 'delete' else LOST), 1. if near else .45), 0, 1.5 if near else 1.)


def more(dl, x, y, rows, color, up, right):
    """How many rows of a change are past the edge of the views: a small arrow and the number, from `x` on or up to it."""
    x -= right * (11 + imgui.calc_text_size(str(rows)).x)
    base, point = (y + 11, y + 3) if up else (y + 3, y + 11)
    dl.add_triangle_filled(x, base, x + 8, base, x + 4, point, (*color, 1.))
    dl.add_text(x + 11, y, (*color, 1.), str(rows))


@gui(listen=())
def chart(input_value, width=0., height=0.):
    """The map: the whole comparison top to bottom, with what the old text (left) and the new one (right) have of
    every change. Its value is the spans: it is drawn again when they are others, not when the texts scroll."""
    dl, mid = imgui.get_window_draw_list(), width / 2
    scale = height / max(input_value[-1][0] + max(input_value[-1][2]), 1.)
    dl.add_rect_filled(0, 0, width, height, (0., 0., 0., .85))
    for t, _, tall, kind in input_value:
        for x, long, color in ((mid - SPINE, tall[0], LOST), (mid + 1, tall[1], WON)):
            if kind != 'equal' and long:
                dl.add_rect_filled(x, t * scale, x + SPINE - 1, max((t + long) * scale, t * scale + 2), (*color, .9))


@gui(no_save=('link',))
def changes(input_value, other, link: Link, width=0., height=0., event=None, cache=None):
    """What changed between the texts of two editors, drawn between them, and the two kept level."""
    wheel, clicked, held = event.mouse_wheel(), event.left_mouse_clicked(), event.left_mouse_down() or event.left_mouse_drag()
    sides = [view for value in (input_value, other) for view in shown(value, draw_editor)[:1]]
    wheel += sum(side.wheel for side in sides)             # wherever it turned: over this strip or over an editor
    panes = [side.state.pane for side in sides]
    if len(panes) < 2 or None in panes:
        return
    node = cache.current
    fresh = link.follow([getattr(value, 'file', value) for value in (input_value, other)], lambda: cache.wake(node))
    if link.dressed != [link.ops, *panes]:
        # Each editor wears its side of the changes: its own marks from here on, which follow its edits.
        link.dressed = [link.ops, *panes]
        for pane, marks, (version, _) in zip(panes, link.marks, link.read or ((None, None),) * 2):
            pane.put('changes', Marks(marks, version))
    shape = [link.ops, *((pane.rows, pane.line_height) for pane in panes)]
    if shape != link.shape:
        link.shape, link.spans = shape, lay(link.ops, panes)     # (pixels of the texts: a scroll leaves them alone)
    spans, level, mid = link.spans, LEVEL * height, width / 2
    total = spans[-1][0] + max(spans[-1][2])
    scrolls, offsets = [pane.scroll[1] for pane in panes], [side.top for side in sides]

    def sight():
        """The changes in sight as (span, tops, ends) in this view's pixels."""
        shift = [offset - pane.scroll[1] for offset, pane in zip(offsets, panes)]
        first = min(index(spans, at, -shift[at]) for at in (0, 1))
        last = max(index(spans, at, height - shift[at]) for at in (0, 1)) + 1
        return [(span, tops, [tops[0] + span[2][0], tops[1] + span[2][1]]) for span in spans[first:last] if span[3] != 'equal'
                for tops in [[span[1][0] + shift[0], span[1][1] + shift[1]]]]

    # --- where the comparison goes. The wheel moves through it as far as it turns, wherever it turns: over this strip
    # or over an editor, which this view is run ahead of, so both texts are put where the comparison is before either
    # draws (the one the wheel scrolled waits through lines only the other has). A press on the map or a ribbon goes
    # there. Whatever else moved an editor (keys, a search, an edit) leads the other text to it.
    moved = [at for at in (0, 1) if scrolls[at] != link.at[at]]
    if len(moved) == 1:
        link.lead = moved[0]
    elif fresh and len(link.edited) == 1:
        link.lead = link.edited[0]         # the text that was edited keeps its place
    elif link.read and (moved or fresh):
        # Both at once, as at launch: the one further back is inside lines the other does not have.
        link.lead = min((0, 1), key=lambda at: through(spans, at, scrolls[at] + level))
    target = None
    if wheel:
        target = link.t - wheel * STEP
    elif (held or clicked) and abs(event.start_x - mid) <= GRIP:
        target = event.y / height * total
    elif clicked:
        part = event.x / width
        ease = part * part * (3 - 2 * part)
        hit = [span[0] for span, tops, ends in sight()
               if tops[0] + (tops[1] - tops[0]) * ease <= event.y <= ends[0] + (ends[1] - ends[0]) * ease
               and not span[0] <= link.t <= span[0] + max(span[2])]      # (the one at the line already: on to the next)
        starts = [span[0] for span in spans if span[3] != 'equal']
        target = (hit[0] if hit else
                  next((t for t in starts if t > link.t + 1), link.t) if event.y > level else
                  next((t for t in reversed(starts) if t < link.t - 1), link.t))
    if target is not None:
        # (Kept on a grid a float holds exactly: steps of a fraction of a pixel there and back end where they began.)
        link.t = round(min(max(target, level), max(total - height + level, level)) * GRID) / GRID
        for pane, y in zip(panes, where(spans, link.t)):
            pane.scroll_to(y - level)
    elif link.read and (moved or fresh):
        link.t = through(spans, link.lead, scrolls[link.lead] + level)
        panes[1 - link.lead].scroll_to(where(spans, link.t)[1 - link.lead] - level)
    link.at = [pane.scroll[1] for pane in panes]
    # --- the picture: the level line, a ribbon for each change in sight and what is out of sight of a long one.
    dl, lh = imgui.get_window_draw_list(), panes[0].line_height
    dl.add_line(0, level, width, level, (1., 1., 1., .12))
    for span, tops, ends in sight():
        ribbon(dl, width, tops, ends, span[3], tops[0] <= level <= ends[0] or tops[1] <= level <= ends[1])
        for at, (x, color) in enumerate(((4, LOST), (width - 4, WON))):
            if tops[at] < -lh and ends[at] > 0:
                more(dl, x, 4, round(-tops[at] / lh), color, True, at)
            if ends[at] > height + lh and tops[at] < height:
                more(dl, x, height - 18, round((ends[at] - height) / lh), color, False, at)
    chart(spans, left=mid - SPINE - 3, top=0., width=SPINE * 2 + 6, height=height)
    scale = height / max(total, 1.)
    dl.add_rect(mid - SPINE - 3, (link.t - level) * scale, mid + SPINE + 3, (link.t - level + height) * scale, (1., 1., 1., .8), 2.)


SAMPLE = Path(__file__).with_name('compare_revisions_sample')
HERE = Path(tempfile.mkdtemp(prefix='melty-revisions-'))
old, new = (Source(Path(shutil.copy(SAMPLE / name, HERE))) for name in ('before.py', 'after.py'))
print(f'The two revisions: {HERE}')


@os_window(name='Two revisions', app_id='meltygui-compare-revisions', width=1500, height=900)
def revisions():
    with columns(('old', 'changes', 'new'), fixed=(None, 92, None), padding=0) as panes:
        with panes.cell('old'):
            draw_editor(old)
        with panes.cell('changes'):
            changes(old, new)
        with panes.cell('new'):
            draw_editor(new)
