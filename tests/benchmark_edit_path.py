"""What examples/edit_path.py costs per keystroke and per frame, against file size. No window.

    .venv/bin/python tests/benchmark_edit_path.py

Per keystroke: the diff, as `EditPath` runs it and with autojunk off, on strings no one has hashed
yet (as a pane hands them out after an edit). A diff that passes `LIMIT` is given up. One is not
started when a tenth of the lines took over a tenth of `LIMIT`, or without autojunk when the diff
with it was given up.
Per frame, as median/p99 in microseconds over panes with fixed line heights:
`wheel` Reading.frame() with 40 px, `jump` after one pane went elsewhere, `both` after both did,
`offsets`, `tied` the walk over the ribbons in view with both panes at the reading position, `apart`
the same walk with each pane somewhere of its own (the demo's knot undone).
To add a document, add it to `SHAPES`: it returns old lines, new lines and the true chunks.
"""
import math
import platform
import random
import signal
import sys
import time
from bisect import bisect_right
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = str(ROOT / "examples"), str(ROOT)
from edit_path import EditPath, Reading, offsets

SIZES = 1_000, 10_000, 100_000
LIMIT = 20.                         # Lever: seconds a diff may take.
FRAME = 1 / 120
FRAMES, WALKS = 2000, 200           # Levers: samples per cell, and for `apart`, whose walks are long.
HEIGHT, VIEW, FOCUS, WHEEL = 18., 720., 360., 40.
COMMON = "", "", "    return x", "    pass"


# --- documents -----------------------------------------------------------
def code(rng, count, common=0.):
    """`count` lines, the share `common` of them from a few that repeat all over."""
    return [rng.choice(COMMON) if rng.random() < common else
            f"    value_{rng.randrange(10 ** 9)} = compute(x, {at % 97})" for at in range(count)]


def edit(rng, old, edits):
    """(old, new, chunks) with `edits`, each (line, lines gone, lines come). Overlapping ones are left out."""
    new, chunks, at = [], [], 0

    def step(kind, gone, lines):
        nonlocal at
        if gone or lines:
            chunks.append((kind, at, at + gone, len(new), len(new) + len(lines)))
            new.extend(lines)
            at += gone

    for line, gone, come in sorted(edits):
        if line > at or not at:
            step("equal", line - at, old[at:line])
            step("replace" if gone and come else "insert" if come else "delete", gone, code(rng, come))
    step("equal", len(old) - at, old[at:])
    return old, new, chunks


def small(lines):
    return [(line, *((1, 1), (0, 1), (1, 0))[turn % 3]) for turn, line in enumerate(lines)]


def scattered(rng, count, gap):
    return small(sorted(rng.sample(range(1, count - 1), count // gap)))


def sparse(rng, count):
    cut = count // 2 - 100
    edits = [each for each in scattered(rng, count, 200) if not cut <= each[0] <= cut + 500]
    return edit(rng, code(rng, count), edits + [(count // 4, 0, 500), (cut, 500, 0)])


def single(rng, count):
    new, at = code(rng, count), count // 2
    return [new[at]], new, []


SHAPES = {
    "A sparse": sparse,
    "B dense, every 5th": lambda rng, count: edit(rng, code(rng, count), small(range(5, count - 1, 5))),
    "B dense, irregular": lambda rng, count: edit(rng, code(rng, count), scattered(rng, count, 5)),
    "C repeated lines": lambda rng, count: edit(rng, code(rng, count, .4), scattered(rng, count, 50)),
    "D one line": single,
}


# --- per keystroke -------------------------------------------------------
class Late(Exception):
    pass


def late(*_):
    raise Late


def fresh(lines):
    return "\n".join(lines).split("\n")


def best(work, *texts):
    """(seconds, result) of the best of 3 on fresh strings, fewer once `LIMIT` is spent; (None, None) past it."""
    fastest, result, spent = math.inf, None, 0.
    for _ in range(3):
        copies = [fresh(text) for text in texts]
        signal.setitimer(signal.ITIMER_REAL, LIMIT)
        try:
            start = time.perf_counter()
            result = work(*copies)
            took = time.perf_counter() - start
        except Late:
            return None, None
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
        fastest, spent = min(fastest, took), spent + took
        if spent + took > LIMIT:
            break
    return fastest, result


def exact(old, new):
    return SequenceMatcher(None, old, new, autojunk=False).get_opcodes()


def stall(make):
    """The lines, within 4%, at which the diff alone takes a whole frame."""
    low, high = SIZES[0], SIZES[-1]
    for _ in range(7):
        middle = round(math.sqrt(low * high))
        old, new, _ = make(random.Random(middle), middle)
        low, high = (middle, high) if best(EditPath, old, new)[0] < FRAME else (low, middle)
    return low


def changed(chunks):
    return sum(j - i + q - p for kind, i, j, p, q in chunks if kind != "equal")


def known(chunks, old, new):
    """The path a diff that takes too long would have found."""
    path = EditPath([], [])
    path.chunks, path.length = chunks, len(old) + len(new)
    path.starts = [chunk[1] for chunk in chunks], [chunk[3] for chunk in chunks]
    path.passed = [chunk[1] + chunk[3] for chunk in chunks]
    return path


def trim(old, new):
    """Lines the two share at the start, and after those at the end."""
    most = min(len(old), len(new))
    head = next((at for at, (a, b) in enumerate(zip(old, new)) if a != b), most)
    tail = next((at for at, (a, b) in enumerate(zip(reversed(old), reversed(new))) if a != b), most)
    return head, min(tail, most - head)


# --- per frame -----------------------------------------------------------
class Pane:
    focus = FOCUS
    asked = 0

    def __init__(self, lines):
        self.lines, self.scroll, self.reach = lines, 0., max(lines * HEIGHT - VIEW, 0.)

    def top(self, line):
        return line * HEIGHT

    def line(self, y):
        return min(max(y / HEIGHT, 0.), self.lines)


class Counted(Pane):
    def top(self, line):
        Pane.asked += 1
        return line * HEIGHT


def ribbons(path, panes):
    """The walk of `together` in examples/reading_together.py, without the drawing."""
    old, new = panes
    shown = 0
    first = min(bisect_right(starts, pane.line(pane.scroll)) for starts, pane in zip(path.starts, panes)) - 1
    for at in range(max(first, 0), len(path.chunks)):
        kind, i, j, p, q = path.chunks[at]
        if old.top(i) - old.scroll > VIEW and new.top(p) - new.scroll > VIEW:
            break
        if kind != "equal":
            new.top(q) - new.scroll, old.top(j) - old.scroll
            shown += 1
    return shown


def somewhere(rng, pane):
    return float(rng.randrange(int(pane.reach) + 1))


def frames(path, sizes):
    """{measure: (median, p99) microseconds}, and the places a wheel frame asks the panes for (median, most)."""
    rng = random.Random(7)
    panes = [Pane(size) for size in sizes]
    movable = [side for side in (0, 1) if panes[side].reach]

    def tie(panes):
        """A reading that has just put the panes at a random place."""
        reading = Reading()
        reading.progress, reading.path = rng.uniform(0, path.length), path
        reading.focuses = [pane.focus for pane in panes]
        for pane, offset in zip(panes, offsets(path, panes, reading.progress)):
            pane.scroll = offset
        return reading

    def wheel():
        reading, pixels = tie(panes), rng.choice((-WHEEL, WHEEL))
        return lambda: reading.frame(path, panes, pixels)

    def jump():
        reading, side = tie(panes), rng.choice(movable)
        panes[side].scroll = somewhere(rng, panes[side])
        return lambda: reading.frame(path, panes, prefer=side)

    def both():
        reading = tie(panes)
        for pane in panes:
            pane.scroll = somewhere(rng, pane)
        return lambda: reading.frame(path, panes)

    def place():
        progress = tie(panes).progress
        return lambda: offsets(path, panes, progress)

    def tied():
        tie(panes)
        return lambda: ribbons(path, panes)

    def apart():
        for pane in panes:
            pane.scroll = somewhere(rng, pane)
        return lambda: ribbons(path, panes)

    cells = {}
    for name, setup, count in (("wheel", wheel, FRAMES), ("jump", jump, FRAMES), ("both", both, FRAMES),
                               ("offsets", place, FRAMES), ("tied", tied, FRAMES), ("apart", apart, WALKS)):
        times = []
        for _ in range(count):
            work = setup()
            start = time.perf_counter()
            work()
            times.append((time.perf_counter() - start) * 1e6)
        times.sort()
        cells[name] = times[count // 2], times[count * 99 // 100]

    counted, asks = [Counted(size) for size in sizes], []
    for _ in range(300):
        reading = tie(counted)
        Pane.asked = 0
        reading.frame(path, counted, rng.choice((-WHEEL, WHEEL)))
        asks.append(Pane.asked)
    asks.sort()
    return cells, (asks[150], asks[-1])


# --- the table -----------------------------------------------------------
def ms(seconds):
    return f"{seconds * 1e3:.2f}" if seconds < .1 else f"{seconds * 1e3:,.0f}"


def pair(cell):
    return "/".join(f"{value:.1f}" if value < 10 else f"{value:,.0f}" for value in cell)


ROW = "{:<19}{:>8}{:>8}{:>10}{:>10}{:>13}{:>9}{:>9}{:>9}{:>9}{:>9}{:>14}{:>8}"


def main():
    began = time.perf_counter()
    signal.signal(signal.SIGALRM, late)
    model = next(line.split(":", 1)[1].strip() for line in open("/proc/cpuinfo") if line.startswith("model name"))
    print(f"{model}, Python {platform.python_version()}. Diffs in ms, best of 3. Frames in µs, median/p99.\n")
    print(ROW.format("shape", "lines", "chunks", "diff", "exact", "exact finds", *("wheel", "jump", "both", "offsets"),
                     *("tied", "apart", "asks")), flush=True)
    notes, flat = [], {}
    for shape, make in SHAPES.items():
        slow = {}                   # seconds at the size before, None when given up
        for count in SIZES:
            old, new, chunks = make(random.Random(count), count)
            took = {}
            for name, work in (("diff", EditPath), ("exact", exact)):
                hopeless = name in slow and (slow[name] is None or slow[name] > LIMIT / 10)
                took[name] = (None, None) if hopeless or name == "exact" and took["diff"][0] is None else best(work, old, new)
            slow = {name: seconds for name, (seconds, _) in took.items()}
            path = took["diff"][1]
            if path is None:
                path = known(chunks, old, new)
                notes.append(f"{shape}, {count:,}: no diff within {LIMIT:.0f} s, frames measured on the chunks it was made with.")
            found = took["exact"][1]
            same = "" if found is None else "the same" if found == path.chunks else f"{len(found) - len(path.chunks):+,}, {changed(found) - changed(path.chunks):+,}"
            cells, asks = frames(path, (len(old), len(new)))
            for name, cell in cells.items():
                flat.setdefault((shape, name), []).append(cell[0])
            print(ROW.format(shape, f"{count:,}", f"{len(path.chunks):,}",
                             *(f"> {LIMIT:.0f} s" if seconds is None else ms(seconds) for seconds in slow.values()),
                             same, *map(pair, cells.values()), pair(asks)), flush=True)
    print("\nexact finds: chunks and changed lines more or fewer than with autojunk. asks: places asked of the panes by one wheel frame, median/most.")
    print(*notes, sep="\n")
    grown = [f"{shape} {name} {times[-1] / times[0]:.1f}x" for (shape, name), times in flat.items() if times[-1] > 1.5 * times[0]]
    print(f"Medians over 1.5x from {SIZES[0]:,} to {SIZES[-1]:,} lines: {', '.join(grown) or 'none'}.")
    print("The diff alone takes a 120 fps frame from about:",
          ", ".join(f"{shape} {round(stall(make), -2):,}" for shape, make in SHAPES.items()), "lines.\n", flush=True)

    from meltygui.model.source_model import Source
    print("A sparse, then one line edited in the middle of the new side. In ms.")
    row = "{:>8}{:>12}{:>12}{:>22}{:>14}{:>12}{:>22}"
    print(row.format("lines", "fetch both", "trim", "left to diff", "diff of that", "diff of all", "trim to last version"), flush=True)
    for count in SIZES:
        old, new, _ = sparse(random.Random(count), count)
        last, new = new, [*new[:len(new) // 2], "    edited = True", *new[len(new) // 2 + 1:]]
        stores = [Source("\n".join(text), version=1).native for text in (old, new)]
        fetch, _ = best(lambda: [store.texts(0, store.lines) for store in stores])
        cut, (head, tail) = best(trim, old, new)
        rest = [text[head:len(text) - tail] for text in (old, new)]
        splice, ends = best(trim, last, new)
        assert sum(ends) == len(new) - 1
        print(row.format(f"{count:,}", ms(fetch), ms(cut), f"{len(rest[0]):,} + {len(rest[1]):,}",
                         ms(best(EditPath, *rest)[0]), ms(best(EditPath, old, new)[0]), ms(splice)), flush=True)
    print(f"\n{time.perf_counter() - began:.0f} s in all.")


if __name__ == "__main__":
    main()
