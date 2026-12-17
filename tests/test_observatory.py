"""examples/observatory.py: pick a target among look-alikes, expose it, find the event in the log.

The app runs in the GL test host at 1100 x 720; the test drives the exposure clock itself.
"""
import importlib.util
import pathlib
import sys

import pytest

from editor_host import Host

PATH = pathlib.Path(__file__).parent.parent / 'examples' / 'observatory.py'


@pytest.fixture
def app():
    spec = importlib.util.spec_from_file_location('observatory', PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules['observatory'] = module          # @save finds the file of its module
    spec.loader.exec_module(module)
    yield module
    sys.modules.pop('observatory', None)


@pytest.fixture
def host(app):
    import meltygui_imgui as imgui
    from conftest import _ensure_gl_context
    _ensure_gl_context()
    imgui.get_io().display_size = (1100, 720)
    host = Host(app.night, name='night', left=0.0, top=0.0, width=1100.0, height=720.0)
    yield host
    host.close()


def nodes(host, name):
    found = [node for node, record in host.cache.records.items() if getattr(record[2], '__name__', '') == name]
    return sorted(found, key=lambda node: host.cache.position(node)[::-1])


def centre(host, node, dx=10.0, dy=6.0):
    x, y = host.cache.position(node)
    return x + dx, y + dy


def test_import_opens_nothing(app):
    assert not hasattr(app, 'observatory') and len(app.CATALOG) > 300
    names = [record['name'] for record in app.CATALOG.values()]
    assert len(names) > len(set(names))         # look-alikes share a name, kept apart by ID


def test_pick_expose_and_find_the_event(app, host):
    night = app.Night
    first = len(night.events)
    # Narrow the catalog to a name two records share, then pick the second of them.
    names = [record['name'] for record in app.CATALOG.values()]
    twin = next(name for name in names if names.count(name) == 2 and not any(
        other != name and other.startswith(name) for other in names))
    second = [at for at, record in app.CATALOG.items() if record['name'] == twin][1]
    search = nodes(host, 'draw_str')[0]
    host.click(*centre(host, search))
    host.frame(text=twin)
    host.frame()
    rows = [node for node in nodes(host, 'entry') if host.cache.position(node)[0] < 500]
    assert len(rows) == 2
    host.click(*centre(host, rows[1]))
    host.frame()
    assert night.target == second
    assert 'Picked' in night.events[-1] and f'[{night.target}]' in night.events[-1]
    # Expose: a running exposure in the queue.
    expose = [node for node in nodes(host, 'draw_button') if host.cache.position(node)[1] < 40][-1]
    host.click(*centre(host, expose))
    host.frame()
    (label,) = night.exposures
    assert night.exposures[label] == 0.0 and 'started' in night.events[-1]
    # The clock, driven here: past the exposure's length it is done and logged.
    (top,) = nodes(host, 'night')
    sim = host.cache.states[top].sim
    sim.stop()
    sim.advance(sim.last + night.seconds / app.SPEED + 0.1)
    assert night.exposures[label] == 1.0 and 'finished' in night.events[-1]
    assert not sim.busy
    # Find it later by words of its description.
    host.cache.wake(top)
    host.frame()
    box = [node for node in nodes(host, 'draw_str') if host.cache.position(node)[0] > 500][0]
    host.click(*centre(host, box))
    host.frame(text='finished')
    host.frame()
    (log,) = nodes(host, 'draw_log')
    assert host.cache.states[log].reading.query == 'finished'
    assert len(night.events) == first + 3
    shown = [node for node in nodes(host, 'entry') if host.cache.position(node)[0] > 500]
    assert len(shown) == 1
