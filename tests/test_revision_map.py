"""The scroll map between two revisions stays exact, ordered and reversible in either direction."""
import random
from pathlib import Path
from runpy import run_path

import pytest

module = run_path(str(Path(__file__).parents[1] / 'examples' / 'revision_map.py'))
Alignment, revisions, BORROW = module['Alignment'], module['revisions'], module['BORROW']


def text(*lines):
    return ''.join(f'{line}\n' for line in lines)


def lines(name, n):
    return [f'{name} {i}' for i in range(n)]


def random_pair(seed):
    rng = random.Random(seed)
    old = [rng.choice(['', 'pass', f'line {i}']) for i in range(rng.randrange(60))]
    new = old[:]
    for n in range(rng.randrange(1, 7)):
        at = rng.randrange(len(new) + 1)
        new[at:at + rng.choice([0, 1, 5, 30])] = lines(f'edit {n}', rng.choice([0, 1, 5, 80]))
    return text(*old), text(*new)


A, B, C = lines('a', 20), lines('b', 20), lines('c', 72)
CASES = {
    'sample': revisions(),
    'same': (text(*A), text(*A)),
    'both empty': ('', ''),
    'from empty': ('', text(*C)),
    'to empty': (text(*C), ''),
    'nothing shared': (text(*A), text(*C)),
    'insert at start': (text(*A), text(*C, *A)),
    'insert at end': (text(*A), text(*A, *C)),
    'delete at start': (text(*C, *A), text(*A)),
    'delete at end': (text(*A, *C), text(*A)),
    'one line between inserts': (text('x'), text(*C, 'x', *B)),
    'insert then delete, one line apart': (text(*A, 'x', *B, *A), text(*A, *C, 'x', *A)),
    'no final newline': ('a\nb', 'a\nnew\nb'),
    **{f'random {seed}': random_pair(seed) for seed in range(40)},
}


@pytest.fixture(params=CASES, scope='module')
def pair(request):
    old, new = CASES[request.param]
    return Alignment(old, new), [len(t.removesuffix('\n').split('\n')) for t in (old, new)]


@pytest.mark.parametrize('side', [0, 1])
def test_ordered_and_reversible(pair, side):
    align, counts = pair
    positions = [i / 16 for i in range(-32, counts[side] * 16 + 33)]
    mapped = [align.map(side, pos) for pos in positions]
    # The steepest crossing fits a whole file into half a line, so no step may shrink further.
    least = 1 / 16 / (2 * max(counts) + 2)
    assert all(b - a >= least for a, b in zip(mapped, mapped[1:]))
    assert [align.map(1 - side, pos) for pos in mapped] == pytest.approx(positions, abs=1e-9)


@pytest.mark.parametrize('side', [0, 1])
def test_ends_meet_and_continue_line_for_line(pair, side):
    align, counts = pair
    assert align.map(side, 0) == 0
    assert align.map(side, counts[side]) == counts[1 - side]
    assert align.map(side, -2.5) == -2.5
    assert align.map(side, counts[side] + 2.5) == counts[1 - side] + 2.5


def test_level_lines_beyond_the_transitions_are_exact(pair):
    align, _ = pair
    blocks = align.blocks
    gaps = [b for b in blocks if b[2] - b[1] != b[4] - b[3]]
    reach = [min(BORROW, abs((b[2] - b[1]) - (b[4] - b[3]))) for b in gaps]
    for _, i1, i2, j1, j2 in (b for b in blocks if b not in gaps):
        for i in range(i1, i2 + 1):
            if all(i <= g[1] - r or i >= g[2] + r for g, r in zip(gaps, reach)):
                assert align.map(0, i) == j1 + i - i1
                assert align.map(1, j1 + i - i1) == i


def test_sample_transitions():
    align = Alignment(*revisions())
    assert [b for b in align.blocks if b[0] in ('insert', 'delete')] == [
        ('insert', 35, 35, 36, 108), ('delete', 76, 123, 149, 149)]
    # The insertion point sits level with the middle of the inserted lines, likewise for the deletion.
    assert align.map(0, 35) == 72 and align.map(1, 72) == 35
    assert align.map(1, 149) == 99.5 and align.map(0, 99.5) == 149
    assert [align.map(0, i) for i in (29, 41, 70, 129)] == [30, 114, 143, 155]
    # One added line only disturbs its own neighbours.
    assert [align.map(0, i) for i in (6, 9, 10)] == [6, 10, 11]


def test_switching_sides_mid_transition_keeps_the_place():
    align, rng = Alignment(*revisions()), random.Random(1)
    pos, track = [29.0, align.map(0, 29.0)], 0.0
    for _ in range(2000):
        side, step = rng.randrange(2), rng.uniform(-3, 3)
        before = pos[:]
        for delta in (step, -step):
            pos[side] += delta
            pos[1 - side] = align.map(side, pos[side])
        track = max(track, abs(pos[0] - before[0]), abs(pos[1] - before[1]))
        pos[side] = min(max(pos[side] + step, 0), 169)
        pos[1 - side] = align.map(side, pos[side])
    assert track < 1e-9


def test_repeated_lines_in_long_files_still_match():
    old = lines('x', 150) + ['', 'pass'] * 150
    align = Alignment(text(*old), text('new', *old))
    assert align.blocks == [('insert', 0, 0, 0, 1), ('equal', 0, 450, 1, 451)]


def test_only_newlines_split_lines():
    assert Alignment('a\x0cb\u2028c\nd\n', 'a\x0cb\u2028c\nd\n').blocks == [('equal', 0, 2, 0, 2)]
