"""The cell-graph collision solve (edge_constraints.solve_edge): edges collide
only THROUGH a cell that spans between them, never by mere proximity
along the axis.

  - the column dividers of two different rows (both rows adopt the frame
    edges, share no cell) pass each other freely
  - a divider pushed into the frame still moves the frame, and the frame
    still packs BOTH rows' last columns (the frame edge is a shared cell
    boundary)
  - the min_width floor is the LONGEST cell chain, not the sum over every
    edge
  - a nested layout's shared far edge carries every cell it bounds: the
    wall clamp takes the binding (longest) chain
  - a shared edge pulled by a capped cell also pushes the other cells it
    bounds
  - the rows of two different columns are independent the same way

Run: .venv/bin/python -m pytest tests/test_edge_graph_solve.py -q
"""
import conftest  # noqa: F401

from meltygui.core.layout import edge_constraints
from meltygui.core.layout.edge_constraints import EdgeGraph, cells, solve_edge


def _xs(edges):
    return [round(e["x"]) for e in edges]


def test_dividers_of_different_rows_pass_each_other():
    left, right = {"x": 0.0}, {"x": 600.0}
    a1, b1 = {"x": 300.0}, {"x": 310.0}
    graph = EdgeGraph(cells([[left, a1, right],                # row A's columns
                             [left, b1, right]]))              # row B's columns
    solve_edge(graph, a1, 350.0)                               # a1 crosses b1
    assert (a1["x"], b1["x"]) == (350.0, 310.0)                # b1 untouched
    solve_edge(graph, a1, 100.0)                               # and back over it
    assert (a1["x"], b1["x"]) == (100.0, 310.0)
    assert (left["x"], right["x"]) == (0.0, 600.0)             # frame untouched


def test_frame_edge_still_packs_every_rows_columns():
    left, right = {"x": 0.0}, {"x": 600.0}
    a1, b1 = {"x": 300.0}, {"x": 500.0}
    graph = EdgeGraph(cells([[left, a1, right], [left, b1, right]]))
    # a1 dragged past b1 and into the right frame edge: b1 is passed (no
    # shared cell), the frame is pushed (cell a1→right) and b1's cell just
    # gets wider.
    solve_edge(graph, a1, 580.0)
    assert a1["x"] == 580.0 and b1["x"] == 500.0
    assert right["x"] == 640.0
    # A foreign shrink (walled left edge) packs BOTH rows against the
    # frame through their own last cells.
    solve_edge(graph, right, 200.0, walls=frozenset({id(left)}))
    assert right["x"] == 200.0
    assert (a1["x"], b1["x"]) == (140.0, 140.0)
    assert left["x"] == 0.0


def test_min_width_floor_is_the_longest_chain_not_the_sum():
    left, right = {"x": 0.0}, {"x": 600.0}
    a1, a2 = {"x": 200.0}, {"x": 400.0}
    b1 = {"x": 300.0}
    graph = EdgeGraph(cells([[left, a1, a2, right],            # 3 cells → 180
                             [left, b1, right]]))              # 2 cells → 120
    assert graph.chain(left, right) == 180                     # was 60 × 5 edges = 300 under the sum
    # And the foreign shrink stops exactly there.
    solve_edge(graph, right, 100.0, walls=frozenset({id(left)}))
    assert _xs([left, a1, a2, right]) == [0, 60, 120, 180]
    assert b1["x"] == 120.0


def test_nested_shared_edge_wall_clamp_takes_the_binding_chain():
    # A = [L, a1, R]; B nested in A's first cell = [L, b1, a1] (L and a1
    # shared by reference). Dragging a1 left with L walled: the chain
    # L→b1→a1 (two floors, 120) binds before the direct cell L→a1 (60).
    L, a1, R = {"x": 0.0}, {"x": 300.0}, {"x": 600.0}
    b1 = {"x": 150.0}
    graph = EdgeGraph(cells([[L, a1, R], [L, b1, a1]]))
    solve_edge(graph, a1, 20.0, walls=frozenset({id(L), id(R)}))
    assert _xs([L, b1, a1, R]) == [0, 60, 120, 600]
    # Unwalled, the same drag pushes b1 into L and carries L along.
    L, a1, R = {"x": 0.0}, {"x": 300.0}, {"x": 600.0}
    b1 = {"x": 150.0}
    graph = EdgeGraph(cells([[L, a1, R], [L, b1, a1]]))
    solve_edge(graph, a1, 20.0)
    assert _xs([L, b1, a1, R]) == [-100, -40, 20, 600]


def test_pulled_shared_edge_pushes_the_other_cells_it_bounds():
    # A = [L, a1, R] with A's first cell capped at 100; B = [a1, b1, R]
    # shares a1. Dragging a1 right past the cap pulls L along (A's cell),
    # and b1 ahead of it is pushed by B's cell a1→b1 as usual.
    L, a1, R = {"x": 0.0}, {"x": 100.0, "max": 100}, {"x": 600.0}
    b1 = {"x": 150.0}
    graph = EdgeGraph(cells([[L, a1, R], [a1, b1, R]]))
    solve_edge(graph, a1, 200.0)
    assert _xs([L, a1, b1, R]) == [100, 200, 260, 600]


def test_rows_of_different_columns_are_independent_too():
    top, bottom = {"y": 0.0}, {"y": 600.0}
    a1, b1 = {"y": 300.0}, {"y": 310.0}
    graph = EdgeGraph(cells([[top, a1, bottom], [top, b1, bottom]], axis="y"))
    solve_edge(graph, a1, 400.0, axis="y")
    assert (a1["y"], b1["y"]) == (400.0, 310.0)
    assert graph.chain(top, bottom) == 2 * edge_constraints.axis_min("y")   # longest chain: 80


def test_single_list_drag_edge_is_unchanged():
    # One list's consecutive edges are its cells.
    edges = [{"x": 0.0}, {"x": 100.0}, {"x": 200.0}, {"x": 300.0}]
    solve_edge(EdgeGraph(cells([edges])), edges[1], 180.0)
    assert _xs(edges) == [0, 180, 240, 300]
    solve_edge(EdgeGraph(cells([edges])), edges[2], 50.0, walls=frozenset({id(edges[0])}))
    assert _xs(edges) == [0, 60, 120, 300]
