"""Drive the ordinary collection controls over a private source file."""
import pytest
from editor_host import Host
from test_derivatives_plan import scene

from meltygui import Source
from meltygui.model.source_file_model import flush


@pytest.mark.parametrize('floating', [False, True])
def test_draw_any_in_decorated_view_keeps_the_callers_inputs(tmp_path, floating):
    frames = []
    path = tmp_path / 'math_usage.py'
    app = scene(path, """
        from meltygui import gui
        from meltygui.rust import draw_any

        @gui
        def draw_basic_view(scaler_one=1.0, scaler_two=1.0):
            factor_one = 102.01 * scaler_one
            factor_two = 198.950103 * scaler_two
            deltas = derivatives()
            draw_any(deltas)
            frames.append(dict(deltas))

        @gui
        def math_usage():
            some_value = 2.7555
            some_value_two = 3.1283064288
            draw_basic_view(some_value, some_value_two, melty_window=floating,
                            initial=dict(left=4, top=4, width=400, height=210))
    """, frames=frames, floating=floating)['math_usage']
    file = Source(path).file
    before = file.text
    host = Host(app, width=480., height=280.)
    try:
        first = frames[-1]
        assert first == {
            'scaler_one': 2.7555, 'scaler_two': 3.1283064288,
            'factor_one': 102.01 * 2.7555, 'factor_two': 198.950103 * 3.1283064288,
            'some_value': 2.7555, 'some_value_two': 3.1283064288,
        }
        cache = host.cache
        rows = [node for node, record in cache.records.items() if record[2].__name__ == 'draw_float']
        assert len(rows) == 6
        x, y = cache.position(rows[list(first).index('scaler_one')])
        host.frame((x + 40, y + 8), True)
        for dx in (20, 40):
            host.frame((x + 40 + dx, y + 8), True)
            assert frames[-1].keys() == first.keys()
            assert frames[-1]['scaler_one'] == frames[-1]['some_value']
        host.frame((x + 80, y + 8), False)
        host.frame()
        last = frames[-1]
        edited = last['some_value']
        assert edited > 2.7555
        assert last['factor_one'] == pytest.approx(102.01 * edited)
        assert last['factor_two'] == 198.950103 * 3.1283064288
        assert file.text == before.replace('some_value = 2.7555', f'some_value = {edited}')
        count = len(frames)
        host.frame()
        assert len(frames) == count
    finally:
        host.close()
        flush()
