"""examples/relate_numbers.py: a third view that says which of two equal results belongs to which input (`shown`)."""
import runpy
from pathlib import Path

import glfw
import pytest

import meltygui
from editor_host import Host
from meltygui.core.rendering.gui_prototype import gui
from meltygui.rust import draw_any

ENTER = (glfw.KEY_ENTER, 0)


@pytest.fixture
def demo(monkeypatch):
    # The real example, without its OS window: its root is a plain view then.
    monkeypatch.setattr(meltygui, 'os_window', lambda **kw: gui)
    return runpy.run_path(str(Path(__file__).parents[1] / 'examples/relate_numbers.py'))


@pytest.fixture
def app(demo):
    host = Host(demo['numbers'], name='root', left=0., top=0., width=760., height=300.)
    host.x = demo['x']
    yield host
    host.close()


def nodes(host, name):
    return [node for node, record in host.cache.records.items() if record[2].__name__ == name]


def trace(host):
    return host.cache.states[nodes(host, 'follow')[0]].trace


def row(host, view, key):
    """(middle of the field's height, the number it shows) in the stock view named `view`."""
    cache, graph = host.cache, host.cache.graph
    node = next(node for node in cache.records if cache.named.get(node) == (key,) and cache.named.get(graph.parent(node)) == view)
    return graph.origin(node, 0)[1] + graph.rect(node)[3] / 2, cache.states[node].input_value


def says(host):
    return {pair: (label, lit) for pair, (_, _, label, lit) in trace(host).wires.items()}


def type_in(host, key, text):
    host.click(170, row(host, 'x', key)[0])                     # through `follow`, which is drawn over the field
    host.frame(text=text)
    host.frame(keys=[ENTER])
    host.frame()


def test_equal_results_are_told_apart_before_any_edit(app):
    assert [row(app, 'y', key)[1] for key in 'ab'] == [4., 4.]
    assert says(app) == {('a', 'a'): ('slope -4', False), ('b', 'b'): ('slope +4', False)}
    for key in 'ab':
        start, end = trace(app).wires[key, key][:2]
        assert start == (220., row(app, 'x', key)[0]) and end == (540., row(app, 'y', key)[0])


def test_a_typed_input_is_followed_to_its_result_until_another_one_changes(app):
    type_in(app, 'a', '-1.5')
    assert app.x == {'a': -1.5, 'b': 2.} and [row(app, 'y', key)[1] for key in 'ab'] == [2.25, 4.]
    assert says(app) == {('a', 'a'): ('-2 → -1.5 gives 4 → 2.25', True), ('b', 'b'): ('slope +4', False)}
    type_in(app, 'b', '3')
    assert says(app) == {('a', 'a'): ('slope -3', False), ('b', 'b'): ('2 → 3 gives 4 → 9', True)}
    type_in(app, 'b', '0')
    type_in(app, 'a', '1')
    assert says(app) == {('a', 'a'): ('-1.5 → 1 gives 2.25 → 1', True), ('b', 'b'): ('slope 0', False)}


def test_a_drag_is_followed_in_the_same_frame_from_where_it_started(app):
    y = row(app, 'x', 'a')[0]
    app.frame((170, y))
    app.frame((170, y), True)
    for x in range(176, 210, 6):
        app.frame((x, y))
        now = app.x['a']
        assert says(app)['a', 'a'] == (f'-2 → {now:.4g} gives 4 → {now * now:.4g}', True)
    app.frame(down=False)
    assert app.x['a'] > -2.


def test_no_view_runs_twice_in_the_frame_of_an_edit(app):
    app.click(170, row(app, 'x', 'a')[0])
    app.frame(text='-1.5')
    app.cache.executor.end_frame()
    app.frame(keys=[ENTER])
    assert app.cache.executor.end_frame() is None


def test_nothing_runs_when_idle(app):
    type_in(app, 'a', '-1.5')
    before = app.cache.executor.runs
    for _ in range(5):
        app.frame()
    assert app.cache.executor.runs == before


def test_a_result_that_is_flat_at_the_input_still_depends_on_it(demo):
    found = demo['slopes'](lambda x: {'a': x['a'] ** 2, 'sum': x['a'] + x['b'], 'fixed': 1.}, {'a': 0., 'b': 2.})
    assert found == {('a', 'a'): 0., ('a', 'sum'): pytest.approx(1.), ('b', 'sum'): pytest.approx(1.)}


@pytest.mark.parametrize('known', [False, True])
def test_rows_in_another_order_are_joined_by_key(demo, known):
    x, y = {'a': -2., 'b': 2.}, {'b': 4., 'a': 4.}

    @gui
    def root(input_value):
        draw_any(x, name='x', left=20., top=20., width=260., height=110.)
        draw_any(y, name='y', editable=False, left=480., top=20., width=260., height=110.)
        demo['follow'](x, y, demo['square'] if known else None, left=0., top=0.)

    host = Host(root, input_value=None, name='root', left=0., top=0., width=760., height=300.)
    ends = {pair: (start[1], end[1]) for pair, (start, end, _, _) in trace(host).wires.items()}
    assert ends == {(key, key): (row(host, 'x', key)[0], row(host, 'y', key)[0]) for key in 'ab'}
    assert ends['a', 'a'][0] < ends['b', 'b'][0] and ends['a', 'a'][1] > ends['b', 'b'][1]
    host.close()
