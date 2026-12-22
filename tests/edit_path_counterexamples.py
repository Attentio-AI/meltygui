"""Tries to break examples/edit_path.py: random trials of its claims, then the smallest failures found.

    .venv/bin/python tests/edit_path_counterexamples.py
"""
import math
import random
import sys
import time
from bisect import bisect_right
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / 'examples'))
from edit_path import EditPath, Reading, advance, offsets, places   # noqa: E402

READINGS = {}


def read(path, panes, progress, wheel=0., prefer=0):
    """One frame of the reading kept for these panes, as the demo keeps one. (Written against a
    stateless read(); a first frame takes `progress` as the reading position so far.)"""
    kept = READINGS.get(id(panes[0]))
    if kept is None or kept[0] is not panes[0]:
        kept = READINGS[id(panes[0])] = panes[0], Reading()
        kept[1].progress, kept[1].path, kept[1].focuses = progress, path, [pane.focus for pane in panes]
    kept[1].frame(path, panes, wheel, prefer)
    return kept[1].progress
from scroll_sample import revisions   # noqa: E402

SEED = 7
SCALE = 1.      # Lever: multiplies the number of random trials.


class Pane:
    """Fixed line height and viewport. `folds` are hidden line ranges (first, stop), first >= 1. `clamps`
    keeps the scroll as draw_editor does (editor_view.py: int(min(target, reach)))."""

    def __init__(self, lines, lh=20., height=400., focus=None, folds=(), clamps=False):
        self.lines, self.lh, self.height, self.clamps = lines, lh, height, clamps
        self.focus = height / 2 if focus is None else focus
        self.scroll, self.asked = 0., 0
        self.fold(folds)

    def fold(self, folds):
        self.folds = sorted(folds)
        self.firsts, self.gone, total = [a for a, _ in self.folds], [], 0
        for a, b in self.folds:
            total += b - a
            self.gone.append(total)
        self.rows = self.lines - total
        self.row_heads = [a - (self.gone[i - 1] if i else 0) for i, (a, _) in enumerate(self.folds)]

    @property
    def reach(self):
        return max(self.rows * self.lh - self.height, 0.)

    def before(self, line):
        at = bisect_right(self.firsts, line) - 1
        if at < 0:
            return line
        a, b = self.folds[at]
        return line - self.gone[at] if line >= b else a - (self.gone[at - 1] if at else 0)

    def shown(self, row):
        at = bisect_right(self.row_heads, row)
        return row + (self.gone[at - 1] if at else 0)

    def hidden(self, line):
        at = bisect_right(self.firsts, line) - 1
        return at >= 0 and line < self.folds[at][1]

    def top(self, line):
        self.asked += 1
        whole = min(int(line), max(self.lines - 1, 0))
        above = self.before(whole)
        return (above + (line - whole) * (self.before(whole + 1) - above)) * self.lh

    def line(self, y):
        self.asked += 1
        if not self.rows:
            return 0.
        row = min(max(y / self.lh, 0.), self.rows)
        whole = min(int(row), self.rows - 1)
        return self.shown(whole) + row - whole

    def settle(self):
        if self.clamps:
            self.scroll = float(int(min(max(self.scroll, 0.), self.reach)))


def frame(path, panes, progress, wheel=0., prefer=0):
    """One frame of the demo. Returns the new progress and whether a pane was written."""
    for pane in panes:
        pane.settle()
    progress = read(path, panes, progress, wheel, prefer)
    wrote = False
    for pane, offset in zip(panes, offsets(path, panes, progress)):
        if pane.scroll != offset:
            pane.scroll, wrote = offset, True
    return progress, wrote


def at_focus(pane):
    return pane.line(pane.scroll + pane.focus)


def texts(rng, limit=40):
    """Two line lists. Shared lines are unique, or drawn from a few that repeat."""
    kind = rng.choice(('chunks', 'chunks', 'repeats', 'tiny', 'unequal', 'apart', 'small'))
    if kind == 'repeats':
        a = [rng.choice(('', '}', 'x', 'y')) for _ in range(rng.randrange(limit))]
        b = [line for line in a if rng.random() > .2]
        for _ in range(rng.randrange(6)):
            b.insert(rng.randint(0, len(b)), rng.choice(('', '}', 'z')))
        return a, b
    if kind == 'apart':
        return [f'a{i}' for i in range(rng.randrange(limit))], [f'b{i}' for i in range(rng.randrange(limit))]
    if kind == 'small':
        return [['a'], [], ['a', 'b']][rng.randrange(3)], [['a'], [], ['b']][rng.randrange(3)]
    a, b = [], []
    for at in range({'chunks': 7, 'tiny': limit, 'unequal': 3}[kind]):
        same = 1 if kind == 'tiny' else rng.randrange(12)
        shared = [f's{at}.{i}' for i in range(same)]
        left, right = {'chunks': (rng.choice((0, 0, 1, 9)), rng.choice((0, 0, 2, 25))),
                       'tiny': (rng.randrange(2), rng.randrange(2)),
                       'unequal': rng.choice(((3, 300), (300, 3), (0, 300)))}[kind]
        a += shared + [f'a{at}.{i}' for i in range(left)]
        b += shared + [f'b{at}.{i}' for i in range(right)]
    return a, b


def pane_for(rng, lines, whole=False):
    folds, at = [], 1
    if rng.random() < .4:
        while at < lines and len(folds) < 4:
            a = at + rng.randrange(10)
            b = a + rng.randint(1, 12)
            if b > lines:
                break
            folds.append((a, b))
            at = b + 1
    height = rng.choice((7., 60., 200., 401., 3000.)) if whole else rng.choice((7., 60., 200., 401.5, 333.7, 3000.))
    return Pane(lines, rng.choice((20., 17., 13., 24.) if whole else (20., 17.6, 13., 24.)), height,
                rng.choice((0., .5, .5, 1.)) * height, folds)


def scene(rng, whole=False):
    a, b = texts(rng)
    return EditPath(a, b), [pane_for(rng, len(a), whole), pane_for(rng, len(b), whole)]


# --- the claims, tried at random ---

def wheel_trials(rng, trials):
    """a, b, f: no pane moves further than the wheel, one moves exactly that far or both are at that end,
    and the way back is the way there, or within one wheel step of it."""
    failures = []
    for trial in range(trials):
        path, panes = scene(rng)
        progress, trail = rng.uniform(0, path.length), []
        way = rng.choice((-1, 1))
        for _ in range(12):
            wheel = rng.choice((.1, .37, 1., 3.3, 40., 40., 120., 5000.))
            was = places(path, panes, progress)
            there = advance(path, panes, progress, way * wheel)
            now = places(path, panes, there)
            most = max(abs(x - y) for x, y in zip(now, was))
            end = [pane.reach if way > 0 else 0. for pane in panes]
            finished = all(abs(x - y) < 1e-6 for x, y in zip(now, end))
            if most > wheel + 1e-2 or most < wheel - 1e-2 and not finished:
                failures.append(('a/f', trial, wheel, most))
            if any((y - x) * way < -1e-9 for x, y in zip(was, now)):
                failures.append(('backwards', trial, was, now))
            if finished:
                break
            trail.append((was, wheel))
            progress = there
        for was, wheel in reversed(trail):
            progress = advance(path, panes, progress, -way * wheel)
            miss = max(abs(x - y) for x, y in zip(places(path, panes, progress), was))
            if miss > .1:
                failures.append(('b not exact' if miss < wheel + .1 else 'b beyond a step', trial, wheel, miss))
                break
    return failures


def jump_trials(rng, trials):
    """c, d: after a jump and after a fold the leader stays, the other pane goes no further than it must,
    and the next frames change nothing."""
    failures = []
    for trial in range(trials):
        path, panes = scene(rng, whole=True)
        progress, _ = frame(path, panes, 0.)
        for _ in range(6):
            side = rng.randrange(2)
            pane = panes[side]
            pane.scroll = float(rng.randint(0, int(pane.reach)))
            asked = pane.scroll
            other = panes[1 - side].scroll
            progress, _ = frame(path, panes, progress, prefer=side)
            if pane.scroll != asked:
                failures.append(('d', trial, side, asked, pane.scroll))
            held = [p.scroll for p in panes]
            for _ in range(3):
                again, wrote = frame(path, panes, progress)
                if wrote or again != progress:
                    failures.append(('c', trial, held))
            # The other pane goes no further than it must: look for a better place by brute force.
            best = min((abs(there[1 - side] - other) for there in
                        (offsets(path, panes, path.length * k / 400) for k in range(401))
                        if there[side] == asked), default=math.inf)
            if abs(panes[1 - side].scroll - other) > best + 1:
                failures.append(('d other', trial, best, abs(panes[1 - side].scroll - other)))
            if pane.lines > 8:
                first = rng.randrange(1, pane.lines - 5)
                pane.fold([] if pane.folds else [(first, first + rng.randint(1, 5))])
                pane.scroll = asked = min(pane.scroll, float(int(pane.reach)))
                progress, _ = frame(path, panes, progress, prefer=side)
                if pane.scroll != asked or frame(path, panes, progress)[1]:
                    failures.append(('fold', trial, asked, pane.scroll))
    return failures


def sweep_trials(rng, trials):
    """e: wheeling from the top to the end shows every line of both texts that is not folded."""
    failures = []
    for trial in range(trials):
        path, panes = scene(rng)
        for pane in panes:
            pane.height = max(pane.height, 60.)
            pane.focus = min(pane.focus, pane.height)
        wheel = 30.
        progress, seen = 0., (set(), set())
        for _ in range(4000):
            for pane, lines in zip(panes, seen):
                if pane.rows:
                    first = math.ceil(pane.scroll / pane.lh - 1e-6)
                    last = min(int((pane.scroll + pane.height + 1) / pane.lh), pane.rows)     # (int(reach) hides under a pixel)
                    lines.update(pane.shown(row) for row in range(first, last))
            there, _ = frame(path, panes, progress, wheel)
            if there == path.length and progress == there:
                break
            progress = there
        for pane, lines in zip(panes, seen):
            missing = [line for line in range(pane.lines) if not pane.hidden(line) and line not in lines]
            if missing:
                failures.append(('e', trial, missing[:3], pane.lh, pane.height, pane.reach))
    return failures


def edit_trials(rng, trials):
    """c: after an edit the frames that follow change nothing. Counts how often the edited pane, the focused
    one, is scrolled by a line or more."""
    failures = []
    for trial in range(trials):
        sides = list(texts(rng))
        path = EditPath(*sides)
        panes = [Pane(len(text), height=rng.choice((60., 200.))) for text in sides]
        progress, _ = frame(path, panes, rng.uniform(0, path.length), wheel=.01)
        for _ in range(5):
            side = rng.randrange(2)
            text = list(sides[side])
            at, size = rng.randint(0, len(text)), rng.randrange(3)
            text[at:at + size] = [rng.choice(('', '}', f'n{rng.random()}')) for _ in range(rng.choice((0, 1, 1, 5, 40)))]
            sides[side], pane = text, panes[side]
            edited(side, panes, text)
            pane.scroll = was = min(pane.scroll, pane.reach)
            path = EditPath(*sides)
            progress, _ = frame(path, panes, progress, prefer=side)
            if abs(pane.scroll - was) >= pane.lh:
                failures.append(('edited pane scrolled', trial, was, pane.scroll))
            if frame(path, panes, progress)[1]:
                failures.append(('c', trial))
    return failures


def typing_trials(rng, trials):
    """The same on the sample, with an editor that keeps its caret in view: paste or cut anywhere in sight."""
    failures, texts = [], sample()
    whole = EditPath(*texts)
    for trial in range(trials):
        side, count = rng.randrange(2), rng.choice((-10, -1, 1, 1, 10, 40))
        _, panes = pair(*texts)
        progress, _ = frame(whole, panes, rng.uniform(0, whole.length), 40.)
        pane, text = panes[side], list(texts[side])
        at = min(int(pane.scroll / 20) + rng.randint(1, 32), len(text) - 12)
        text[at:at + max(-count, 0)] = [f'pasted {i}' for i in range(count)]
        caret = (at + max(count, 0)) * 20.
        edited(side, panes, text)
        pane.scroll = was = min(max(min(pane.scroll, caret), caret - 660.), pane.reach)
        frame(EditPath(*[text if at == side else other for at, other in enumerate(texts)]), panes, progress, prefer=side)
        if abs(pane.scroll - was) >= 20:
            failures.append(('edited pane scrolled', trial, side, count, was, pane.scroll))
        if not pane.scroll <= caret <= pane.scroll + 660:
            failures.append(('caret out of view', trial, side, count, was, pane.scroll))
    return failures


def resize_trials(rng, trials):
    """A window that grows by a pixel for 6 frames scrolls a pane by more than 60. Half of the trials are
    random texts, half the sample read inside its insertion."""
    failures = []
    for trial in range(trials):
        if trial % 2:
            path, panes = scene(rng, whole=True)
            height, progress = rng.randint(60, 400), rng.uniform(0, path.length)
        else:
            path, panes = pair(*sample())
            height, progress = rng.randint(500, 900), rng.uniform(72, 142)
        for pane in panes:
            pane.height, pane.focus = height, height / 2
        progress, _ = frame(path, panes, progress, rng.choice((.3, 1., 40.)))
        for step in range(1, 7):
            was = [pane.scroll for pane in panes]
            for pane in panes:
                pane.height, pane.focus = height + step, (height + step) / 2
                pane.scroll = min(pane.scroll, pane.reach)
            progress, _ = frame(path, panes, progress, prefer=trial // 2 % 2)
            moved = max(abs(pane.scroll - scroll) for pane, scroll in zip(panes, was))
            if moved > 60:
                failures.append(('random' if trial % 2 else 'sample', trial, height, step, moved))
                break
    return failures


def far_trials(rng, trials):
    """g: places asked per frame, and the wheel's error, from a thousand to a million lines."""
    failures = []
    for lines in (1000, 1000000):
        path = EditPath([], [])
        # One insertion in the middle, written down: the diff itself is timed in `slow_diff`.
        half, more = lines // 2, lines // 10
        path.chunks = [('equal', 0, half, 0, half), ('insert', half, half, half, half + more),
                       ('equal', half, lines, half + more, lines + more)]
        path.starts = [0, half, half], [0, half, half + more]
        path.passed, path.length = [0, 2 * half, 2 * half + more], 2 * lines + more
        panes = [Pane(lines), Pane(lines + more, folds=[(half + 5, half + more - 5)])]
        most = {'idle': 0, 'wheel': 0, 'jump': 0}
        for _ in range(trials):
            progress, _ = frame(path, panes, rng.uniform(.1, .9) * path.length, wheel=1.)
            for kind in most:
                panes[0].asked = panes[1].asked = 0
                was = places(path, panes, progress)
                if kind == 'jump':
                    panes[1].scroll = float(rng.randint(0, int(panes[1].reach)))
                progress, _ = frame(path, panes, progress, 40. if kind == 'wheel' else 0.)
                most[kind] = max(most[kind], panes[0].asked + panes[1].asked)
                if kind == 'wheel' and abs(max(abs(x - y) for x, y in zip(places(path, panes, progress), was)) - 40.) > .01:
                    failures.append(('g', lines, progress))
        print(f'    {lines} lines: places asked at most {most}')
    return failures


# --- the smallest failures found ---

def pair(old, new, height=680., **options):
    return EditPath(old, new), [Pane(len(old), height=height, **options), Pane(len(new), height=height, **options)]


def reach_line(path, panes, line, progress=0.):
    """Wheel down until the new side has `line` on the focus."""
    while path.lines(progress)[1] < line:
        progress, _ = frame(path, panes, progress, 40.)
    return progress


def show(what, panes):
    print(f'    {what:36} old {panes[0].scroll:7.1f} px, line {at_focus(panes[0]):6.2f}'
          f'    new {panes[1].scroll:7.1f} px, line {at_focus(panes[1]):6.2f}')


def sample():
    return [text.split('\n') for text in revisions()]


def edited(side, panes, lines):
    panes[side].lines = len(lines)
    panes[side].fold(())


def resize_in_insertion():
    """The window gets 1 pixel taller, the focus moves half a pixel, and only the waiting pane's rounding
    turns: it leads, and the new text leaves the insertion."""
    path, panes = pair(*sample(), height=657.)
    progress, _ = frame(path, panes, 89.63, .01)
    show('reading', panes)
    for pane in panes:
        pane.height, pane.focus = 658., 329.
    frame(path, panes, progress)
    show('window 1 px taller', panes)


def enter_above():
    """Reading the insertion with the caret in the old text: Enter above the focus scrolls the pane typed in,
    because it moves the other pane less."""
    old, new = sample()
    path, panes = pair(old, new)
    progress = reach_line(path, panes, 70)
    show('reading', panes)
    old = old[:20] + [''] + old[20:]
    edited(0, panes, old)
    frame(EditPath(old, new), panes, progress, prefer=0)
    show('Enter in old at line 20', panes)


def reverse():
    """One step down and one back. The pane that moved least on the way down is not where it was."""
    old = ['s0', 's1', 'e', 'd1', 'd2', 's2', 's3', 's4']
    new = ['s0', 's1', 'i1', 'e', 's2', 's3', 's4']
    path, panes = pair(old, new, height=40.)
    progress = 4.5
    for wheel in (0., 40., -40.):
        progress = advance(path, panes, progress, wheel) if wheel else progress
        print(f'    wheel {wheel:5.0f}: {offsets(path, panes, progress)}')


def jump_during_wheel():
    """A frame that has both: the jump is lost, and after a paste both panes go further than the wheel."""
    old, new = sample()
    path, panes = pair(old, new)
    progress = reach_line(path, panes, 20)
    show('reading', panes)
    panes[1].scroll += 660.
    show('Page Down in new', panes)
    progress, _ = frame(path, panes, progress, 3., prefer=1)
    show('the same frame with a wheel of 3', panes)
    new = new[:15] + [f'pasted {i}' for i in range(30)] + new[15:]
    edited(1, panes, new)
    frame(EditPath(old, new), panes, progress, 3., prefer=1)
    show('30 lines pasted and a wheel of 3', panes)


def fold_in_waiting_pane():
    """A fold in the pane that waits throws the other one out of the insertion. Unfolding does not bring it back."""
    path, panes = pair(*sample())
    progress = reach_line(path, panes, 70)
    show('reading', panes)
    for what, folds in (('6 lines folded in old', [(24, 30)]), ('unfolded', [])):
        panes[0].fold(folds)
        progress, _ = frame(path, panes, progress)
        show(what, panes)


def moved_block():
    """Two blocks changed places. One character typed in the longer one and the diff pairs the other."""
    x, y, rest = [f'x{i}' for i in range(10)], [f'y{i}' for i in range(11)], [f's{i}' for i in range(60)]
    old, new = rest[:30] + x + y + rest[30:], rest[:30] + y + x + rest[30:]
    path, panes = pair(old, new, height=400.)
    progress = reach_line(path, panes, 33)
    show('reading', panes)
    new[35] += '?'
    frame(EditPath(old, new), panes, progress, prefer=1)
    show('one character typed in new', panes)


def repeated_lines():
    """From 200 lines on difflib ignores lines that are over 1% of the text. A table of few values has no others."""
    for rows in (150, 300):
        old = [f'{i * i % 7},' for i in range(rows)]
        new = ['first'] + old[:rows // 2] + ['added'] * 40 + old[rows // 2:]
        old = ['First'] + old
        path = EditPath(old, new)
        line = rows // 2 - 5
        print(f'    {rows} rows: old line {line} is new line {line}, held level with'
              f' {path.lines(path.progress(0, line))[1]:.1f}. Chunks: {[chunk[0] for chunk in path.chunks]}')


def slow_diff():
    """The diff is made again for every edit, in the frame."""
    for lines, every in ((100000, 100000), (4000, 2)):
        old = [f's{i}' for i in range(lines)]
        new = [line + 'x' if i % every == 0 else line for i, line in enumerate(old)]
        start = time.perf_counter()
        EditPath(old, new)
        print(f'    {lines} lines, one in {every} changed: {(time.perf_counter() - start) * 1000:.0f} ms')


def never_level():
    """5 shared lines below 100 new ones: at the end one pane shows them at its top, the other at its bottom."""
    old = [f's{i}' for i in range(5)]
    path, panes = pair(old, [f'n{i}' for i in range(100)] + old, height=400.)
    frame(path, panes, 0., 1e6)
    print(f'    first shared line: {panes[0].top(0) - panes[0].scroll:.0f} px down in old,'
          f' {panes[1].top(100) - panes[1].scroll:.0f} px in new')


def key_over_insertion():
    """The waiting pane scrolls one line by itself (a caret): 36 unread lines of the other go by in one frame."""
    path, panes = pair(*sample())
    progress = reach_line(path, panes, 70)
    show('reading', panes)
    panes[0].scroll += 20.
    frame(path, panes, progress)
    show('old one line down', panes)


if __name__ == '__main__':
    began = time.perf_counter()
    for trial, count in ((wheel_trials, 4000), (jump_trials, 800), (sweep_trials, 600), (edit_trials, 3000),
                         (typing_trials, 3000), (resize_trials, 4000), (far_trials, 200)):
        start = time.perf_counter()
        failures = trial(random.Random(SEED), int(count * SCALE))
        kinds = {kind: sum(failure[0] == kind for failure in failures) for kind in {failure[0] for failure in failures}}
        print(f'{trial.__name__}: {int(count * SCALE)} trials, failures {kinds or 0}, {time.perf_counter() - start:.1f} s')
        for failure in failures[:2]:
            print('   ', failure)
    for example in (resize_in_insertion, jump_during_wheel, fold_in_waiting_pane, enter_above, reverse, moved_block,
                    repeated_lines, slow_diff, never_level, key_over_insertion):
        print(f'\n{example.__name__}: {" ".join(example.__doc__.split())}')
        example()
    print(f'\n{time.perf_counter() - began:.1f} s')
