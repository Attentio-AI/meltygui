"""The revisions demo (examples/views_about_views_revisions.py) under a hidden host, 800 x 480:
wheel steps finer than a pixel add up through the insertion and come back the way they went."""
import importlib.util
from pathlib import Path

import pytest

from editor_host import Host
from meltygui import embedded_imports

LEFT, RIGHT = (180.0, 240.0), (620.0, 240.0)
FINE = 0.375 / 40.0            # of a notch: 0.375 px


@pytest.fixture
def demo():
    path = Path(__file__).parents[1] / 'examples' / 'views_about_views_revisions.py'
    spec = importlib.util.spec_from_file_location('revisions_demo', path)
    module = importlib.util.module_from_spec(spec)
    with embedded_imports():        # the views, not the app
        spec.loader.exec_module(module)
    host = Host(module.revise, name='revise', left=0.0, top=0.0, width=800.0, height=480.0)
    yield host
    host.close()


def scrolls(host):
    """(old, new): where each editor has scrolled to, in pixels."""
    cache = host.cache
    found = {cache.keys.get(node): cache.states[node].state.pane.scroll[1]
             for node, record in cache.records.items() if record[2].__name__ == 'draw_editor'}
    return found['old'], found['new']


def test_fine_wheel_steps_on_alternating_panes_add_up_and_come_back(demo):
    for _ in range(4):
        demo.frame()
    for _ in range(22):
        demo.frame(LEFT, wheel=-1.0)
    for _ in range(4):
        demo.frame()
    start = scrolls(demo)
    assert start[1] - start[0] > 300, f'the new side is well into the insertion, the old one waits: {start}'
    for step in range(80):
        demo.frame(RIGHT if step % 2 else LEFT, wheel=-FINE)
    for _ in range(4):
        demo.frame()
    down = scrolls(demo)
    assert down[0] == start[0] and 29 <= down[1] - start[1] <= 31, f'80 steps of 0.375 px are 30 px on the long side: {start} -> {down}'
    for step in range(80):
        demo.frame(RIGHT if step % 2 else LEFT, wheel=FINE)
    for _ in range(4):
        demo.frame()
    assert scrolls(demo) == start, f'and back: {start} -> {down} -> {scrolls(demo)}'
