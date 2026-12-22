"""What `follow` and `sync` in examples/local_anchors.py keep between two scrolls, on fake editors without a window.

Each property is one function over a sweep of the leader. Add a document pair to PAIRS to run them all on it.
A test_counterexample_* asserts a property that does not hold yet, on the smallest input found."""
import importlib.util
import random
import sys
from bisect import bisect_left, bisect_right
from functools import cached_property, lru_cache
from pathlib import Path
from types import SimpleNamespace

import pytest

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
ROW = 20.0

sys.path.insert(0, str(EXAMPLES))
spec = importlib.util.spec_from_file_location("local_anchors", EXAMPLES / "local_anchors.py")
anchors = importlib.util.module_from_spec(spec)
spec.loader.exec_module(anchors)
from scroll_sample import revisions  # noqa: E402

sys.path.remove(str(EXAMPLES))

# Viewport height and band: Even's own band, and the whole viewport that Lead uses.
VIEWS = (200.0, anchors.BAND), (333.0, anchors.BAND), (680.0, anchors.BAND), (333.0, 1.0)


class Doc:
    version = 0

    def __init__(self, text):
        self.text, self.lines = text, len(text)

    def rows(self, first, count):
        return self.text[first:first + count]


class Rows:
    stamp = reads = 0

    def __init__(self, lines, hidden=()):
        self.shown = [line for line in range(lines) if line not in hidden]
        self.count = len(self.shown)

    def before(self, line):
        self.reads += 1
        return bisect_left(self.shown, line)

    def line(self, row):
        return self.shown[min(max(row, 0), self.count - 1)]


class Pair:
    """Two texts as line lists. `folds` holds the lines hidden on each side."""

    def __init__(self, old, new, folds=((), ())):
        docs = Doc(old), Doc(new)
        self.opcodes, self.cuts = anchors.changes(docs[0], 0, docs[1], 0)
        self.folds = folds
        self.eds = [SimpleNamespace(source=source, doc=doc, lh=ROW, pane=SimpleNamespace(scroll_offset=(0.0, 0.0)),
                                    rows=Rows(doc.lines, fold))
                    for source, doc, fold in zip((anchors.before, anchors.after), docs, folds)]

    def reach(self, side, height):
        return max(self.eds[side].rows.count * ROW - height, 0.0)

    def follow(self, side, top, height, band=anchors.BAND):
        lead, other = self.eds[side], self.eds[1 - side]
        lead.pane.scroll_offset = 0.0, top
        its = anchors.follow(lead, other, self.cuts[side], height, band)
        other.pane.scroll_offset = 0.0, its
        return its

    @cached_property
    def runs(self):
        """[row in old, row in new, rows]: matched lines both sides show, one under the other on both."""
        at = [{line: row for row, line in enumerate(ed.rows.shown)} for ed in self.eds]
        runs = [[0, 0, 0]]
        for kind, i, j, p, _ in self.opcodes:
            for line in range(j - i if kind == "equal" else 0):
                a, b = at[0].get(i + line), at[1].get(p + line)
                if a is not None and b is not None:
                    if (a, b) != (runs[-1][0] + runs[-1][2], runs[-1][1] + runs[-1][2]):
                        runs.append([a, b, 0])
                    runs[-1][2] += 1
        return runs


@lru_cache(maxsize=None)
def sweep(pair, side, view, step):
    top = pair.reach(side, view[0])
    tops = [index * step for index in range(int(top // step) + 1)] + [top]
    return [(at, pair.follow(side, at, *view)) for at in tops]


def ends(pair, side, view, track):
    """Top is top and bottom is the editor's last whole pixel, exactly."""
    if pair.reach(side, view[0]):
        assert (track[0][1], track[-1][1]) == (0.0, int(pair.reach(1 - side, view[0])))


def monotone(pair, side, view, track):
    for (top, its), (_, then) in zip(track, track[1:]):
        assert then >= its, f"moves back {its - then} px after {top}"


def continuous(pair, side, view, track):
    """Any larger move of the follower divides into moves of 2 px or less as the leader's step shrinks."""
    for (low, its), (high, then) in zip(track, track[1:]):
        while then - its > 2 and high - low > 1e-6:
            top = (low + high) / 2
            at = pair.follow(side, top, *view)
            low, its, high, then = (top, at, high, then) if then - at > at - its else (low, its, top, at)
        assert then - its <= 2, f"jumps {then - its} px at {low}"


def retraced(pair, side, view, track):
    for top, its in reversed(track):
        assert pair.follow(side, top, *view) == its


def symmetric(pair, side, view, track):
    """There and back is off by at most 1 px plus what half a pixel of the follower is worth to the leader.

    In a viewport of whole pixels: see the counterexample for a fractional one."""
    if pair.reach(1 - side, view[0]) and view[0] % 1 == 0:
        for top, its in track:
            back = pair.follow(1 - side, its, *view)
            if abs(back - top) > 1:
                low, high = (pair.follow(1 - side, its + half, *view) for half in (-0.5, 0.5))
                assert low - 1 <= top <= high + 1, f"{top} leads to {its}, which leads back to {back}"


def aligned(pair, side, view, track):
    """With no change or fold on screen matched lines are level, within half a pixel.

    Next to the document's ends that takes one more band of shared rows. Folds on both sides: see the counterexample."""
    if all(pair.folds):
        return
    height, band = view[0], view[0] * view[1]
    starts, sizes = [run[side] * ROW for run in pair.runs], [run[2] * ROW for run in pair.runs]
    count = pair.eds[side].rows.count * ROW, pair.eds[1 - side].rows.count * ROW
    for top, its in track:
        index = bisect_right(starts, top) - 1
        its_start, size = pair.runs[index][1 - side] * ROW, sizes[index]
        under = starts[index] + size - top - height
        if index < 0 or under < 0:
            continue
        first = starts[index] == its_start == 0
        last = (starts[index] + size, its_start + size) == count
        if (first or sum(sizes[:index]) + top - starts[index] >= band) and (last or under + sum(sizes[index + 1:]) >= band):
            assert its == pytest.approx(top + its_start - starts[index], abs=0.501), f"at {top}"


def local(pair, side, view, track):
    """Reading every cut changes nothing but rounding."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(anchors, "REACH", 1e6)
        for top, its in track[::2]:
            assert abs(pair.follow(side, top, *view) - its) <= 1, f"at {top}"


PROPERTIES = ends, monotone, continuous, retraced, symmetric, aligned, local


def lines(name, count):
    return [f"{name} {index}" for index in range(count)]


def pairs():
    a, b, c = lines("a", 30), lines("b", 30), lines("c", 30)
    dense = lines("d", 120)
    edited = [f"{line} edited" if index % 4 == 0 else line for index, line in enumerate(dense) if index % 7]
    kept = lines("kept", 12)
    broken = [line for index, one in enumerate(kept) for line in [*lines(f"gone {index}", 9), one]]
    return {
        "sample": Pair(*(text.split("\n") for text in revisions())),
        "identical": Pair(dense, dense),
        "long insertion": Pair(a + b, a + lines("new", 200) + b),
        "long deletion": Pair(a + lines("gone", 200) + b, a + b),
        "insertion then deletion": Pair(a + b + lines("gone", 90) + c, a + lines("new", 150) + b + c),
        "new header": Pair(a + b, lines("new", 50) + a + b),
        "changed first line": Pair(a + b, ["new"] + a[1:] + b),
        "appended tail": Pair(a + b, a + b + lines("new", 50)),
        "changed last line": Pair(a + b, a + b[:-1] + ["new", "newer"]),
        "dense changes": Pair(dense, edited),
        "fragmented deletion": Pair(a + broken + b, a + kept + b),
        "whole file replaced": Pair(lines("old", 120), lines("new", 300)),
        "few shared rows": Pair(lines("gone", 90) + a[:3], a[:3] + lines("new", 50)),
        "both shorter than the viewport": Pair(a[:4] + b[:3], a[:4] + ["new"] + b[:3]),
        "one shorter than the viewport": Pair(a[:5], a[:3] + lines("new", 80) + a[3:5]),
        "empty": Pair([""], lines("new", 90)),
        "folded on one side": Pair(a + b + c, a + lines("new", 60) + b + c, ((), range(35, 70))),
        "folded in a shared block": Pair(a + b, a + b, (range(12, 25), ())),
        "folded on both sides": Pair(a + b, a + lines("new", 9) + b, (range(5, 12), range(20, 60))),
    }


PAIRS = pairs()


@pytest.mark.parametrize("side", (0, 1), ids=("before leads", "after leads"))
@pytest.mark.parametrize("view", VIEWS, ids=lambda view: f"{view[0]:g} band {view[1]:.2f}")
@pytest.mark.parametrize("name", PAIRS)
def test_properties(name, view, side):
    track = sweep(PAIRS[name], side, view, 23.0)
    for holds in PROPERTIES:
        holds(PAIRS[name], side, view, track)


def scattered(chance):
    """Shared runs, insertions, deletions and replacements of mixed sizes. Repeated lines make the diff fragment."""
    old, new = [], []

    def some(sizes):
        return [chance.choice(("", "}", *[f"{chance.random()}"] * 8)) for _ in range(chance.choice(sizes))]

    for _ in range(chance.randrange(1, 14)):
        both = some((0, 1, 1, 2, 5, 20, 40))
        old += both + some((0, 0, 1, 3, 10, 60))
        new += both + some((0, 0, 1, 3, 10, 60))
    return old or [""], new or [""]


def folds(chance, count):
    """Up to three hidden ranges below a line that stays."""
    heads = [chance.randrange(count) for _ in range(chance.randrange(1, 4))]
    return {line for head in heads for line in range(head + 1, min(head + chance.choice((2, 6, 40)), count))}


@pytest.mark.parametrize("folded", ((), (0,), (1,), (0, 1)), ids=("open", "old folded", "new folded", "both folded"))
@pytest.mark.parametrize("view", ((95.0, anchors.BAND), (210.0, 1.0), (333.3, anchors.BAND), (600.0, anchors.BAND)),
                         ids=lambda view: f"{view[0]:g}")
def test_random_documents(view, folded):
    for seed in range(10):
        chance = random.Random(seed)
        texts = scattered(chance)
        pair = Pair(*texts, [folds(chance, len(text)) if side in folded else () for side, text in enumerate(texts)])
        for side in 0, 1:
            track = sweep.__wrapped__(pair, side, view, 97.0)
            for holds in PROPERTIES:
                try:
                    holds(pair, side, view, track)
                except AssertionError as error:
                    raise AssertionError(f"{holds.__name__}, seed {seed}, side {side}: {error}") from None


# The block under the viewport's middle must not hide the changes at its own two edges, however long it is.
# The viewport is 5 rows, the block 6 viewports.

def test_long_shared_block_keeps_the_top():
    body = lines("a", 30)
    assert Pair(body, ["new"] + body).follow(0, 0.0, 100.0) == 0.0


def test_long_shared_block_keeps_the_bottom():
    body = lines("a", 30)
    assert Pair(body + ["gone"], body).follow(1, 500.0, 100.0) == 520.0


def test_long_shared_block_never_moves_back_at_its_edge():
    body = lines("a", 30)
    monotone(None, 1, None, sweep(Pair(body, lines("new", 10) + body), 1, (100.0, 1.0), 1.0))


def test_long_shared_block_does_not_jump_at_its_edge():
    body, tail = lines("a", 30), lines("b", 20)
    pair, view = Pair(body + lines("gone", 10) + tail, body + tail), (100.0, 1.0)
    continuous(pair, 1, view, sweep(pair, 1, view, 1.0))


def test_reach_is_enough_beside_a_shared_block_of_three_viewports():
    a, b = lines("a", 17), lines("b", 7)
    pair = Pair(a + b, a + lines("new", 10) + b + lines("newer", 40))
    for side in 0, 1:
        for band in anchors.BAND, 1.0:
            local(pair, side, (100.0, band), sweep(pair, side, (100.0, band), 1.0))


def test_few_shared_rows_go_from_end_to_end():
    pair = Pair(lines("gone", 5) + ["kept"], ["kept"] + lines("new", 6))
    assert [pair.follow(0, top, 100.0) for top in (0.0, 10.0, 20.0)] == [0.0, 20.0, 40.0]


def test_fractional_viewport_never_passes_the_bottom():
    a, b = lines("a", 20), lines("b", 5)
    pair = Pair(a + lines("gone", 100) + b, a + b)
    assert max(pair.follow(0, top, 200.1) for top in (2298.0, 2299.0, 2299.9)) == 299.0


def test_lines_are_level_far_below_a_fold():
    body = lines("a", 200)
    assert Pair(body, body, ((), range(5, 10))).follow(0, 60 * ROW, 200.0) == (60 - 5) * ROW


@pytest.mark.parametrize("band", (anchors.BAND, 1.0))
def test_limit_of_a_round_trip_through_a_long_deletion(band):
    """Half a follower pixel is worth half the leader's speed, 1 + unshared rows / band. The way back rounds again."""
    a, b = lines("a", 10), lines("b", 10)
    pair = Pair(a + lines("gone", 40) + b, a + b)
    speed = 1 + 40 * ROW / (band * 100.0)
    lost = max(abs(pair.follow(1, its, 100.0, band) - top) for top, its in sweep(pair, 0, (100.0, band), 1.0))
    assert lost <= (1 + speed) / 2


class Session:
    """The demo's frame: the native wheel on the pane under the pointer, `sync`, then each editor's own clamp."""

    def __init__(self, io, pair, height):
        self.io, self.pair, self.height, self.writes = io, pair, height, 0
        self.cache = SimpleNamespace(editors=dict(enumerate(pair.eds)), wake=self.wake,
                                     window_rect=lambda node: (0.0, 0.0, 500.0, height))
        self.put(0.0, 0.0)

    def wake(self, node):
        self.writes += 1

    def put(self, *tops):
        for ed, top in zip(self.pair.eds, tops):
            ed.pane.scroll_offset = 0.0, top
        anchors.Link.seen = None
        self.frame()

    at = property(lambda self: tuple(ed.pane.scroll_offset[1] for ed in self.pair.eds))
    ends = property(lambda self: tuple(int(self.pair.reach(side, self.height)) for side in (0, 1)))

    def frame(self, over=None, wheel=0.0):
        if over is not None:
            pane = self.pair.eds[over].pane
            top = pane.scroll_offset[1] - 40 * wheel
            pane.scroll_offset = 0.0, min(max(top, 0.0), self.pair.reach(over, self.height))
        self.io.mouse_wheel = wheel
        anchors.sync(self.cache)
        for ed, end in zip(self.pair.eds, self.ends):
            ed.pane.scroll_offset = 0.0, float(int(min(max(ed.pane.scroll_offset[1], 0.0), end)))
        return self.at

    def ride(self, over, wheel):
        """Every state until the panes rest. Neither pane outruns the wheel or moves against it, and an idle frame is idle."""
        path, way = [self.at], -1 if wheel > 0 else 1
        while len(path) < 2 or path[-1] != path[-2]:
            was, now = self.at, self.frame(over, wheel)
            assert all(0 <= way * (new - old) <= 40 * abs(wheel) + 1 for old, new in zip(was, now)), f"{was} to {now}"
            writes = self.writes
            assert self.frame() == now and self.writes == writes, f"moves at rest from {now} to {self.at}"
            path.append(now)
        return path[:-1]


@pytest.fixture
def play(monkeypatch):
    """Opens a pair in a Session, in Even or Lead."""
    io = SimpleNamespace(mouse_wheel=0.0)
    monkeypatch.setattr(anchors, "imgui", SimpleNamespace(get_io=lambda: io))
    monkeypatch.setattr(anchors.Link, "seen", None)
    monkeypatch.setattr(anchors.Link, "lead", 0)
    monkeypatch.setattr(anchors.Link, "active", True)

    def start(pair, height, even=True):
        monkeypatch.setattr(anchors.Link, "even", even)
        return Session(io, pair, height)
    return start


OVER = pytest.mark.parametrize("down, up", ((0, 0), (0, 1), (1, 0), (1, 1)))


@OVER
@pytest.mark.parametrize("wheel", (1.0, 3.0))
@pytest.mark.parametrize("height", (200.0, 333.0, 640.0, 680.0))
def test_even_on_the_sample(play, height, wheel, down, up):
    """Both ends from either pane, and the same steps up as down, to the pixel."""
    session = play(PAIRS["sample"], height)
    path = session.ride(down, -wheel)
    assert path[0] == (0.0, 0.0) and path[-1] == session.ends
    assert session.ride(up, wheel)[-1] == (0.0, 0.0)
    for state in path[1:-1]:
        assert session.frame(down, -wheel) == state
    for state in reversed(path[:-2]):
        assert session.frame(up, wheel) == state


@OVER
def test_even_on_random_documents(play, down, up):
    """Pace, direction, rest and both ends. One step down and up leaves one pane on its pixel and the other where it projects."""
    for seed in range(25):
        chance = random.Random(seed)
        texts, height = scattered(chance), chance.choice((95.0, 210.0, 333.0, 600.0))
        pair = Pair(*texts, [folds(chance, len(text)) if seed % 2 else () for text in texts])
        session = play(pair, height)
        path = session.ride(down, -1.0)
        end = session.ends
        if end[down]:
            assert path[-1] == end, f"seed {seed}"
        if end[up]:
            session.put(*end)
            assert session.ride(up, 1.0)[-1] == (0.0, 0.0), f"seed {seed}"
        for state in path[:-2:5]:
            session.put(*state)
            state, then = session.at, session.frame(down, -1.0)
            if end[up] and then[0] < end[0] and then[1] < end[1]:
                back = session.frame(up, 1.0)
                assert any(back[side] == state[side] and back[1 - side] == pair.follow(side, state[side], height)
                           for side in (0, 1)), f"seed {seed}: {state} comes back as {back}"


@pytest.mark.parametrize("over", (0, 1))
def test_lead_moves_the_pane_under_the_wheel(play, over):
    """By exactly the step, with the other where `follow` puts it for a band of the whole viewport."""
    for seed in range(20):
        chance = random.Random(seed)
        pair = Pair(*scattered(chance)) if seed else PAIRS["sample"]
        height = chance.choice((95.0, 210.0, 333.0, 600.0))
        session = play(pair, height, even=False)
        path = []
        for wheel in -1.0, 2.0:
            for _ in range(400):
                was, now = session.at, session.frame(over, wheel)
                assert now[over] == min(max(was[over] - 40 * wheel, 0.0), session.ends[over])
                if now == was:
                    break
                path.append(now)
            assert session.at == (session.ends if session.ends[over] and wheel < 0 else (0.0, 0.0)), f"seed {seed}"
        assert all(pair.follow(over, state[over], height, 1.0) == state[1 - over] for state in path)


def test_typing_moves_nothing(play):
    session = play(PAIRS["long insertion"], 200.0)
    for _ in range(20):
        state = session.frame(0, -1.0)
    for ed in session.pair.eds:
        ed.doc.version += 1
        assert session.frame() == state


# The slow pane rounds onto its end while the fast one is still short of it, by up to half their speed ratio.
# From there the native wheel has nothing to move, and `sync` has to bring in the other pane.

SHORT = lines("a", 1), lines("new", 40), lines("b", 5)


def short(turned=False):
    """6 lines against 46. The viewport is 5 rows. Turned, the wheel stops short of the top instead of the bottom."""
    head, new, tail = SHORT[::-1] if turned else SHORT
    return Pair(head + tail, head + new + tail)


def test_even_reaches_the_bottom_over_the_slow_pane(play):
    session = play(short(), 100.0)
    assert session.ride(0, -1.0)[-1] == session.ends


def test_even_reaches_the_top_over_the_slow_pane(play):
    session = play(short(turned=True), 100.0)
    session.put(*map(float, session.ends))
    assert session.ride(0, 1.0)[-1] == (0.0, 0.0)


# At rest `sync` takes the side that moved last as the leader, not the one under the pointer.

def test_counterexample_even_stops_short_when_the_pointer_changes_pane(play):
    session = play(short(), 100.0)
    for _ in range(20):
        session.frame(1, -1.0)
    assert session.ride(0, -1.0)[-1] == session.ends


def test_counterexample_even_moves_for_a_wheel_over_neither_pane(play):
    a, b = lines("a", 10), lines("b", 10)
    session = play(Pair(a + b, a + lines("new", 22) + b), 100.0)
    for _ in range(8):
        state = session.frame(0, -1.0)
    assert session.frame(None, -1.0) == state


# The editor rests on whole pixels, a part of a pixel above a fractional bottom, and that part is worth the speed ratio
# to the follower: it reaches the bottom in the wheel's frame and leaves it in the next. The second pair shares one row.

@pytest.mark.parametrize("old, new", ((lines("a", 10) + lines("b", 2), lines("a", 10) + lines("new", 6) + lines("b", 2)),
                                      (lines("gone", 5) + ["kept"], ["kept"] + lines("new", 8))), ids=("ramp", "end to end"))
def test_counterexample_fractional_bottom_is_left_at_rest(play, old, new):
    session = play(Pair(old, new), 100.5, even=False)
    for _ in range(9):
        session.frame(0, -1.0)
    assert (session.at, session.frame()) == (session.ends, session.ends)


# A block with folds of one size on both sides is as high on both, so it is taken as level and the folds are not found.

def test_counterexample_folds_of_one_size_on_both_sides_are_missed():
    body = lines("a", 11)
    pair = Pair(body, body, (range(1, 2), range(9, 10)))
    assert pair.follow(0, 1 * ROW, 100.0) == 2 * ROW


# `run` refines the whole block under the middle, not the part within REACH.

def test_counterexample_a_folded_block_is_read_whole():
    def reads(count):
        body = lines("a", count)
        pair = Pair(body, body, ((), {line for line in range(count) if line % 10 > 4}))
        pair.follow(0, count * ROW / 2, 200.0)
        return pair.eds[0].rows.reads
    assert reads(4000) <= 2 * reads(400)
