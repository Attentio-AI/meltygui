"""A lost cursor position or temporary slot must never authorize an edit."""
import sys

import pytest
from editor_host import Host
from test_derivatives_plan import scene
from test_inspect_identity import choose
from test_origin_paths import inspect, popup_fields

from meltygui import Source, derivatives
from meltygui.model.source_file_model import flush

pytestmark = pytest.mark.skipif(not hasattr(sys, 'monitoring'), reason='Recording needs Python 3.12')


@pytest.mark.parametrize('mode', ['shared', 'equal', 'different'])
@pytest.mark.parametrize('body', [
    'rows = iter(levels); any(rows); gain = next(rows)',
    'rows = iter(levels); skip = rows.__next__; skip(); gain = next(rows)',
    'rows = iter(levels); skip = lambda: any(rows); skip(); gain = next(rows)',
    'rows = iter(levels); alias = rows; next(islice(alias, 1)); gain = next(rows)',
    'rows = iter(levels); next(chain.from_iterable((rows,))); gain = next(rows)',
    'rows = iter(levels); levels[0] in rows; gain = next(rows)',
    'rows = iter(levels); deque(rows, maxlen=0); gain = next(rows, levels[1])',
    'rows = iter(levels); deque(zip("a", rows), maxlen=0); gain = next(rows)',
    'rows = iter(levels); paired = zip(rows, "ab"); any(rows); gain = next(paired)[0]',
    'rows = iter(levels); next(filter(accept, rows)); gain = next(rows)',
    'rows = list(levels); alias = rows; setitem(alias, 0, levels[1]); gain = rows[0]',
    'rows = {"x": levels[0]}; setitem(rows, "x", levels[1]); gain = rows["x"]',
    'rows = {"x": levels[0]}; put = lambda: setitem(rows, "x", levels[1]); put(); gain = rows["x"]',
    'rows = list(levels); list.reverse(rows); gain = rows[0]',
    'rows = list(levels); cursor = iter(rows); list.reverse(rows); gain = next(cursor)',
    'rows = [levels[1]]; rows.sort(key=abs); rows.append(levels[0]); gain = rows[0]',
])
def test_unobserved_change(tmp_path, body, mode):
    """A proven handoff to slot 1 or a declined edit is valid. The result must match Python."""
    path = tmp_path / 'effect.py'
    calls = []
    total = scene(path, f"""
        from collections import deque
        from itertools import chain, islice
        from operator import setitem

        def accept(value):
            calls.append(value)
            return True

        def total(levels):
            {body}
            return gain * 4
    """, calls=calls)['total']
    _ = Source(path).tree
    before = path.read_text()
    right = float('5')
    left = right if mode == 'shared' else float('5') if mode == 'equal' else 3.
    levels = [left, right]
    fields = derivatives(total, levels)
    assert fields['return'] == 20.
    assert calls == ([left] if 'accept' in body else [])
    calls.clear()
    try:
        fields.assign('return', 24., through='gain')
    except (KeyError, ValueError):
        assert fields['return'] == 20.
    else:
        assert levels == [left, 6.] and not calls
        assert fields['return'] == total(levels) == 24.
        calls.clear()
        fields.assign('return', 20., through='gain')
    flush()
    assert levels == [left, right] and fields['return'] == 20.
    assert path.read_text() == before and not calls


@pytest.mark.parametrize('read', ['levels[1]', 'next(other)', 'next(snapshot)', 'saved'])
def test_unrelated_cursor_survives(tmp_path, read):
    """Losing the first cursor must preserve prior reads and independent positions."""
    path = tmp_path / 'other.py'
    total = scene(path, f"""
        def total(levels):
            rows = iter(levels)
            other = iter(levels)
            next(other)
            snapshot = iter(levels[1:])
            saved = levels[1]
            any(rows)
            0 in levels
            gain = {read}
            return gain * 4
    """)['total']
    _ = Source(path).tree
    levels = [5.] * 2
    fields = derivatives(total, levels)
    fields.assign('return', 24., through='gain')
    assert levels == [5., 6.]
    assert fields['return'] == total(levels) == 24.


def test_disagreement_never_overrides_the_real_return(tmp_path, monkeypatch):
    """A wrong recording can be discarded or repaired. Never publish its prediction."""
    from meltygui.model import origin_model

    calls = []
    path = tmp_path / 'arithmetic.py'
    total = scene(path, """
        def total(levels):
            calls.append(1)
            gain = levels[1]
            return gain * 4
    """, calls=calls)['total']
    _ = Source(path).tree
    levels = [3., 5.]
    # Inject a disagreement independently of any particular unsupported operation.
    monkeypatch.setitem(origin_model._BINARY, '*', lambda x, y: 12.)
    fields = derivatives(total, levels)
    assert fields['return'] == 20. and calls == [1]
    try:
        fields.assign('return', 24., through='gain')
    except (KeyError, ValueError):
        assert levels == [3., 5.]
    else:
        assert levels == [3., 6.] and fields['return'] == 24.
    assert calls == [1]


def test_popup_matches_the_drawn_edge(tmp_path):
    """The input can disappear or remain read-only. Any working drag must follow the second slot."""
    path = tmp_path / 'bars.py'
    drawn = []
    bars = scene(path, """
        from meltygui import gui, imgui

        @gui(width=720., height=510.)
        def bars(levels):
            rows = iter(levels)
            any(rows)
            gain = next(rows)
            edge = gain * 400.
            drawn.append(edge)
            imgui.get_window_draw_list().add_rect_filled(10., 10., edge, 40., (.2, .4, .6))
    """, drawn=drawn)['bars']
    _ = Source(path).tree
    levels = [.5] * 2
    host = Host(bars, levels=levels)
    try:
        fields = inspect(host, 'bars', 25., 20.)
        assert drawn[-1] == 200.
        if 'edge' not in fields:
            return
        assert fields.edge == drawn[-1]
        if 'gain' not in fields._inputs('edge'):
            return
        x, y = choose(host, host.field('draw_float', 'add_rect_filled', 'edge'), 'gain')
        for dx in (0, 38, 0):
            host.frame((x + dx, y), True)
            host.frame()
            assert popup_fields(host).edge == pytest.approx(drawn[-1])
            assert levels[0] == .5
            assert drawn[-1] == pytest.approx(levels[1] * 400.)
        host.frame(down=False)
        assert levels == [.5, .5]
    finally:
        host.close()
