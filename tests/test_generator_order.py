"""A generator may consume the same iterator as its parent, in either column."""
import sys

import pytest
from test_derivatives_plan import scene

from meltygui import Source, derivatives
from meltygui.model import origin_model

pytestmark = pytest.mark.skipif(not hasattr(sys, 'monitoring'), reason='Recording needs Python 3.12')


@pytest.mark.parametrize('mode', ['shared', 'equal', 'different'])
@pytest.mark.parametrize('statement, owner', [
    ('_, gain = next(zip(it, (x for x in it)))', 1),
    ('_, gain = next(zip((x for x in it), it))', 1),
    ('for _, gain in zip(it, (x for x in it)): break', 1),
    ('rows = list(zip(it, (x for x in it))); gain = rows[-1][1]', 5),
    ('_, (gain, _) = next(zip(it, zip((x for x in it), it)))', 1),
    ('rows = tuple(enumerate(zip(it, (x for x in it)), 8)); gain = rows[1][1][0]', 2),
    ('g = (x for x in it); rows = list(zip(it, g, g)); gain = rows[-1][2]', 5),
    ('rows = list(zip(it, (x for i, x in enumerate(it) if i % 2))); gain = rows[0][1]', 2),
])
def test_interleaved_pulls(tmp_path, statement, owner, mode):
    """Any grouping of the rows works. Only the slot actually read may change."""
    path = tmp_path / 'consumer.py'
    total = scene(path, f"""
        def total(levels):
            it = iter(levels)
            {statement}
            return gain * 4
    """)['total']
    _ = Source(path).tree
    levels = [5.] * 6 if mode == 'shared' else [
        float('5') if mode == 'equal' or i == owner else 3. for i in range(6)
    ]
    expected = levels.copy()
    fields = derivatives(total, levels)
    assert fields['return'] == 20.
    for goal in (24., 20.):
        fields.assign('return', goal, through='gain')
        expected[owner] = goal / 4.
        assert levels == expected
        assert fields['return'] == total(levels) == goal


@pytest.mark.parametrize('columns', ['(), stream', 'stream, ()'])
def test_strict_zip_consumes_the_extra_generator_row(tmp_path, columns):
    """Either side can end first. The later read must follow the one consumed by strict zip."""
    path = tmp_path / 'strict.py'
    total = scene(path, f"""
        def total(levels):
            it = iter(levels)
            stream = (x for x in it)
            try:
                list(zip({columns}, strict=True))
            except ValueError:
                pass
            gain = next(it)
            return gain * 4
    """)['total']
    _ = Source(path).tree
    levels = [5.] * 2
    fields = derivatives(total, levels)
    fields.assign('return', 24., through='gain')
    assert levels == [5., 6.]
    assert fields['return'] == total(levels) == 24.


def test_yield_and_resume_keep_user_effects_once(tmp_path):
    """A generator may suspend or close early. Only the two requested rows may run."""
    calls = []
    path = tmp_path / 'producer.py'
    total = scene(path, """
        def emit(it):
            for value in it:
                calls.append(value)
                yield value
            raise AssertionError('unrequested pull')

        def total(levels):
            it = iter(levels)
            pairs = zip(it, emit(it))
            next(pairs)
            _, gain = next(pairs)
            return gain * 4
    """, calls=calls)['total']
    _ = Source(path).tree
    levels = [1., 2., 3., 5.]
    fields = derivatives(total, levels)
    fields.assign('return', 24., through='gain')
    assert levels == [1., 2., 3., 6.] and calls == [2., 5.]
    fields.assign('return', 20., through='gain')
    assert levels == [1., 2., 3., 5.] and calls == [2., 5.]
    assert not origin_model._active
