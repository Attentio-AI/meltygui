"""examples/relate_editor_tree.py: the stock editor and tree example, unchanged, with a third view over it."""
import runpy
import sys
import time
from pathlib import Path

import pytest
import meltygui_imgui as imgui

import meltygui
from editor_host import Host
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.gui_shown import Shown, painted

EXAMPLES = Path(__file__).parents[1] / 'examples'
TWINS = [('LEFT', 'gain'), ('LEFT', 'bias'), ('RIGHT', 'gain'), ('RIGHT', 'bias')]


@pytest.fixture
def app(monkeypatch):
    # The example runs the stock one, which must stay as it is.
    stock_text = (EXAMPLES / 'gui_editor_tree.py').read_text()
    assert 'shown' not in stock_text and 'links' not in stock_text
    monkeypatch.setattr(meltygui, 'os_window', lambda **kw: gui)
    monkeypatch.setattr(sys, 'argv', sys.argv[:1])
    monkeypatch.setattr(imgui.get_io(), 'display_size', (1360, 840))
    demo = runpy.run_path(str(EXAMPLES / 'relate_editor_tree.py'))
    wires = []                                                  # (run of the view, start, end, thickness) of every wire drawn
    demo['links'].__gui_definition__[0].__globals__['wire'] = lambda dl, start, end, color, thick: wires.append(
        (host.cache.executor.runs, start, end, thick))
    host = Host(demo['stock']['app'], name='app', left=0., top=0., width=1360., height=840.)
    host.demo, host.source, host.wires = demo, demo['stock']['source'], wires
    for _ in range(600):                                        # the file is read on its own thread: until its wires are here
        host.frame()
        if len(lit(host, 1.)) >= 5:
            break
        time.sleep(.005)
    else:
        raise AssertionError('the example drew no wires')
    yield host
    host.close()


def view(host, name):
    node = next(node for node, record in host.cache.records.items() if record[2].__name__ == name)
    return Shown(host.cache, node, 0)


def lit(host, thick=2.):
    """(start, end) of the wires of that thickness in the view's last run: 2 is the lit one, 1 the faint ones."""
    return [(start, end) for run, start, end, found in host.wires if run == host.wires[-1][0] and found == thick]


def settle(host, frames=4):
    for _ in range(frames):
        host.frame()


def open_twins(host):
    for path in (('LEFT',), ('RIGHT',)):
        arrow = view(host, 'draw_collection').part(path)
        host.click(arrow.left + 6., arrow.top + arrow.height * .5)
        settle(host)
    host.frame((700., 700.))
    settle(host)


def test_every_control_in_sight_is_wired_to_its_own_literal(app):
    # As launched: the five top level rows, each to the text of its own key.
    boxes = painted(app.cache, view(app, 'links').node)
    assert sorted(boxes, key=lambda path: boxes[path][1]) == [('LEFT',), ('RIGHT',), ('LIMIT',), ('Palette',), ('normalize',)]
    open_twins(app)
    boxes = painted(app.cache, view(app, 'links').node)
    # Four controls show 12. Each has its own literal: two on the first line, two on the second, gain before bias.
    twins = [boxes[path] for path in TWINS]
    assert len({box[:2] for box in twins}) == 4
    assert twins[0][1] == twins[1][1] < twins[2][1] == twins[3][1]
    assert twins[0][0] < twins[1][0] and twins[2][0] < twins[3][0]
    assert [app.source[path[0]][path[1]] for path in TWINS] == [12] * 4


def test_pointing_at_a_control_lights_its_literal_and_the_caret_in_a_literal_lights_its_control(app):
    open_twins(app)
    part = view(app, 'draw_collection').part(('RIGHT', 'gain'))
    app.frame((part.left + part.width * .5, part.top + part.height * .5))
    settle(app)
    box = painted(app.cache, view(app, 'links').node)[('RIGHT', 'gain')]
    assert [(start[1], end[1]) for start, end in lit(app)] == [(box[1] + box[3] * .5, part.top + part.height * .5)]
    # And the other way: a click in the editor on LEFT's second 12 puts the caret there.
    box = painted(app.cache, view(app, 'links').node)[('LEFT', 'bias')]
    app.click(box[0] + 3., box[1] + box[3] * .5)
    app.frame((700., 700.))
    settle(app)
    part = view(app, 'draw_collection').part(('LEFT', 'bias'))
    assert [end for start, end in lit(app)] == [(part.left - 2, part.top + part.height * .5)]


def test_an_edit_of_one_twin_changes_its_literal_only_and_the_wires_stay_on_their_keys(app):
    open_twins(app)
    before = painted(app.cache, view(app, 'links').node)
    app.source['RIGHT']['gain'] = 25
    for _ in range(200):
        app.frame()
        if app.source.file.text.startswith('LEFT = {"gain": 12, "bias": 12}\nRIGHT = {"gain": 25, "bias": 12}'):
            break
        time.sleep(.005)
    else:
        raise AssertionError(app.source.file.text[:80])
    settle(app)
    after = painted(app.cache, view(app, 'links').node)
    assert after[('RIGHT', 'gain')][:2] == before[('RIGHT', 'gain')][:2]
    assert after[('LEFT', 'gain')] == before[('LEFT', 'gain')]


def test_the_views_under_it_keep_the_pointer_and_nothing_runs_when_idle(app):
    # The click in `open_twins` went through the third view to the tree's own arrows.
    open_twins(app)
    assert view(app, 'draw_collection').part(('LEFT', 'gain')) is not None
    settle(app)
    runs = app.cache.executor.runs
    for _ in range(5):
        app.frame()
    assert app.cache.executor.runs == runs
