"""Observe equal results in a different order, in a hidden GL window."""
from editor_host import Host
from meltygui import gui
from meltygui.core.rendering.rendered import observe


def test_equal_scalars_lose_provenance_without_a_call_name():
    @gui
    def level(input_value: float):
        pass

    @gui
    def app():
        for label, x in [('B', 2.), ('A', -2.)]:
            level(x * x, name=label, width=80, height=30)
        for label, x in [('A', -2.), ('B', 2.)]:
            level(x * x, key=label, width=80, height=30)

    calls = []

    @gui
    def inspect(scene):
        scene.app()
        calls.extend(scene.views(level))

    host = Host(lambda: observe(app, inspect, 400., 200.))
    try:
        # key= alone is opaque. Equal input values and rectangles cannot recover the computation.
        observed = [(c.value, c.name) for c in sorted(calls, key=lambda c: c.origin[1])]
        assert observed == [(4., 'B'), (4., 'A'), (4., None), (4., None)]
    finally:
        host.close()


def test_repeated_drag_samples_reach_the_observer_in_the_same_frame():
    from examples import trace_squares as squares

    host = Host(lambda: observe(squares.series, squares.links, 1060., 600.))
    scene = host.window.scene
    try:
        host.cache.executor.end_frame()
        for mouse_x in (80, 88, 108, 132, 180):
            host.frame((mouse_x, 136), True)
            assert not host.cache.executor.end_frame()
            x = next(v.result for v in scene.views(squares.sample) if v.name == 'B')
            assert ('B', x, x * x) in next(scene.views(squares.formulas)).value
    finally:
        host.close()


def test_link_follows_the_live_edit_and_pin(monkeypatch):
    from examples import trace_squares as squares
    destinations = []
    monkeypatch.setattr(squares, 'connect', lambda draw, start, end, tint, w: destinations.append(end))

    host = Host(lambda: observe(squares.series, squares.links, 1060., 600.))
    scene = host.window.scene
    try:
        def displayed():
            return next(scene.views(squares.formulas)).value

        assert displayed()[1:3] == (('B', 2., 4.), ('A', -2., 4.))
        host.frame((94, 78), True)
        host.frame((134, 78), True)
        host.frame((134, 78), False)
        host.frame()
        _, x, y = next(row for row in displayed() if row[0] == 'A')
        assert y != 4. and x * x == y
        card = next(c for c in scene.views(squares.equation) if c.value == 'A')
        x, y = card.origin
        host.click(x + 10, y + 10)
        destinations.clear()
        host.frame((24., 10.))
        assert next(scene.views(squares.formulas)).state.pin == 'A'
        panel = next(scene.views(squares.formulas))
        assert (x + card.size[0] / 2, panel.clip[1]) in destinations
        runs = host.cache.executor.runs
        for _ in range(10):
            host.frame()
        assert host.cache.executor.runs == runs

        # Resize away the pinned card, then move and restore it. No data has changed.
        panel.state.height = 100.
        panel.state.width = 325.
        destinations.clear()
        host.frame((30., 10.))
        assert 'A' not in {c.value for c in scene.views(squares.equation)}
        assert len(destinations) == 6
        panel.state.top = 300.
        panel.state.height = 170.
        panel.state.width = 705.
        destinations.clear()
        host.frame((31., 10.))
        card = next(c for c in scene.views(squares.equation) if c.value == 'A')
        assert (card.origin[0] + card.size[0] / 2, panel.clip[1]) in destinations
    finally:
        host.close()
