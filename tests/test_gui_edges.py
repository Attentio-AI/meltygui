"""The collision kernel against independent span and motion constraints."""
import random
import pytest
from meltygui.core.rendering._gui_native import EdgeGraph


def chain(positions, minima, maxima=None):
    graph = EdgeGraph()
    edges = [graph.edge(1, str(i), x) for i, x in enumerate(positions)]
    maxima = maxima or [None] * len(minima)
    graph.replace_cells(1, [(a, b, lo, hi) for a, b, lo, hi in
                            zip(edges, edges[1:], minima, maxima)])
    return graph, edges


@pytest.mark.parametrize('seed', range(30))
def test_shared_constraint_graph_respects_all_limits(seed):
    """Any legal distribution of pressure is fine, including ties at a wall."""
    rng = random.Random(seed)
    graph = EdgeGraph()
    positions = [i * 100. for i in range(9)]
    edges = [graph.edge(1, str(i), x) for i, x in enumerate(positions)]
    specs = [(i, i + 1) for i in range(8)] + [(0, 4), (4, 8), (2, 6)]
    cells = [(a, b, rng.uniform(0, (b-a)*80),
              (rng.uniform((b-a)*110, (b-a)*180) if rng.random() < .6 else None)) for a,b in specs]
    graph.replace_cells(1, [(edges[a], edges[b], lo, hi) for a,b,lo,hi in cells])
    for _ in range(30):
        index = rng.randrange(1, 8)
        start = [graph.position(e) for e in edges]
        target = start[index] + rng.uniform(-300, 300)
        walls = [0, 8] if rng.random() < .5 else []
        graph.solve(edges[index], target, [edges[i] for i in walls])
        now = [graph.position(e) for e in edges]
        assert all(now[i] == start[i] for i in walls)
        direction = 1 if target > start[index] else -1
        assert -1e-8 <= direction * (now[index] - start[index]) <= abs(target - start[index]) + 1e-8
        # Read contacts off the result. An edge can only move through touching
        # cells, and stopping short requires a continuous contact to a wall.
        contacts = []
        for a, b, lo, hi in cells:
            span = now[b] - now[a]
            assert span >= lo - 1e-8
            assert hi is None or span <= hi + 1e-8
            if abs(span - lo) < 1e-8:
                contacts.append((a, b) if direction > 0 else (b, a))
            if hi is not None and abs(span - hi) < 1e-8:
                contacts.append((b, a) if direction > 0 else (a, b))
        touching = {index}
        while more := {b for a, b in contacts if a in touching and a not in walls} - touching:
            touching.update(more)
        assert all(i in touching or at == start[i] for i, at in enumerate(now))
        if abs(now[index] - target) > 1e-8:
            assert touching.intersection(walls)


@pytest.mark.parametrize('direction', [-1, 1])
def test_mixed_pressure_stops_at_the_first_wall(direction):
    """Either wall may bind first. A fixed outer span turns a push into a pull."""
    graph, edges = chain([0, 100, 200], [60, 60])
    left, divider, right = edges
    graph.replace_cells(2, [(left, right, 200, 200)])
    wall = left if direction > 0 else right
    for travel in (100, 100, 20, 0):
        graph.drag(1, divider, direction * travel, [wall])
        assert [graph.position(e) for e in edges] == [0, 100 + direction * min(40, travel), 200]


def test_sticky_wall_opposite_edge_and_exact_reversal():
    graph, (left, right, wall) = chain([100, 200, 300], [60, 0])
    for distance, expected in [(50, [100,250,300]), (150,[50,300,300]),
                               (150,[50,300,300]), (0,[100,200,300])]:
        graph.drag(7, right, distance, [wall], left)
        assert list(graph.values().values()) == expected


def test_minimum_push_and_maximum_pull_share_one_gesture():
    graph, edges = chain([0,100,200,300], [60,60,60], [120,None,120])
    graph.drag(1, edges[1], 140)
    assert list(graph.values().values()) == [120,240,300,360]
    graph.drag(1, edges[1], 0)
    assert list(graph.values().values()) == [0,100,200,300]
    assert graph.span(edges[0], edges[-1]) == 180
    assert graph.span(edges[0], edges[-1], True) is None


def test_shared_edge_lifetime_limits_and_error_are_transactional():
    graph, edges = chain([0,100,200], [40,40])
    graph.replace_cells(2, [(edges[0],edges[1],70,90)])
    assert graph.span(edges[0],edges[1]) == 70
    before = graph.values()
    with pytest.raises(ValueError):
        graph.replace_cells(3, [(edges[0],edges[1],95,100)])
    assert graph.values() == before
    graph.remove(2)
    assert graph.span(edges[0],edges[1]) == 40
    graph.replace_cells(2, [(edges[0],edges[1],70,None)])
    assert graph.remove(1) == [2]
    assert graph.stats()[:2] == (0,0)


def test_cyclic_unsatisfiable_graph_rolls_back():
    graph, edges = chain([0,100], [10])
    before = graph.values()
    with pytest.raises(ValueError, match='cyclic'):
        graph.replace_cells(2, [(edges[1],edges[0],10,None)])
    assert graph.values() == before
