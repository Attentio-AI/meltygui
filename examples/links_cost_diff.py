"""What a few lines of difflib lose against the prototype's comparison model, in numbers and without a window.

    .venv/bin/python examples/links_cost_diff.py

proto       `compare`, called directly. `park()` then returns at once: no frame loop is loaded, and this is the main thread
small       `changes` below, the first candidate (difflib with autojunk off, as the prototype calls it)
trimmed     `changes` after dropping the lines both texts start and end with
default     difflib as it comes, autojunk on: what meltygui/model/comparison_model.py runs now

wall        best of up to five runs on the main thread
gap         longest time a thread that sleeps 1 ms was kept from running meanwhile, median of those runs
frame       worst stand-in frame on the main thread while the same call runs on a worker, where `park()` yields to it

Levers: `SIZES`, `EDITS`, `ENOUGH` (seconds a variant may take), `CALLS` (GL calls in a stand-in frame).
"""
import random
import sys
import threading
import time
from collections import Counter
from difflib import SequenceMatcher
from statistics import median
from types import SimpleNamespace

from links_reference_diff import compare      # the prototype's model, kept beside this script

SIZES = 1_000, 10_000, 100_000
ENOUGH = 10.
CALLS = 40
FRAME = 1 / 120

KIND = {'replace': 'change', 'delete': 'delete', 'insert': 'add'}


def changes(a, b):
    return [(KIND[tag], i, p, j, q) for tag, i, p, j, q in SequenceMatcher(None, a, b, False).get_opcodes() if tag != 'equal']


def trimmed(a, b):
    head, tail, short = 0, 0, min(len(a), len(b))
    while head < short and a[head] == b[head]:
        head += 1
    while tail < short - head and a[-1 - tail] == b[-1 - tail]:
        tail += 1
    found = changes(a[head:len(a) - tail], b[head:len(b) - tail])
    return [(kind, i + head, p + head, j + head, q + head) for kind, i, p, j, q in found]


def default(a, b):
    """What meltygui/model/comparison_model.py runs now: difflib with its own heuristic for repeated lines left on."""
    return [(KIND[tag], i, p, j, q) for tag, i, p, j, q in SequenceMatcher(None, a, b).get_opcodes() if tag != 'equal']


VARIANTS = {'proto': compare, 'small': changes, 'trimmed': trimmed, 'default': default}


# The inputs. Every text ends in a line break, so its last row is empty, as an editor hands it over.

def code(count, name='value'):
    return [f'    {name}_{at} = {at}' for at in range(count)]


def edited(rows, places):
    rows = rows[:]
    for at in places:
        rows[at] = f'    edited_{at} = 0'
    return rows


def middle(count):
    return code(count), edited(code(count), [count // 2])


def scattered(count):
    return code(count), edited(code(count), random.sample(range(count), count // 100))


def moved(count):
    rows, at = code(count), count // 4
    rest = rows[:at] + rows[at + 200:]
    return rows, rest[:at * 2] + rows[at:at + 200] + rest[at * 2:]


def repeated(count):
    rows = [row if random.random() < .5 else random.choice(('', '    pass')) for row in code(count)]
    return rows, edited(rows, random.sample(range(count), count // 100))


def unrelated(count):
    return code(count), code(count, 'other')


def blanks(count):
    return tuple([row if random.random() < .9 else '' for row in rows] for rows in unrelated(count))


EDITS = {'one line in the middle': middle, '1% scattered': scattered, '200 lines moved': moved,
         'half repeated, 1% scattered': repeated, 'unrelated': unrelated, 'unrelated, 10% blank': blanks}


# The measurements.

def measure(work, a, b):
    """(result, wall ms, gap ms)"""
    walls, gaps = [], []
    while not walls or len(walls) < 5 and sum(walls) < .5:
        longest, ticking, done = 0., threading.Event(), False

        def tick():
            nonlocal longest
            last = time.perf_counter()
            while not done:
                time.sleep(.001)
                now = time.perf_counter()
                longest, last = max(longest, now - last), now
                ticking.set()

        ticker = threading.Thread(target=tick)
        ticker.start()
        ticking.wait()
        start = time.perf_counter()
        found = work(a, b)
        walls.append(time.perf_counter() - start)
        done = True
        ticker.join()
        gaps.append(longest)
    return found, min(walls) * 1000, median(gaps) * 1000


def frame(work, a, b):
    """Worst ms of a frame at 120 fps while `work` runs on a worker, started inside a frame as a view does. A 1 us sleep
    lets the interpreter go as a GL call does."""
    loop = SimpleNamespace(_frame_draw_start=0.)
    sys.modules['meltygui.core.melty'] = SimpleNamespace(Melty=loop)      # all that `park` reads of a running app
    worker, worst = threading.Thread(target=work, args=(a, b)), 0.
    while worker.ident is None or worker.is_alive():
        start = loop._frame_draw_start = time.monotonic()
        for call in range(CALLS):
            if call == CALLS // 2 and worker.ident is None:
                worker.start()
            time.sleep(1e-6)
        loop._frame_draw_start = 0.
        took = time.monotonic() - start
        worst = max(worst, took)
        time.sleep(max(0., FRAME - took))
    del sys.modules['meltygui.core.melty']
    return worst * 1000


def within(before, after):
    """Whether the prototype told a change by its characters."""
    return before[0] == before[2] and after[0] == after[2]

def ranges(found):
    """The prototype's (line, column, end line, end column) pairs as line ranges from 0, the end exclusive. Both sides
    within one line: that line, whatever the columns. Else whole lines, which start and end at column 0."""
    lines = []
    for _, before, after in found:
        inline = within(before, after)
        lines.append(tuple(at for side in (before, after) for at in (side[0] - 1, side[0] if inline else side[2] - 1)))
    return lines


def pairs(a, b):
    """How many pairs of equal lines difflib visits, at least once each."""
    right = Counter(b)
    return sum(count * right[row] for row, count in Counter(a).items())


def main():
    random.seed(1)
    begin = time.perf_counter()
    names = list(VARIANTS)
    count = len(names)
    print(f'{"":35}{"wall ms":^{9 * count}}{"hunks":^{8 * count}}{"same ranges":^{8 * count - 8}}{"gap ms":^{8 * count}}{"frame ms":^{8 * count}}')
    print(f'{"edits":28}{"lines":>7}' + ''.join(f'{name:>9}' for name in names) + ''.join(f'{name:>8}' for name in names)
          + ''.join(f'{name:>8}' for name in names[1:]) + ''.join(f'{name:>8}' for name in names) * 2)
    skipped, table = {}, {}
    for edits, make in EDITS.items():
        before = {}
        for count in SIZES:
            a, b = (rows + [''] for rows in make(count))
            work, cells = pairs(a, b), {}
            for name, variant in VARIANTS.items():
                wall, visited = before.get(name, (0., 1))
                expected = wall / 1000 * work / visited
                if expected > ENOUGH:
                    skipped[edits, count, name] = expected, work / visited
                    continue
                found, wall, gap = measure(variant, a, b)
                before[name] = wall, work
                spans = ranges(found) if name == 'proto' else [span[1:] for span in found]
                frames = [frame(variant, a, b) for _ in range(3 if wall < 500 else 1)]
                cells[name] = SimpleNamespace(wall=wall, spans=spans, hunks=len(spans), gap=gap, frame=median(frames))
                if name == 'proto':
                    narrow = sum(within(old, new) for _, old, new in found)

            def row(show, width=8, names=names):
                return ''.join(f'{show(cells[name]) if name in cells else "skip":>{width}}' for name in names)

            table[edits, count] = SimpleNamespace(**cells, narrow=narrow)
            print(f'{edits:28}{count:7}' + row(lambda cell: f'{cell.wall:.1f}', 9) + row(lambda cell: cell.hunks)
                  + row(lambda cell: 'yes' if cell.spans == cells['proto'].spans else 'no', names=names[1:])
                  + row(lambda cell: f'{cell.gap:.1f}') + row(lambda cell: f'{cell.frame:.1f}'), flush=True)

    def idle(a, b):
        time.sleep(.1)

    print(f'nothing running: gap {measure(idle, 0, 0)[2]:.1f} ms, frame {frame(idle, 0, 0):.1f} ms')
    for (edits, count, name), (expected, times) in skipped.items():
        print(f'skip: {edits}, {count} lines, {name}: at least {expected:.0f} s expected, {times:.0f} times the equal pairs '
              f'of the row above, over the {ENOUGH:.0f} s allowed')

    line, spread, same, mixed = (table[edits, 10_000] for edits in list(EDITS)[:2] + list(EDITS)[3::2])
    long, wide = table['one line in the middle', 100_000], table['1% scattered', 100_000]
    never = skipped['half repeated, 1% scattered', 100_000, 'small'][0]
    print(f'''
Equivalent: the small version finds the same line ranges in every row it finished except unrelated texts that share blank
lines, and where lines are distinct it needs {line.small.wall:.0f} to {spread.small.wall:.0f} ms at 10 000 lines ({line.proto.wall:.0f} to {spread.proto.wall:.0f} ms for the prototype).
Worse: with half the lines repeated it takes {same.small.wall:.0f} ms instead of {same.proto.wall:.0f} at 10 000 lines and at least {never:.0f} s instead of
{table['half repeated, 1% scattered', 100_000].proto.wall:.0f} ms at 100 000, unrelated texts that share blank lines fall into {mixed.small.hunks} hunks instead of 1 in {mixed.small.wall:.0f} ms instead of {mixed.proto.wall:.0f},
and scattered or single edits of 100 000 distinct lines take {wide.small.wall / wide.proto.wall:.0f} to {long.small.wall / long.proto.wall:.0f} times as long.
Parts: anchors buy the half repeated rows, LIMIT the single hunk and the time of the unrelated rows with blank lines,
trimming the rows with one line or a block changed ({long.small.wall:.0f} to {long.trimmed.wall:.0f} ms at 100 000), the yields the frame column alone
({wide.small.frame:.0f} ms without and {wide.proto.frame:.0f} with them at 100 000 scattered), the thread without yields only cuts a {same.small.wall:.0f} ms freeze into
frames of {same.small.frame:.0f} ms, and character spans buy no row: they narrow {same.narrow} of the {same.proto.hunks} hunks of the half repeated 10 000 lines
to the characters that differ.
Default: with difflib's own heuristic left on, the half repeated 10 000 lines take {same.default.wall:.0f} ms and the unrelated texts
with blank lines fall into {mixed.default.hunks} hunk in {mixed.default.wall:.0f} ms: anchors and LIMIT are in the standard library. What is left to
the prototype is the frame column ({wide.default.frame:.0f} ms against {wide.proto.frame:.0f} at 100 000 scattered) and the character spans.
''')
    print(f'{time.perf_counter() - begin:.0f} s')


if __name__ == '__main__':
    main()
