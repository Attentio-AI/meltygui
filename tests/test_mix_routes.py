"""Run the two actions through the real retained children in one immediate caller."""
import runpy

from editor_host import Host
from examples import mix_routes as mix
from meltygui import embedded_imports


def test_visible_rows_follow_the_window_and_not_equal_values():
    points = {key: (0, i*60 + 30) for i, (key, _) in enumerate(mix.A)}
    assert mix.deltas(mix.A, mix.B)["Kick"] == 0
    assert mix.deltas(mix.A, mix.B)["Bass"] == -17
    [(name, delta)] = mix.ranked(mix.A, mix.B, 1)
    visible = {name: (0, 30, delta)}
    assert list(mix.facing(points, visible, 0)) == [("Kick", "Guitar", 34, 30)]
    assert list(mix.facing(points, visible, 60)) == [("Snare", "Guitar", 34, 90)]
    assert not list(mix.facing(points, {}, 60))


def test_stamp_and_match_survive_the_next_declaration():
    with embedded_imports():
        root = runpy.run_path(mix.__file__, run_name="__main__")["app"]
    host = Host(root, width=1120, height=580, mode="Stamp")

    def channel(name):
        host.frame()
        node = next(n for n, r in host.cache.records.items() if r[2].__name__ == "faders")
        return dict(host.cache.graph.result(node, False)[1])[name]

    try:
        host.click(380, 158)
        assert channel("Snare") == 70
        host.click(625, 158)
        assert channel("Guitar") == 62
    finally:
        host.close()
