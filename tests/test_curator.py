"""examples/curator.py: its main gesture, pick a specimen, shortlist it, advance its stage.

A copy of the example is imported from a temp folder, so its `@save` pickle lands there. The app is its
root under `gui`, driven through the GL test host; each control is found by its view's rect.
"""
import importlib.util
import shutil
import sys
from pathlib import Path

import pytest

from editor_host import Host
from meltygui import gui
from meltygui.view.common import button_view, choice_view, list_view

EXAMPLE = Path(__file__).parent.parent / 'examples' / 'curator.py'


@pytest.fixture
def app(tmp_path):
    shutil.copy(EXAMPLE, tmp_path / 'curator.py')
    spec = importlib.util.spec_from_file_location('curator_under_test', tmp_path / 'curator.py')
    module = sys.modules[spec.name] = importlib.util.module_from_spec(spec)     # @save finds its file here
    spec.loader.exec_module(module)
    host = Host(gui(module.curator))
    host.frame()
    yield module, host
    host.close()
    del sys.modules[spec.name]


def rects(host, view):
    """Window rects (left, top, width, height) of every live instance of `view`, top to bottom."""
    body = view.__gui_definition__[0]
    graph = host.cache.graph
    found = [(*graph.origin(node), *graph.rect(node)[2:]) for node, record in host.cache.records.items()
             if record[2] is body]
    return sorted(found, key=lambda rect: (rect[1], rect[0]))


def press(host, rect, dx=6.0, dy=6.0):
    host.click(rect[0] + dx, rect[1] + dy)
    host.frame()


def test_pick_shortlist_and_stage(app):
    module, host = app
    bench = module.Bench
    assert bench.compare == [] and bench.shortlist == {}
    (rows,) = rects(host, list_view.rows)
    press(host, rows, dy=4.0)                       # the first row: NH-0012
    assert bench.compare == ['NH-0012']
    shortlist_button = rects(host, button_view.draw_button)[0]  # the candidate's Shortlist, top of the cards
    press(host, shortlist_button)
    assert bench.shortlist == {'NH-0012': 'Selected'}
    (stage,) = rects(host, choice_view.draw_dropdown)
    press(host, stage)                                          # opens the stages under the box
    step = stage[3]
    press(host, (stage[0], stage[1] + stage[3] + 2.0 + 3 * step + 2.0, 0, 0), dy=step * 0.5)
    assert bench.shortlist == {'NH-0012': 'Mounted'}
    assert module.tally(bench.shortlist) == pytest.approx(0.6)
