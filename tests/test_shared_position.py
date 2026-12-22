"""Shared position in two real editor sessions on the hidden GL host."""
from contextlib import contextmanager

from editor_host import Host
from examples.shared_position import Comparison, editors
from meltygui import Source
from meltygui.core.rendering.gui_prototype import _window


@contextmanager
def pair(left, right):
    sources = Source(left, "left.py"), Source(right, "right.py")
    diff = Comparison()

    def draw():
        editors(sources, width=800., height=320., left=0., top=0.)
        diff.sync(_window.get().cache, *sources)

    host = Host(draw)
    try:
        yield host, diff
    finally:
        host.close()


def lines(prefix, n):
    return "".join(f"{prefix}_{i} = {i}\n" for i in range(n))


def test_empty_editor_drives_every_pixel_and_reverses_on_the_other_side():
    with pair("", lines("only", 300)) as (host, diff):
        host.frame((100, 100), wheel=-90.)
        assert diff.last == (0, 3600)
        ed = diff.panes[1][1]
        assert ed.held[0] <= 3600 / ed.lh <= ed.held[1]
        host.frame((650, 100), wheel=90.)
        assert diff.last == (0, 0)
        host.frame((100, 100), wheel=-500.)
        end = diff.last[1]
        host.frame((100, 100), wheel=.025)
        assert diff.last == (0, end - 1)


def test_crossing_both_gaps_and_an_unequal_edit_never_drifts():
    common = lines("common", 25)
    tail = lines("tail", 15)
    left = common + lines("old", 6) + "bridge\n" + tail + lines("short", 3) + "end"
    right = common + "bridge\n" + lines("new", 25) + tail + lines("long", 12) + "end"
    with pair(left, right) as (host, diff):
        trace = []
        host.cache.executor.end_frame()
        for i in range(24):
            trace.append(diff.last)
            host.frame((100 if i % 2 else 650, 100), wheel=-1.)
            assert not host.cache.executor.end_frame()
        assert any(a == c and b < d for (a, b), (c, d) in zip(trace, trace[1:]))
        assert any(b == d and a < c for (a, b), (c, d) in zip(trace, trace[1:]))
        for previous in reversed(trace):
            host.frame((400, 100), wheel=1.)
            assert not host.cache.executor.end_frame()
            assert diff.last == previous
        for _ in range(int(diff.distance[-1])):
            last = diff.last
            diff.scroll(1)
            assert max(y - x for x, y in zip(last, diff.last)) == 1
        diff.scroll(-diff.position)
        assert diff.last == (0, 0)


def test_external_splice_after_jump_runs_each_editor_once(monkeypatch):
    from meltygui.core.runtime.toggles import Toggles

    monkeypatch.setattr(Toggles, "developer_mode", True)
    text = lines("row", 4100)
    with pair(text, text) as (host, diff):
        (_, left), (_, right) = diff.panes
        host.frame((100, 100), wheel=-4000 * left.lh / 40.)
        assert diff.last == (4000 * left.lh, 4000 * right.lh)
        host.cache.executor.end_frame()
        right.source.splice(0, 0, "calibration = 0.85\n")
        host.frame()
        assert not host.cache.executor.end_frame()
        host.frame()
        assert not host.cache.executor.end_frame()
        assert right.pane.scroll_offset[1] - left.pane.scroll_offset[1] == right.lh
