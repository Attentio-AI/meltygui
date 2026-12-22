"""examples/relate_parts.py: two authors' views of one dict, and views that relate their parts and each other."""
import runpy
from pathlib import Path

import pytest
import meltygui_imgui as imgui

import meltygui
from editor_host import Host
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.gui_shown import Shown, painted


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setattr(meltygui, 'os_window', lambda **kw: gui)
    demo = runpy.run_path(str(Path(__file__).parents[1] / 'examples/relate_parts.py'))
    host = Host(demo['parts'], name='parts', left=0., top=0., width=1100., height=640.)
    was, host.io.display_size = tuple(host.io.display_size), (1100, 640)      # (floating views stay inside the surface)
    host.demo, host.levels = demo, demo['levels']
    settle(host)
    yield host
    host.io.display_size = was
    host.close()


def view(host, name):
    node = next(node for node, record in host.cache.records.items() if record[2].__name__ == name)
    return Shown(host.cache, node, 0)


def settle(host, frames=4):
    for _ in range(frames):
        host.frame()


def runs(host, name):
    return host.cache.graph.info(view(host, name).node)['executions']


def beads(host):
    """Where `wires` said it drew each bead, as centres on the surface."""
    drawn = view(host, 'wires').parts()
    return {key: (part.left + part.width * .5, part.top + part.height * .5) for key, part in drawn.items()}


def expected(host):
    """Where each bead belongs: along the wire from the field of a key to the bar of the same key."""
    fields, bars, found = view(host, 'fields').parts(), view(host, 'bars').parts(), {}
    for at, key in enumerate(host.levels):
        along = (at + 1) / (len(host.levels) + 1)
        start, end = fields[key], bars[key]
        x0, y0, x1, y1 = start.left + start.width, start.top + start.height * .5, end.left, end.top + end.height * .5
        found[key] = (pytest.approx(x0 + (x1 - x0) * along), pytest.approx(y0 + (y1 - y0) * along * along * (3 - 2 * along)))
    return found


def drag_title(host, name, dx, dy):
    """Move a floating view as a user does: by its title strip."""
    left, top = host.cache.position(view(host, name).node)
    for point, down in (((left + 60., top - 14.), True), ((left + 60. + dx, top - 14. + dy), True), ((left + 60. + dx, top - 14. + dy), False)):
        host.frame(point, down)
    host.frame((5., 5.))
    settle(host)


def test_parts_pair_by_key_though_two_values_tie_and_the_orders_differ(app):
    assert app.levels['gain'] == app.levels['bias'] == 12
    fields, bars = view(app, 'fields').parts(), view(app, 'bars').parts()
    assert sorted(fields, key=lambda key: fields[key].top) == ['gain', 'bias', 'trim', 'tone']      # one author's order
    assert sorted(bars, key=lambda key: bars[key].top) == ['bias', 'gain', 'tone', 'trim']          # the other's
    assert beads(app) == expected(app)


def test_an_edit_moves_one_bar_and_its_wire_with_it(app):
    was = beads(app)['gain']
    app.levels['gain'] = 13
    app.cache.invalidate(app.levels)
    settle(app)
    bars = view(app, 'bars').parts()
    assert sorted(bars, key=lambda key: bars[key].top) == ['gain', 'bias', 'tone', 'trim']
    assert beads(app) == expected(app) and beads(app)['gain'] != was


def test_the_wires_follow_a_view_that_is_moved(app):
    was, ran = beads(app), runs(app, 'bars')
    drag_title(app, 'bars', -80., 120.)
    assert beads(app) == expected(app) and beads(app)['gain'] != was
    assert runs(app, 'bars') == ran                             # moved, not drawn again: the wires are what ran


def test_the_tap_lists_what_the_wires_view_drew_inside_it_in_the_order_it_is_drawn(app):
    tap = view(app, 'tap')
    names = lambda: [app.cache.named[child] for child in app.cache.graph.info(tap.node)['children']]
    inside = lambda: sorted((key for key, (x, y) in beads(app).items() if 0 <= x - tap.left < tap.width and 0 <= y - tap.top < tap.height),
                            key=lambda key: beads(app)[key][1])
    assert names() == inside() == []                            # no bead under it yet
    # The same dict and the same keys throughout: only where it is over what `wires` drew changes the answer.
    # (Placed by its state here: a title drag of this window is tried on a real desktop.)
    drawn = beads(app)
    upper = sorted(drawn, key=lambda key: drawn[key][1])[:2]
    state = app.cache.states[tap.node]
    state.left, state.top = min(drawn[key][0] for key in upper) - 30., min(drawn[key][1] for key in upper) - 50.
    settle(app)
    assert set(upper) <= set(names()) and names() == inside()   # top to bottom as the beads are drawn
    # An edit reorders the bars: the wires are drawn elsewhere, and the tap lists them as they are drawn now.
    app.levels['tone'] = 40
    app.cache.invalidate(app.levels)
    settle(app)
    assert names() == inside() and beads(app) != drawn


def test_nothing_runs_when_idle(app):
    settle(app)
    before = app.cache.executor.runs
    for _ in range(5):
        app.frame()
    assert app.cache.executor.runs == before
