"""One reading position in two texts (examples/edit_path.py), on panes made of numbers.

    .venv/bin/pytest -q tests/test_edit_path.py
"""
import random
import sys
from itertools import accumulate
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).parents[1] / 'examples'))

from edit_path import EditPath, Reading, follow, offsets   # noqa: E402
from scroll_sample import revisions   # noqa: E402

WHEEL = 40
PAIRS = 250         # Lever: random documents per random test.
GESTURES = 8        # Lever: gestures in each of them.

OLD, NEW = (text.splitlines() for text in revisions())
SAMPLE = EditPath(OLD, NEW)
PLAIN = [f'line {at}' for at in range(200)]


class Pane:
    """What edit_path.py asks of a pane. `folds` are the (first, last + 1) lines without height."""

    def __init__(self, count, folds=(), height=400, line_height=20, level=.5):
        self.count, self.line_height, self.level, self.scroll = count, line_height, level, 0.
        self.lay(folds, height)

    def lay(self, folds=None, height=None):
        """Fold or resize."""
        self.folds = self.folds if folds is None else folds
        self.height = self.height if height is None else height
        shown = [1] * self.count
        for first, last in self.folds:
            shown[first:last] = [0] * (last - first)
        self.above = [0, *accumulate(shown)]
        self.visible = [line for line in range(self.count) if shown[line]]
        self.reach = max(len(self.visible) * self.line_height - self.height, 0.)
        self.focus = self.level * self.height

    def top(self, line):
        if not self.count:
            return 0.
        whole = min(int(line), self.count - 1)
        above, below = self.above[whole:whole + 2]
        return (above + (line - whole) * (below - above)) * self.line_height

    def line(self, y):
        if not self.visible:
            return 0.
        row = min(max(y / self.line_height, 0.), len(self.visible))
        whole = min(int(row), len(self.visible) - 1)
        return self.visible[whole] + row - whole

    @property
    def reading(self):
        """The line on the focus."""
        return self.line(self.scroll + self.focus)


class Desk:
    """Two panes and their reading position, run as examples/reading_together.py does."""

    def __init__(self, path, panes):
        self.path, self.panes, self.position = path, panes, Reading()
        self.frame()

    @property
    def scrolls(self):
        return tuple(pane.scroll for pane in self.panes)

    @property
    def ends(self):
        return tuple(float(int(pane.reach)) for pane in self.panes)

    @property
    def progress(self):
        return self.position.progress

    def frame(self, wheel=0, prefer=0, over=None):
        """The editors run first: the one the wheel is `over` scrolls itself, and each stays in its reach."""
        for side, pane in enumerate(self.panes):
            pane.scroll += wheel if side == over else 0.
            pane.scroll = float(int(min(max(pane.scroll, 0.), pane.reach)))
        for pane, offset in zip(self.panes, self.position.frame(self.path, self.panes, wheel, prefer)):
            pane.scroll = offset
        return self.scrolls

    def settled(self):
        """Nothing moves in a frame without input."""
        was = self.progress, self.scrolls
        return (self.progress, self.frame()) == was and self.progress == was[0]

    def sweep(self, wheel, over=None):
        """Turn the wheel until both panes are at the end it goes to, checking every step. Yields after each."""
        goal = self.ends if wheel > 0 else (0., 0.)
        # A step moves at least one pane the whole distance, so the two together bound the count.
        for _ in range(int(sum(self.ends) / abs(wheel)) + 3):
            if self.scrolls == goal:
                return
            was = self.scrolls
            moved = [(now - before) * (1 if wheel > 0 else -1) for now, before in zip(self.frame(wheel, over=over), was)]
            assert min(moved) >= 0, (was, self.scrolls)
            assert max(moved) == abs(wheel) or max(moved) < abs(wheel) and self.scrolls == goal, (was, self.scrolls)
            assert self.settled()
            yield self.scrolls
        assert self.scrolls == goal


def sample(folds=((), ()), **look):
    return Desk(SAMPLE, [Pane(len(text), hidden, **look) for text, hidden in zip((OLD, NEW), folds)])


def chunk(kind, size):
    """The (old, new) line ranges of the sample's only chunk of this kind and size."""
    found, = [((i, j), (p, q)) for name, i, j, p, q in SAMPLE.chunks if name == kind and max(j - i, q - p) == size]
    return found


# (kind, lines, the side that is read there): the two long changes of the sample.
CHANGES = ('insert', 72, 1), ('delete', 47, 0)


def inside(kind, size, side, **look):
    """The sample with `side` read to the middle of a change, while the other waits."""
    desk = sample(**look)
    while desk.panes[side].reading < sum(chunk(kind, size)[side]) / 2:
        desk.frame(WHEEL)
    return desk


# --- the path ---

TEXTS = {
    'same': ('abcdef', 'abcdef'),
    'insert first': ('abcdef', 'XYZabcdef'),
    'insert middle': ('abcdef', 'abcXYZdef'),
    'insert last': ('abcdef', 'abcdefXYZ'),
    'delete first': ('XYZabcdef', 'abcdef'),
    'delete middle': ('abcXYZdef', 'abcdef'),
    'delete last': ('abcdefXYZ', 'abcdef'),
    'replace uneven': ('abcXdef', 'abcPQRSTdef'),
    'nothing shared': ('abc', 'VWXYZ'),
    'old empty': ('', 'abc'),
    'new empty': ('abc', ''),
    'both empty': ('', ''),
}


@pytest.mark.parametrize('old, new', TEXTS.values(), ids=TEXTS)
def test_path_goes_through_both_texts_and_back(old, new):
    path = EditPath(old, new)
    assert path.length == len(old) + len(new)
    assert path.lines(0.) == (0., 0.)
    assert path.lines(path.length) == (len(old), len(new))

    places = [step / 8 for step in range(path.length * 8 + 1)]
    lines = [path.lines(progress) for progress in places]
    for progress, both in zip(places, lines):
        assert sum(both) == pytest.approx(progress)
        for side in (0, 1):     # another place perhaps, but one where this side stands the same
            assert path.lines(path.progress(side, both[side]))[side] == pytest.approx(both[side])
    for side, text in enumerate((old, new)):
        stand = [both[side] for both in lines]
        assert stand == sorted(stand)
        wanted = [step / 8 for step in range(len(text) * 8 + 1)]
        found = [path.progress(side, line) for line in wanted]
        assert found == sorted(found)
        assert [path.lines(progress)[side] for progress in found] == pytest.approx(wanted)


# --- the wheel ---

@pytest.mark.parametrize('level', (0., .5, 1.))
def test_wheel_shows_every_line_of_both_texts(level):
    desk = sample(level=level)
    passed = [[pane.reading] for pane in desk.panes]
    for _ in desk.sweep(WHEEL):
        for pane, lines, line in zip(desk.panes, passed, SAMPLE.lines(desk.progress)):
            lines.append(pane.reading)
            if 0 < pane.scroll < pane.reach:    # the text is where the reading position says
                assert pane.reading == pytest.approx(line, abs=.51 / pane.line_height)
    for pane, lines in zip(desk.panes, passed):
        assert max(b - a for a, b in zip(lines, lines[1:])) <= WHEEL / pane.line_height + 1e-9
        assert (lines[0], lines[-1]) == (pane.line(pane.focus), pane.line(pane.reach + pane.focus))


@pytest.mark.parametrize('kind, size, side', CHANGES)
def test_one_side_waits_while_the_other_is_read(kind, size, side):
    desk = sample()
    first, last = chunk(kind, size)[side]
    seen = [(desk.panes[side].reading, at[1 - side]) for at in desk.sweep(WHEEL)]
    seen = [(line, waiting) for line, waiting in seen if first <= line <= last]
    assert len(seen) >= size * 20 // WHEEL
    assert len({waiting for _, waiting in seen}) == 1
    assert seen[0][0] - first < WHEEL / 20 and last - seen[-1][0] < WHEEL / 20


@pytest.mark.parametrize('wheel', (1, 40, 333, 100_000))
def test_both_ends_are_reached_from_either_direction(wheel):
    desk = sample()
    for turn in (wheel, -wheel, wheel):
        goal = (SAMPLE.length, *desk.ends) if turn > 0 else (0., 0., 0.)
        for _ in desk.sweep(turn):
            pass
        assert desk.scrolls == goal[1:]
        desk.frame(turn)        # more wheel stays there
        assert (desk.progress, *desk.scrolls) == goal


@pytest.mark.parametrize('old, new', (([], NEW), (OLD, []), (OLD[:5], NEW), ([], [])),
                         ids=('old empty', 'new empty', 'old fits', 'both empty'))
def test_a_text_that_needs_no_scrolling_waits(old, new):
    desk = Desk(EditPath(old, new), [Pane(len(old)), Pane(len(new))])
    for wheel in (WHEEL, -WHEEL):
        for _ in desk.sweep(wheel):
            pass


@pytest.mark.parametrize('over', (0, 1))
def test_the_pane_under_the_wheel_has_scrolled_already(over):
    """It makes no difference to where a step ends."""
    alone, under = sample(), sample()
    for wheel in (WHEEL, -WHEEL):
        assert list(under.sweep(wheel, over)) == list(alone.sweep(wheel))


@pytest.mark.parametrize('wheel', (.25, 13.7, -.25, -13.7))
def test_parts_of_a_pixel_add_up(wheel):
    desk = Desk(EditPath(PLAIN, PLAIN), [Pane(200), Pane(200)])
    for pane in desk.panes:
        pane.scroll = 1800.
    desk.frame()
    for step in range(1, 100):
        was = desk.scrolls
        assert max(abs(now - before) for now, before in zip(desk.frame(wheel), was)) <= abs(wheel) + 1
        assert desk.scrolls == pytest.approx((1800 + step * wheel,) * 2, abs=1.)


# --- the way back ---

@pytest.mark.parametrize('kind, size, side', CHANGES)
def test_reversal_inside_a_change_retraces_the_way(kind, size, side):
    desk = sample()
    way = [desk.scrolls]
    while desk.panes[side].reading < sum(chunk(kind, size)[side]) / 2:
        way.append(desk.frame(WHEEL))
    assert [desk.scrolls] + [desk.frame(-WHEEL) for _ in way[1:]] == way[::-1]


def there_and_back(desk, trips=1):
    """Wheel down to the last whole step, then as many steps up, `trips` times. Returns how far a pane was at most
    from where it stood at the same step of the first way down."""
    way = [desk.scrolls]
    while way[-1] != desk.ends:
        way.append(desk.frame(WHEEL))
    way = way[:-1] or way       # the last step is cut short by the end
    desk.frame(-100_000)
    for _ in way[1:]:
        desk.frame(WHEEL)
    off = 0
    for trip in range(trips * 2 - 1):
        turn = 1 if trip % 2 else -1
        for want in (way[1:] if turn > 0 else way[-2::-1]):
            off = max(off, *(abs(now - before) for now, before in zip(desk.frame(turn * WHEEL), want)))
    return off


def test_the_way_back_is_the_same_when_changes_are_a_step_apart():
    chance = random.Random(5)
    for _ in range(60):
        old, new = [], []
        for part in range(chance.randint(2, 6)):
            same = [f'same {part} {at}' for at in range(chance.randint(WHEEL // 20 + 1, 25))]
            old += same + [f'old {part} {at}' for at in range(chance.choice((0, 0, 1, 4, 30)))]
            new += same + [f'new {part} {at}' for at in range(chance.choice((0, 0, 1, 4, 30)))]
        assert there_and_back(Desk(EditPath(old, new), [Pane(len(old), height=120), Pane(len(new), height=120)])) <= 1


def test_the_way_back_is_never_a_step_off_and_does_not_drift():
    """Where one side's change follows the other's within a step, that step may stop at another place on the way
    back: one pane goes the whole distance from either."""
    chance = random.Random(6)
    assert max(there_and_back(Desk(*any_pair(chance)), trips=2) for _ in range(120)) <= WHEEL


# --- a pane that moves by itself ---

@pytest.mark.parametrize('leader', (0, 1))
def test_a_jump_brings_the_other_side_level(leader):
    desk = sample()
    pane, other = desk.panes[leader], desk.panes[1 - leader]
    stops = list(range(0, int(pane.reach) + 1, 7)) + [pane.reach]
    random.Random(1).shuffle(stops)
    level = 0
    for stop in stops:
        pane.scroll = float(stop)
        line = pane.reading
        desk.frame(prefer=1 - leader)       # the only one that moved leads
        assert pane.scroll == stop
        assert desk.settled()
        for kind, i, j, p, q in SAMPLE.chunks:
            first, last = ((i, j), (p, q))[leader]
            if kind == 'equal' and first + .1 < line < last - .1 and 0 < stop < pane.reach and 0 < other.scroll < other.reach:
                level += 1
                assert other.reading == pytest.approx(line + (p - i) * (1 - 2 * leader), abs=1.01 / 20)
    assert level > 100


@pytest.mark.parametrize('kind, size, side', CHANGES)
def test_a_leader_with_nothing_to_show_leaves_the_other_alone(kind, size, side):
    for share in (.1, .5, .9):
        desk = sample()
        waiting, reading = desk.panes[1 - side], desk.panes[side]
        seam, (first, last) = chunk(kind, size)[1 - side][0], chunk(kind, size)[side]
        waiting.scroll = waiting.top(seam) - waiting.focus
        reading.scroll = float(round(reading.top(first + share * (last - first)) - reading.focus))
        was = desk.scrolls
        assert offsets(SAMPLE, desk.panes, follow(SAMPLE, desk.panes, 1 - side)) == list(was)
        assert desk.frame(prefer=1 - side) == was


@pytest.mark.parametrize('prefer', (0, 1))
def test_the_preferred_pane_leads_when_both_moved(prefer):
    desk = Desk(EditPath(PLAIN, PLAIN), [Pane(200), Pane(200)])
    desk.panes[0].scroll, desk.panes[1].scroll = 700., 1100.
    assert desk.frame(prefer=prefer) == ((700., 700.), (1100., 1100.))[prefer]
    assert desk.settled()


@pytest.mark.parametrize('wheel', (WHEEL, -WHEEL))
def test_wheel_after_a_jump_goes_the_wheel_distance(wheel):
    """Wherever a jump leaves the reading position, the next steps are as long as any other."""
    wrong = []
    for leader in (0, 1):
        for stop in range(500, 1500, 9):
            for start in (0, 100_000):
                desk = sample()
                desk.frame(start)
                desk.panes[leader].scroll = float(stop)
                was = desk.frame()
                moved = max(abs(now - before) for now, before in zip(desk.frame(wheel), was))
                if moved != abs(wheel):
                    wrong.append((leader, start, stop, moved))
    assert not wrong, f'{len(wrong)} of 448, (leader, start, scroll, moved): {wrong[:4]}'


@pytest.mark.parametrize('wheel', (WHEEL, -WHEEL))
@pytest.mark.parametrize('leader', (0, 1))
def test_a_jump_wins_over_the_wheel_of_its_frame(leader, wheel):
    for stop in (300., 1200., 2400.):
        jumped, turned = sample(), sample()
        for desk, turn in ((jumped, 0), (turned, wheel)):
            desk.panes[leader].scroll = stop
            desk.frame(turn, prefer=1 - leader)
        assert turned.scrolls == jumped.scrolls
        assert turned.panes[leader].scroll == stop


def test_untied_panes_go_their_own_ways_until_tied_again():
    desk = inside(*CHANGES[0])
    desk.position.tied = False
    assert desk.frame(WHEEL, over=1) == (500., desk.panes[1].scroll)
    desk.panes[0].scroll, desk.panes[1].scroll = 1500., 3100.
    assert desk.frame() == desk.frame(prefer=1) == (1500., 3100.)
    desk.position.tied = True
    assert desk.frame(prefer=1)[1] == 3100.         # the pane being worked in stays, the other comes level
    assert desk.settled()
    was = desk.scrolls
    assert max(now - before for now, before in zip(desk.frame(-WHEEL), was)) == -0. or \
        min(now - before for now, before in zip(desk.scrolls, was)) == -WHEEL


# --- an edit ---

def edit(desk, side, texts):
    """`side` now holds other text: a new path, while its pane still scrolls to the same pixel."""
    pane = desk.panes[side]
    desk.panes[side] = Pane(len(texts[side]), pane.folds, pane.height, pane.line_height, pane.level)
    desk.panes[side].scroll = pane.scroll
    desk.path = EditPath(*texts)


@pytest.mark.parametrize('wheel', (0, WHEEL))
@pytest.mark.parametrize('side', (0, 1))
@pytest.mark.parametrize('prefer', (0, 1))
def test_an_edit_above_moves_only_the_pane_that_is_not_preferred(prefer, side, wheel):
    """Either pane could stay, at the same distance for the other: the one with the caret does."""
    texts = [PLAIN, PLAIN]
    texts[side] = PLAIN[:10] + ['typed'] * 6 + PLAIN[10:]
    for stop in range(700, 1400, 37):
        desk = Desk(EditPath(PLAIN, PLAIN), [Pane(200), Pane(200)])
        desk.panes[0].scroll = float(stop)
        desk.frame()
        edit(desk, side, texts)
        desk.frame(wheel, prefer)
        assert desk.panes[prefer].scroll == stop
        assert desk.panes[1 - side].reading == pytest.approx(desk.panes[side].reading - 6, abs=1.01 / 20)
        assert desk.settled()


@pytest.mark.parametrize('side', (0, 1))
def test_an_edit_never_moves_the_pane_it_is_made_in(side):
    """Also where that pane waits: the other then leaves the insertion it was in (a known cost)."""
    desk = inside(*CHANGES[0])
    was, texts = desk.scrolls, [OLD, NEW]
    texts[side] = texts[side][:3] + ['typed'] + texts[side][3:]
    edit(desk, side, texts)
    assert desk.frame(prefer=side)[side] == was[side]
    assert desk.settled()


# --- folds and layout ---

FOLDS = {
    'old': (((40, 60),), ()),
    'new': ((), ((50, 90),)),
    'same lines': (((12, 30),), ((13, 31),)),
    'different lines': (((40, 60), (100, 120)), ((20, 80), (150, 151))),
    'whole insertion': ((), (chunk('insert', 72)[1],)),
    'first and last lines': (((0, 8), (len(OLD) - 9, len(OLD))), ((0, 3), (len(NEW) - 30, len(NEW)))),
    'nearly all of one': (((1, len(OLD)),), ()),
}


@pytest.mark.parametrize('folds', FOLDS.values(), ids=FOLDS)
def test_folds_take_no_wheel_and_hide_nothing_else(folds):
    desk = sample(folds)
    for wheel in (WHEEL, -WHEEL):
        for _ in desk.sweep(wheel):
            pass


@pytest.mark.parametrize('folds', FOLDS.values(), ids=FOLDS)
def test_a_jump_across_folds_keeps_the_leader(folds):
    desk, chance = sample(folds), random.Random(2)
    for _ in range(60):
        leader = chance.randrange(2)
        desk.panes[leader].scroll = stop = float(chance.randint(0, int(desk.panes[leader].reach)))
        desk.frame(prefer=1 - leader)
        assert desk.panes[leader].scroll == stop
        assert desk.settled()


def test_a_folded_side_waits_while_the_other_reads_the_lines():
    first, last = 40, 60
    desk = sample((((first, last),), ()))
    shift = next(p - i for kind, i, j, p, q in SAMPLE.chunks if kind == 'equal' and i <= first and last <= j)
    held = {old for old, _ in desk.sweep(WHEEL) if first + shift <= desk.panes[1].reading <= last + shift}
    assert len(held) == 1


@pytest.mark.parametrize('change, side, fold', (
    (CHANGES[0], 0, (10, 20)),
    (CHANGES[1], 1, (100, 110)),
    (CHANGES[1], 1, (100, 145)),        # its scroll is past the reach the fold leaves: the editor pulls it in
    (CHANGES[0], 1, chunk('insert', 72)[1]),
    (CHANGES[1], 0, chunk('delete', 47)[0]),
), ids=('old waits', 'new waits', 'new waits near its end', 'the insertion being read', 'the deletion being read'))
def test_a_fold_leaves_its_own_pane_alone(change, side, fold):
    """The other pane comes level with it, also out of a change it was reading (a known cost)."""
    desk = inside(*change)
    was = desk.scrolls[side]
    desk.panes[side].lay(folds=(fold,))
    assert desk.frame(prefer=side)[side] == min(was, float(int(desk.panes[side].reach)))
    assert desk.settled()
    was = desk.scrolls[side]
    desk.panes[side].lay(folds=())
    assert desk.frame(prefer=side)[side] == was
    assert desk.settled()


@pytest.mark.parametrize('change', CHANGES, ids=('insertion', 'deletion'))
def test_a_resize_keeps_the_place_inside_a_change(change):
    """A pixel per frame, out and back: the line on the focus stays, so the text moves with the focus and no more."""
    desk = inside(*change)
    start, progress, lines = desk.scrolls, desk.progress, [pane.reading for pane in desk.panes]
    for height in (*range(401, 700), *range(700, 90, -1), *range(90, 401)):
        was = desk.scrolls
        for pane in desk.panes:
            pane.lay(height=height)
        desk.frame()
        assert max(abs(now - before) for now, before in zip(desk.scrolls, was)) <= 1, height
        for pane, line in zip(desk.panes, lines):
            assert pane.reading == pytest.approx(line, abs=1.01 / 20), height
    assert (desk.scrolls, desk.progress) == (start, progress)


def test_a_resize_at_the_end_stays_in_reach_without_a_jump():
    desk = sample()
    desk.frame(100_000)
    for height in (*range(401, 700), *range(700, 90, -1)):
        was = desk.scrolls
        for pane in desk.panes:
            pane.lay(height=height)
        desk.frame()
        assert max(abs(now - before) for now, before in zip(desk.scrolls, was)) <= 1, height


@pytest.mark.parametrize('height', (400.25, 400.5, 400.75))
def test_offsets_stay_in_reach_of_a_pane_of_broken_height(height):
    desk = sample(height=height)
    desk.frame(100_000)
    assert desk.scrolls == desk.ends and desk.progress == SAMPLE.length
    assert desk.settled()


# --- anything ---

def any_pair(chance):
    """Two versions of a text and their panes, with folds on neither, one or both."""
    old = [chance.choice(('', 'end', f'line {at}')) for at in range(chance.randint(0, 90))]
    new = any_edit(chance, old, chance.randint(0, 4))
    height, level = chance.randint(60, 500), chance.choice((0., .3, .5, 1.))
    return EditPath(old, new), [Pane(len(text), any_folds(chance, len(text)), height, chance.randint(12, 24), level)
                                for text in (old, new)]


def any_edit(chance, text, times):
    text = text[:]
    for _ in range(times):
        at = chance.randint(0, len(text))
        text[at:at + chance.choice((0, 0, 1, 5, 30))] = [f'new {chance.random()}' for _ in range(chance.choice((0, 1, 3, 30)))]
    return text


def any_folds(chance, count):
    folds = []
    for _ in range(chance.choice((0, 0, 1, 3))):
        first = chance.randint(0, count)
        folds.append((first, min(first + chance.randint(1, 25), count)))
    return folds


def any_gestures(seed):
    """Yields (desk, gesture, wheel, side, scrolls before) after every gesture."""
    chance = random.Random(seed)
    for _ in range(PAIRS):
        desk = Desk(*any_pair(chance))
        for _ in range(GESTURES):
            wheel, side = 0, chance.randrange(2)
            gesture = chance.choice(('wheel', 'wheel', 'wheel', 'jump', 'jump', 'layout'))
            if gesture == 'wheel':
                wheel = chance.choice((-1, 1)) * chance.choice((1, 40, 40, chance.randint(1, 900)))
            elif gesture == 'jump':
                desk.panes[side].scroll = float(chance.randint(0, int(desk.panes[side].reach)))
            else:
                desk.panes[side].lay(any_folds(chance, desk.panes[side].count))
                height = chance.randint(60, 500)
                for pane in desk.panes:
                    pane.lay(height=height)
            was = desk.scrolls
            desk.frame(wheel, prefer=1 - side, over=chance.choice((None, side)))
            yield desk, gesture, wheel, side, was


def test_any_gestures_stay_in_range_and_settle():
    for desk, gesture, wheel, side, was in any_gestures(3):
        assert 0 <= desk.progress <= desk.path.length
        for pane in desk.panes:
            assert 0 <= pane.scroll <= pane.reach and pane.scroll == int(pane.scroll)
        if gesture == 'jump':
            assert desk.scrolls[side] == was[side]
        assert desk.settled()


def test_any_wheel_step_goes_the_wheel_distance():
    wrong, steps = [], 0
    for desk, gesture, wheel, side, was in any_gestures(4):
        if wheel:
            steps += 1
            moved = [(now - before) * (1 if wheel > 0 else -1) for now, before in zip(desk.scrolls, was)]
            end = desk.ends if wheel > 0 else (0., 0.)
            if min(moved) < 0 or max(moved) > abs(wheel) or max(moved) < abs(wheel) and desk.scrolls != end:
                wrong.append((wheel, was, desk.scrolls))
    assert not wrong, f'{len(wrong)} of {steps} steps, (wheel, before, after): {wrong[:4]}'


def test_any_edit_leaves_one_pane_where_it_is():
    chance = random.Random(7)
    for _ in range(PAIRS):
        old = [f'line {at}' for at in range(chance.randint(30, 90))]
        texts = [old, any_edit(chance, old, 2)]
        desk = Desk(EditPath(*texts), [Pane(len(text), height=200) for text in texts])
        desk.frame(chance.randint(1, 1500))
        side = chance.randrange(2)
        texts[side] = any_edit(chance, texts[side], 1)
        edit(desk, side, texts)
        was = tuple(min(now, end) for now, end in zip(desk.scrolls, desk.ends))
        now = desk.frame(prefer=side)
        assert now[0] == was[0] or now[1] == was[1]
        assert desk.settled()
