"""Every case edits the caller's second slot, even when both slots hold one float."""
import gc
import sys
from types import SimpleNamespace
from weakref import ref

import pytest
from test_derivatives_plan import scene

from meltygui import Source, derivatives
from meltygui.model import origin_model

recording = pytest.mark.skipif(not hasattr(sys, 'monitoring'), reason='Instruction monitoring needs Python 3.12')


def round_trip(fields, levels, key='return'):
    assert fields[key] == 20.
    for goal in (24., 20.):
        fields.assign(key, goal, through='gain')
        assert fields[key] == pytest.approx(goal)
        assert levels == [5., pytest.approx(goal / 4)]


@recording
@pytest.mark.parametrize('body', [
    'for _, gain in reversed(list(zip("ab", levels))): break',
    'for _, gain in reversed(list(enumerate(levels))): break',
    'pair = [levels[0], levels[1]]; gain = pair[1]',
    'it = iter(levels); alias = it; gain = next(zip(it, alias))[1]',
    'copy = list(levels); copy[:1] = copy[1:]; gain = copy[0]',
    'first, *rest = tuple(levels); rest.append(first); gain = rest[0]',
    'it = iter(levels); list(zip(it, [])); gain = next(it)',
    'rows = list(levels); alias = rows; alias[0] = rows[-1]; gain = rows[0]',
    'rows = levels.copy(); saved = rows[:]; rows.clear(); gain = saved[1]',
    'index = 1; gain = next(v for i, v in enumerate(levels) if i == index)',
    'first, second = levels; gain = second',
])
def test_composed_edit(tmp_path, body):
    """Equivalent syntax may yield different intermediate names. The original slot must change."""
    path = tmp_path / 'pair.py'
    total = scene(path, f"""
        def total(levels):
            {body}
            return gain * 4
    """)['total']
    _ = Source(path).tree
    levels = [5.] * 2
    before = path.read_text()
    fields = derivatives(total, levels)
    for goal in (24., 20.):
        fields.assign('return', goal, through='gain')
        assert levels == [5., goal / 4]
        assert fields['return'] == total(levels) == goal
    assert path.read_text() == before


@recording
def test_failure_does_not_commit_a_store_or_restart_a_pull(tmp_path):
    """Any exception representation is fine. Only the successful pull of the second slot counts."""
    path = tmp_path / 'cursor.py'
    total = scene(path, """
        def total(levels):
            rows = list(levels)
            try:
                rows[9] = levels[0]
            except IndexError:
                pass
            cursor = iter(rows)
            try:
                list(zip(cursor, (), strict=True))
            except ValueError:
                pass
            gain = next(cursor)
            return gain * 4
    """)['total']
    _ = Source(path).tree
    levels = [5.] * 2
    round_trip(derivatives(total, levels), levels)


@recording
def test_getter_uses_one_real_call_and_rejects_a_replacement(tmp_path):
    """A fresh lookup can bind the new owner. A retained calculation may only edit the original path."""
    calls = []
    path = tmp_path / 'channel.py'
    app = scene(path, """
        class Channel:
            @property
            def current(self):
                calls.append(1)
                return self.levels[1]

        def total(channel):
            gain = channel.current
            return gain * 4
    """, calls=calls)
    _ = Source(path).tree
    channel = app['Channel']()
    original = channel.levels = [5.] * 2
    held = derivatives(app['total'], channel)
    round_trip(held, original)
    assert calls == [1]
    channel.levels = original.copy()
    with pytest.raises(ValueError):
        held.assign('return', 24., through='gain')
    assert calls == [1] and original == channel.levels == [5., 5.]

def test_list_read_in_late_scope(tmp_path):
    """Either list or tuple syntax can carry the same read to the caller."""
    path = tmp_path / 'pair.py'
    total = scene(path, """
        def total(levels):
            pair = [levels[0], levels[1]]
            gain = pair[1]
            answer = gain * 4
            return derivatives()
    """)['total']
    _ = Source(path).tree
    state = SimpleNamespace(levels=[5.] * 2)
    round_trip(total(state.levels), state.levels, 'answer')


@recording
@pytest.mark.parametrize('order', ['rows.sort(key=rank)', 'rows = sorted(rows, key=rank)'])
def test_observe_the_actual_keys(tmp_path, order):
    """Any mechanism may establish the permutation if each real key is called only once."""
    path = tmp_path / 'keys.py'
    calls = []
    total = scene(path, f"""
        def rank(x):
            calls.append(x)
            return -len(calls)

        def total(levels):
            rows = levels.copy()
            {order}
            gain = rows[0]
            return gain * 4
    """, calls=calls)['total']
    _ = Source(path).tree
    levels = [5.] * 2
    round_trip(derivatives(total, levels), levels)
    assert calls == [5., 5.]


@recording
def test_unobserved_permutation_cannot_write_a_copy(tmp_path):
    """An opaque comparison may leave the value visible or unavailable."""
    path = tmp_path / 'native.py'
    total = scene(path, """
        def total(levels):
            rows = sorted(levels, key=abs)
            gain = rows[1]
            return gain * 4
    """)['total']
    _ = Source(path).tree
    levels = [5.] * 2
    fields = derivatives(total, levels)
    try:
        fields.assign('return', 24., through='gain')
    except (KeyError, ValueError):
        assert levels == [5., 5.]
    assert fields['return'] == total(levels)


@recording
def test_suspended_producer_releases_frames(tmp_path):
    """An unconsumed suffix may be arbitrarily long. Never request its first value."""
    calls, locals_ = [], []
    path = tmp_path / 'producer.py'
    total = scene(path, """
        class Temporary:
            pass

        def stream(levels):
            sentinel = Temporary()
            locals_.append(ref(sentinel))
            for index, value in enumerate(levels):
                calls.append(index)
                yield value
            raise AssertionError('unrequested third pull')

        def total(levels):
            rows = stream(levels)
            next(rows)
            gain = next(rows)
            return gain * 4
    """, calls=calls, locals_=locals_, ref=ref)['total']
    _ = Source(path).tree
    levels = [5.] * 2
    fields = derivatives(total, levels)
    round_trip(fields, levels)
    assert calls == [0, 1]
    gc.collect()
    assert locals_[0]() is None
    assert not origin_model._active
