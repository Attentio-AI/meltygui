"""`draw_run_picker` (view/common/run_picker_view.py): search, shortlist, keep choices across queries.

The app is one picker at (10, 10), driven through the GL test host.
"""
import pytest
from editor_host import Host

from meltygui.rust import draw_chip, draw_run_picker, draw_str
from meltygui.view.common.run_picker_view import matches, run_row, scale

RUNS = {f'{arch}/lr{lr}': (3.0, 2.0, 1.0 + i) for i, (arch, lr) in
        enumerate((a, l) for a in ('mlp', 'vit') for l in ('1e-3', '3e-4'))}


@pytest.fixture
def show():
    hosts = []

    def make(chosen, runs=RUNS, height=400.0):
        host = Host(draw_run_picker, input_value=chosen, options=runs, name='picker',
                    left=10.0, top=10.0, width=320.0, height=height)
        hosts.append(host)
        host.frame()
        return host
    yield make
    for host in hosts:
        host.close()


def found(host, view):
    """{input value: center in window coordinates} of the calls of `view` that are on screen."""
    body, graph, centers = view.__gui_definition__[0], host.cache.graph, {}
    for node, record in host.cache.records.items():
        if record[2] is body:
            (x, y), (_, _, w, h) = graph.origin(node), graph.rect(node)
            centers[graph.state(node).input_value] = (x + w / 2, y + h / 2)
    return centers


def press(host, view, value):
    point = found(host, view)[value]
    result = host.frame(point, True)
    host.frame(point, False)
    return result


def search(host, text):
    point = found(host, draw_str)
    (point,) = point.values()
    host.click(*point)
    host.frame(text=text)
    host.frame((-100, -100))


def test_matches_every_term_in_any_case_and_order():
    assert matches('vit/lr3e-4/seed2', 'LR3E-4 vit')
    assert not matches('vit/lr3e-4/seed2', 'vit mlp')
    assert matches('anything', '   ')


def test_scale_skips_non_finite_values_and_empty_runs():
    assert scale({'a': (1.0, float('nan'), 5.0), 'b': (), 'c': (float('inf'), -2.0)}) == (-2.0, 5.0)
    assert scale({}) is None


def test_rows_toggle_the_list_in_place_and_keep_order(show):
    chosen = []
    host = show(chosen)
    assert press(host, run_row, 'vit/lr3e-4') == (True, chosen)
    assert press(host, run_row, 'mlp/lr1e-3')[1] is chosen
    assert chosen == ['vit/lr3e-4', 'mlp/lr1e-3']
    press(host, run_row, 'vit/lr3e-4')
    assert chosen == ['mlp/lr1e-3']


def test_a_query_hides_rows_but_never_the_choices(show):
    chosen = ['mlp/lr1e-3']
    host = show(chosen)
    search(host, 'vit 3e-4')
    assert set(found(host, run_row)) == {'vit/lr3e-4'}
    assert set(found(host, draw_chip)) == {'mlp/lr1e-3'}
    press(host, run_row, 'vit/lr3e-4')
    assert chosen == ['mlp/lr1e-3', 'vit/lr3e-4']
    press(host, draw_chip, 'mlp/lr1e-3')                # a hidden run leaves from its chip
    assert chosen == ['vit/lr3e-4']
    assert set(found(host, run_row)) == {'vit/lr3e-4'}


def test_choices_never_move_the_rows(show):
    chosen = []
    host = show(chosen, height=200.0)
    rows = found(host, run_row)
    for name in RUNS:
        press(host, run_row, name)
        host.frame()
        assert found(host, run_row) == rows
    assert chosen == list(RUNS)
    chips = min(y for _, y in found(host, draw_chip).values())
    assert chips > max(y for _, y in rows.values()) and chips < 10.0 + 200.0


def test_empty_and_missing_runs(show):
    host = show([], runs={})
    assert host.result == (False, [])
    stale = ['gone']
    host = show(stale, runs=None)
    assert set(found(host, draw_chip)) == {'gone'}
    press(host, draw_chip, 'gone')
    assert stale == []


def drag(host, start, *stops):
    """Press on run `start`, hold through the centers of the runs in `stops`, release on the last."""
    centers = found(host, run_row)
    host.frame(centers[start], True)
    seen = []
    for stop in stops:
        host.frame(centers[stop], True)
        host.frame(centers[stop], True)
        seen.append(list(host.arguments['input_value']))
    host.frame(centers[stops[-1]], False)
    host.frame(centers[stops[-1]], False)
    return seen


def test_a_drag_sets_every_row_passed_and_a_retreat_restores_them(show):
    chosen = ['mlp/lr3e-4']
    host = show(chosen)
    names = list(RUNS)                      # mlp/lr1e-3, mlp/lr3e-4, vit/lr1e-3, vit/lr3e-4
    seen = drag(host, names[0], names[3], names[1])
    assert seen[0] == ['mlp/lr3e-4', 'mlp/lr1e-3', 'vit/lr1e-3', 'vit/lr3e-4']
    assert seen[1] == ['mlp/lr3e-4', 'mlp/lr1e-3']
    assert chosen == ['mlp/lr3e-4', 'mlp/lr1e-3']        # the release keeps the last cover


def test_a_drag_from_a_chosen_row_removes(show):
    chosen = list(RUNS)
    host = show(chosen)
    names = list(RUNS)
    drag(host, names[3], names[1])
    assert chosen == [names[0]]
    press(host, run_row, names[2])                       # a later press starts a new sweep
    assert chosen == [names[0], names[2]]


def test_a_long_shortlist_keeps_most_of_the_height_for_rows(show):
    from meltygui.view.common.run_picker_view import SHELF, shortlist
    runs = {f'run-{i:03d}-with-a-long-name': (1.0, 0.5) for i in range(40)}
    chosen = list(runs)
    host = show(chosen, runs=runs, height=300.0)
    host.frame()
    body, graph = shortlist.__gui_definition__[0], host.cache.graph
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    assert graph.rect(node)[3] <= SHELF * 300.0


def test_idle_frames_run_nothing(show, monkeypatch):
    import meltygui.view.common.run_picker_view as picker
    host = show(['vit/lr3e-4'])
    for _ in range(3):
        host.frame()
    calls = []
    monkeypatch.setattr(picker, 'matches', lambda name, query: calls.append(name) or True)
    executor = host.cache.executor
    executor.end_frame()
    for _ in range(5):
        host.frame()
        assert not executor.end_frame()
    assert calls == []
