"""An argument must keep the origin of the value Python actually supplied."""
import sys
from types import SimpleNamespace

import pytest

from meltygui import Source, derivatives
from meltygui.model.source_file_model import flush
from test_derivatives_plan import scene


@pytest.mark.parametrize('record', [True, False])
@pytest.mark.parametrize('read, call', [
    ('args[-1]', "relay(levels['left'], levels['right'])"),
    ("kw['x']", "relay(x=levels['right'])"),
    ("kw['x']", "relay(levels['left'], x=levels['right'])"),
    ("kw['data']['right']", 'relay(data=levels)'),
    ("args[0]['right']", 'relay(5., levels)'),
])
def test_variadic_read_reaches_the_external_slot(tmp_path, record, read, call):
    """Any additional parameter labels are fine. The right slot owns both directions."""
    if record and not hasattr(sys, 'monitoring'):
        pytest.skip('Recording requires Python 3.12 or newer')
    path = tmp_path / 'relay.py'
    total = scene(path, f"""
        def relay(x=5., /, *args, **kw):
            gain = {read}
            return {'gain' if record else 'derivatives()'}

        def total(levels):
            gain = {call}
            return {'gain * 4' if record else 'gain'}
    """)['total']
    _ = Source(path).tree
    original = path.read_text()
    value = 5.
    state = SimpleNamespace(levels={'left': value, 'right': value})
    fields = derivatives(total, state.levels) if record else total(state.levels)
    for gain in (6., 5.):
        if record:
            fields.assign('return', gain * 4, through='gain')
            assert total(state.levels) == gain * 4
        else:
            fields.gain = gain
        assert state.levels == {'left': 5., 'right': gain}
    flush()
    assert path.read_text() == original
