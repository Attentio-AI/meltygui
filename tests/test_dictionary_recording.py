"""A recording must track overwrites without re-running user key methods."""
import sys

import pytest
from test_derivatives_plan import scene

from meltygui import Source, derivatives


pytestmark = pytest.mark.skipif(not hasattr(sys, 'monitoring'), reason='Recording needs Python 3.12')


@pytest.mark.parametrize('key', [0, 'slot', ('slot', 0)])
def test_overwrite_follows_the_last_store(tmp_path, key):
    """Any representation of a reused table works if only the new input receives both edits."""
    path = tmp_path / 'slots.py'
    total = scene(path, """
        def total(rows, levels, key):
            rows[key] = levels[0]
            rows['tail'] = 0.
            rows[key] = levels[1]
            gain = rows[key]
            return gain * 4
    """)['total']
    _ = Source(path).tree
    levels = [5.] * 2
    rows = {key: 0., 'tail': 0., (1.25, b'unrelated'): None}
    fields = derivatives(total, rows, levels, key)
    for goal in (24., 20.):
        fields.assign('return', goal, through='gain')
        assert levels == [5., goal / 4]
        assert fields['return'] == total(rows, levels, key) == goal


def test_new_custom_key_does_not_repeat_hash_or_equality(tmp_path):
    """The result may be observed or editable, but Python alone decides which key matches."""
    calls = []

    class Key(str):
        def __hash__(self):
            calls.append('hash')
            return hash(0)

        def __eq__(self, other):
            calls.append('compare')
            return False

    path = tmp_path / 'collision.py'
    total = scene(path, """
        def total(rows, custom):
            rows['plain'] = 3
            rows[custom] = 4
            rows[0] = 1 + rows['plain']
            return rows[0]
    """)['total']
    _ = Source(path).tree
    key = Key('custom')
    expected = total({}, key)
    ordinary = calls.copy()
    calls.clear()
    fields = derivatives(total, {}, key)
    assert fields['return'] == expected == 4
    assert calls == ordinary


@pytest.mark.parametrize('previous', [False, True])
@pytest.mark.parametrize('refresh', [False, True])
def test_only_a_fresh_store_can_prove_the_overwritten_owner(tmp_path, previous, refresh):
    """An unknown write can decline the edit or recover its true source. A fresh store must work."""
    path = tmp_path / 'replace.py'
    total = scene(path, f"""
        from operator import setitem

        def total(rows, levels):
            {'rows["slot"] = levels[0]' if previous else ''}
            alias = rows
            setitem(alias, 'slot', levels[1])
            {'alias["slot"] = levels[1]' if refresh else ''}
            gain = rows['slot']
            return gain * 4
    """)['total']
    _ = Source(path).tree
    levels = [5.] * 2
    rows = {}
    fields = derivatives(total, rows, levels)
    assert fields['return'] == 20.
    try:
        fields.assign('return', 24., through='gain')
    except (KeyError, ValueError):
        assert not refresh
        assert levels == [5., 5.] and rows == {'slot': 5.}
    else:
        assert levels == [5., 6.]
        assert fields['return'] == total(rows, levels) == 24.


def test_new_key_after_a_miss(tmp_path):
    """A previously missing key can be added via any alias and retains that write."""
    path = tmp_path / 'insert.py'
    total = scene(path, """
        def total(rows, levels):
            alias = rows
            previous = rows.get('slot', levels[0])
            alias['slot'] = levels[1]
            gain = rows.get('slot', previous)
            return gain * 4
    """)['total']
    _ = Source(path).tree
    levels = [5.] * 2
    rows = {}
    fields = derivatives(total, rows, levels)
    fields.assign('return', 24., through='gain')
    assert levels == [5., 6.] and fields['return'] == total(rows, levels) == 24.
