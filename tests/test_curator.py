"""examples/curator.py: the main gesture, driven through the real router in the GL test host.
Pick a specimen, Compare it, Shortlist it, move its stage, then Drop and Remove it."""
import importlib.util
import sys
from pathlib import Path

import pytest

from editor_host import Host
from meltygui import gui

PATH = Path(__file__).parents[1] / 'examples/curator.py'


@pytest.fixture
def app():
    spec = importlib.util.spec_from_file_location('curator_example', PATH)
    curator = sys.modules[spec.name] = importlib.util.module_from_spec(spec)   # @save finds its file through it
    spec.loader.exec_module(curator)
    desk = curator.Desk
    desk.picked, desk.compare, desk.shortlist, desk.split = None, (), {}, []
    host = Host(gui(curator.curator))
    host.frame()
    yield curator, host
    host.close()


def nodes(host, name):
    """Positions of the views drawn by the function called `name`, top to bottom, left to right."""
    found = [host.cache.position(node) for node, record in host.cache.records.items() if record[1].__name__ == name]
    return sorted(found, key=lambda at: (at[1], at[0]))


def press(host, at, dx=6.0, dy=5.0):
    host.click(at[0] + dx, at[1] + dy)


def test_find_compare_shortlist_and_track(app):
    curator, host = app
    desk = curator.Desk
    compare, shortlist = nodes(host, 'draw_button')[:2]
    (rows,) = nodes(host, 'draw_list')
    press(host, rows)                                   # the first record
    assert desk.picked == 'NH-0412'
    press(host, compare)
    press(host, shortlist)
    assert desk.compare == ('NH-0412',)
    assert desk.shortlist == {'NH-0412': 'Requested'}
    press(host, shortlist)                              # twice: still one entry
    assert list(desk.shortlist) == ['NH-0412']

    # Drop in the comparison column, then Remove in the shortlist: by position, the comparison's
    # Shortlist is gone (the specimen is listed), so its one button is Drop.
    buttons = nodes(host, 'draw_button')
    drop, remove = sorted(buttons[3:], key=lambda at: at[0])
    press(host, drop)
    assert desk.compare == ()
    press(host, remove)
    assert desk.shortlist == {}


def test_compared_keeps_the_newest_few(app):
    curator, _ = app
    candidates = ()
    for specimen in ('NH-0412', 'NH-0413', 'NH-0520', 'NH-0412', 'NH-0611'):
        candidates = curator.compared(candidates, specimen)
    assert candidates == ('NH-0413', 'NH-0520', 'NH-0611')
    assert curator.compared(candidates, None) is candidates
    assert curator.ready({}) == 0.0 and curator.ready({'a': 'Ready', 'b': 'Mounted'}) == 0.5
