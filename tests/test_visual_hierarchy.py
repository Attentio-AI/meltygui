"""Same offline update used by the layout and sequence scorers."""
from pathlib import Path
from runpy import run_path

import pytest

pytestmark = pytest.mark.style_internal  # update() wraps the binding's private imgui.core._visual_groups

update = run_path(str(Path(__file__).parents[1] / 'tools' / 'visual_hierarchy.py'))['update']


def line(y, x=10, width=120):
    return 'text', x, y, x + width, y + 16


def groups(state):
    return {frozenset(g) for g in state['groups']}


def test_one_transition_from_empty_and_back():
    empty, result = update({}, {})
    assert not result
    layout = {i: line(y) for i, y in enumerate((0, 20, 62, 82))}
    initial, _ = update(empty, layout)
    assert groups(initial) == {frozenset((0, 1)), frozenset((2, 3))}
    assert update(initial, {})[0] is initial
    merged, _ = update(initial, {2: line(40), 3: line(60)})
    assert not groups(merged)
    restored, _ = update(merged, layout)
    assert groups(initial) == groups(restored)
    assert not update(initial, dict.fromkeys(layout))[1]


def test_repetition_with_and_without_painted_cards():
    for painted in (True, False):
        leaves = {}
        for i in range(3):
            y = i * 80
            leaves[i, 'icon'] = 'image', 0, y, 50, y + 60
            if painted:
                leaves[i, 'card'] = 'fill', 60, y, 250, y + 60
            leaves[i, 'title'] = line(y+3, 65)
            leaves[i, 'project'] = line(y+28, 65, 60)
            leaves[i, 'time'] = line(y+28, 135, 30)
        state, _ = update({}, leaves)
        backwards, _ = update({}, dict(reversed(leaves.items())))
        assert groups(state) == groups(backwards)
        for i in range(3):
            row = frozenset(k for k in leaves if k[0] == i)
            assert row in groups(state)
            assert row - {(i, 'icon')} in groups(state)
            assert frozenset(((i, 'project'), (i, 'time'))) in groups(state)


def test_a_graphic_participates_in_the_metadata_line():
    _, grouped = update({}, {
        'card': ('fill', 0, 0, 300, 74),
        'title': line(4),
        'provider': ('image', 10, 38, 22, 50),
        'usage': ('graphic', 29, 38, 41, 50),
        'time': line(36, 50, 80)
    })
    assert frozenset(('provider', 'usage', 'time')) in map(frozenset, grouped)


def test_small_gap_changes_preserve_a_break_until_the_lines_close():
    previous, _ = update({}, {i: line(y) for i, y in enumerate((0, 20, 48, 68))})
    assert len(groups(previous)) == 2
    near, _ = update(previous, {2: line(46), 3: line(66)})
    assert groups(near) == groups(previous)
    closed, _ = update(near, {2: line(40), 3: line(60)})
    assert not groups(closed)
