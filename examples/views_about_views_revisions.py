"""Two editors on two versions of one file, and a view about both that shows and follows the changes.

    .venv/bin/python examples/views_about_views_revisions.py

Wheel over either editor. `changes` reads where each stock editor has scrolled to and keeps one
place in the two texts laid side by side: where one side has lines the other lacks (72 inserted,
47 deleted) that side scrolls on and the other waits at the seam. Change sides halfway and wheel
back: both return the way they came. Type in either editor: the bands and ribbons follow the edit.

What `changes` uses: `shown(draw_editor, 'old')` for each editor's box, its `pane` part for the
scroll offset (read, and written to move it), its state's handle for the line height, and its
value, the Source, for the text. The diff and the place are its own.

Levers: `ANCHOR` (where in the height the two sides are level), the colours, `GAP`.
"""
from difflib import SequenceMatcher

from meltygui import Source, columns, gui, imgui, os_window, shown
from meltygui.rust import draw_editor

GAP = 72                        # px between the editors, where the ribbons run
# The share of the height at which the two sides are level. 0 is the top line: every line of both
# texts can be reached and the wheel always moves something. Lower down, the first rows of a text
# whose top differs cannot be scrolled to.
ANCHOR = 0.0
BAND, RIBBON = 0.07, 0.16       # how strong a change is over its lines, and across the gap
TINT = {'insert': (0.25, 0.80, 0.45), 'delete': (0.95, 0.32, 0.30), 'replace': (0.98, 0.72, 0.25)}


def points(name, n):
    return [f'{name}_{i+1:02} = {(i + 1) / (n + 1):.4f}' for i in range(n)]


def revisions():
    """The shared sample (.essential/transfer/revisions.py): two versions of one Python file."""
    head = ['"""Camera response"""', 'EXPOSURE = 1.0', 'GAMMA = 1.2', 'WHITE = 4.0', '']
    first = ['', 'def exposure(signal):', '    return signal * EXPOSURE', '', '']
    second = ['', 'def exposure(signal):', '    scaled = signal * EXPOSURE',
              '    return max(0, scaled) ** GAMMA', '', '']
    gate = ['SHADOW_END = 0.25', '']
    bridge = ['', 'def blend(a, b, f):', '    return a + f * (b - a)', '', 'MID_START = 0.3']
    common = bridge + points('mid', 34) + ['MID_END = 0.68', '']
    tail = ['', 'HIGHLIGHT_START = 0.7'] + points('highlight', 39) + [
        '', 'def finish(signal):', '    return min(WHITE, exposure(signal))', '', 'OUTPUT = finish(1.0)']
    old = head + first + points('shadow', 23) + gate + common + points('legacy', 47) + tail
    new = head + second + points('shadow', 23) + gate + points('toe', 72) + common + tail
    new[1] = 'EXPOSURE = 1.5'
    return '\n'.join(old) + '\n', '\n'.join(new) + '\n'


OLD, NEW = (Source(text, name) for text, name in zip(revisions(), ('old.py', 'new.py')))


# --- one place in two texts ------------------------------------------------------
def spans(ops):
    """[(first aligned row, rows, tag, i1, i2, j1, j2)]: the two texts side by side, each change as
    long as its longer side."""
    out, at = [], 0
    for tag, i1, i2, j1, j2 in ops:
        rows = max(i2 - i1, j2 - j1)
        out.append((at, rows, tag, i1, i2, j1, j2))
        at += rows
    return out


def project(laid, place):
    """(old row, new row) at aligned row `place`: a side without lines there waits at the seam."""
    for at, rows, _, i1, i2, j1, j2 in laid:
        if place <= at + rows or (at, rows) == laid[-1][:2]:
            into = min(max(place - at, 0.0), rows)
            return i1 + min(into, i2 - i1), j1 + min(into, j2 - j1)
    return 0.0, 0.0


def locate(laid, side, row, near):
    """The aligned row whose `side` (0 old, 1 new) is at `row`; of several (a seam), the nearest to `near`."""
    for at, rows, _, i1, i2, j1, j2 in laid:
        low, high = (i1, i2) if side == 0 else (j1, j2)
        if low <= row <= high:
            if row < high or high == low:
                found = at + (row - low)
                # At a seam every row of the other side's lines is this row: stay nearest to where we were.
                return min(max(near, found), at + rows) if high - low < rows and row == high else found
    return near


@gui(listen=(), through=True, no_save=('want', 'laid', 'stamp'))
def changes(view, a, b, place: float = -1.0, want=None, laid=None, stamp=None, draw_state=None, cache=None):
    """`place`: the aligned row at the anchor line of both editors. A pane found away from where it
    was left has been scrolled: the place moves by as much, and both panes are put where it says."""
    sides = [shown(view, a), shown(view, b)]
    panes = [side.parts.get('pane') for side in sides]
    handles = [side.state.state.pane if side and side.state.state is not None else None for side in sides]
    if not all(panes) or not all(handles):
        return
    line = handles[0].line_height
    versions = tuple(side.value.head for side in sides)
    edited = None
    if stamp != versions:
        # A text changed (or this is the first run): the diff again, and the place from the side that was edited.
        texts = [side.value.text.split('\n') for side in sides]
        laid = draw_state.laid = spans(SequenceMatcher(None, *texts, autojunk=False).get_opcodes())
        edited = next((at for at in (0, 1) if stamp and stamp[at] != versions[at]), None)
        draw_state.stamp = versions
    tall = panes[0].rect.height
    level = tall * ANCHOR
    total = laid[-1][0] + laid[-1][1]
    low, high = level / line, max(total - (tall - level) / line, level / line)
    scrolls = [pane.state.scroll_offset[1] for pane in panes]
    if place < 0.0 or edited is not None:
        side = edited or 0
        place = locate(laid, side, (scrolls[side] + level) / line, max(place, low))
    elif want is not None:
        moved = max(((scrolls[at] - want[at]) / line for at in (0, 1)), key=abs)
        place += moved
    place = draw_state.place = min(max(place, low), high)
    rows = project(laid, place)
    for at in (0, 1):
        reach = max(handles[at].rows * line - tall, 0.0)
        # Whole pixels, as the editor keeps its own scroll.
        target = float(round(min(max(rows[at] * line - level, 0.0), reach)))
        if target != scrolls[at]:
            state = panes[at].state
            state.scroll_offset = (state.scroll_offset[0], target)
            cache.invalidate(sides[at].value)       # its editor declares the rows now in sight
        scrolls[at] = target
    draw_state.want = scrolls
    # --- the changes, over both editors and across the gap ---
    ink = imgui.get_window_draw_list()
    boxes = [pane.rect for pane in panes]
    tops = [boxes[at].top - scrolls[at] for at in (0, 1)]
    for _, _, tag, i1, i2, j1, j2 in laid:
        if tag == 'equal':
            continue
        colour = TINT[tag]
        edges = []
        for at, (first, last) in enumerate(((i1, i2), (j1, j2))):
            box, top, bottom = boxes[at], tops[at] + first * line, tops[at] + last * line
            ink.push_clip_rect(box.left, box.top, box.right, box.bottom, True)
            if last > first:
                ink.add_rect_filled(box.left, top, box.right, bottom, (*colour, BAND))
            else:
                ink.add_rect_filled(box.left, top - 1.0, box.right, top + 1.0, (*colour, 0.8))      # the seam
            ink.pop_clip_rect()
            edges.append((top, max(bottom, top + 2.0)))
        left, right = boxes[0].right, boxes[1].left
        if max(edges[0][1], edges[1][1]) < boxes[0].top or min(edges[0][0], edges[1][0]) > boxes[0].bottom:
            continue
        ink.push_clip_rect(left, boxes[0].top, right, boxes[0].bottom, True)
        for step in range(12):
            t0, t1 = step / 12.0, (step + 1) / 12.0
            e0, e1 = t0 * t0 * (3.0 - 2.0 * t0), t1 * t1 * (3.0 - 2.0 * t1)
            x0, x1 = left + (right - left) * t0, left + (right - left) * t1
            ink.add_quad_filled(x0, edges[0][0] + (edges[1][0] - edges[0][0]) * e0, x1, edges[0][0] + (edges[1][0] - edges[0][0]) * e1,
                                x1, edges[0][1] + (edges[1][1] - edges[0][1]) * e1, x0, edges[0][1] + (edges[1][1] - edges[0][1]) * e0,
                                (*colour, RIBBON))
        ink.pop_clip_rect()


@os_window(name='Revisions', app_id='meltygui-views-about-views-revisions', width=1280, height=760)
def revise():
    with columns(('old', 'gap', 'new'), fixed=(None, GAP, None), padding=0) as panes:
        with panes.cell('old'):
            draw_editor(OLD, key='old')
        with panes.cell('new'):
            draw_editor(NEW, key='new')
    changes(draw_editor, 'old', 'new', left=0.0, top=0.0)
