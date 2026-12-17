"""examples/observatory.py: the main gesture, from a search to a found event.

Search the catalog for a name two targets share, pick the second, expose it, cancel one frame, let the simulated
camera finish the rest, then find the finished frame in the night log by a word of its description.
"""
import importlib.util
import sys
import time
from pathlib import Path

import pytest

from editor_host import Host
from meltygui import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.finder_view import draw_finder
from meltygui.view.common.list_view import draw_list
from meltygui.view.common.log_view import draw_log, line
from meltygui.view.common.value_view import box_row, draw_str

EXAMPLE = Path(__file__).parents[1] / 'examples/observatory.py'


@pytest.fixture
def app():
    spec = importlib.util.spec_from_file_location('observatory', EXAMPLE)
    module = sys.modules['observatory'] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)     # Night.pkl is only written when a window closes
    root = gui(module.observatory)
    host = Host(lambda: root(name='root'))
    yield module, host
    host.close()
    sys.modules.pop('observatory', None)


def nodes(host, view, inside=None):
    """The nodes of `view`, by place in the window, only those below a node of `inside`."""
    body = view.__gui_definition__[0]
    owners = {node for node, record in host.cache.records.items()
              if inside and record[2] is inside.__gui_definition__[0]}
    found = []
    for node, record in host.cache.records.items():
        if record[2] is not body:
            continue
        parent = node
        while inside and parent and parent not in owners:
            parent = host.cache.graph.info(parent)['parent']
        if not inside or parent:
            found.append(node)
    return sorted(found, key=lambda node: host.cache._position(node)[::-1])


def middle(host, node, y=None):
    x, top = host.cache._position(node)
    _, _, width, height = host.cache.graph.rect(node)
    return x + width * 0.5, top + (height * 0.5 if y is None else y)


def type_into(host, view, text):
    field = nodes(host, draw_str, inside=view)[0]
    host.click(*middle(host, field))
    host.frame(text=text)
    host.frame()


def test_plan_survives_a_session_save(app):
    from meltygui.core.conversion.load_save_v2 import dumps, loads
    from meltygui.core.runtime.app_session import EXCLUDED

    module, host = app
    assert nodes(host, module.draw_dropdown, inside=module.plan)
    host.cache.prepare_save()
    state = host.cache.identities.registry
    saved = dumps(state, excluded=list(EXCLUDED))
    assert loads(saved, run_on_load=False).keys() == state.keys()


def test_pick_a_lookalike_expose_it_and_find_it_in_the_log(app):
    module, host = app
    Night, twins = module.Night, [key for key, record in module.CATALOG.items() if record['name'] == 'Double Cluster']
    assert len(twins) == 2
    type_into(host, draw_finder, 'Double Cluster')
    (rows,) = nodes(host, draw_list, inside=draw_finder)
    host.click(*middle(host, rows, y=box_row() * 1.5))             # the second of the two
    host.frame()
    assert Night.target == twins[1]

    expose = nodes(host, draw_button, inside=module.plan)[0]
    host.click(*middle(host, expose))
    host.frame()
    jobs = list(Night.exposures)
    assert len(jobs) == Night.frames and all(twins[1] in job for job in jobs)

    cancel = nodes(host, draw_button, inside=module.draw_queue)[-1]   # the last frame's Cancel
    host.click(*middle(host, cancel))
    host.frame()
    assert list(Night.exposures) == jobs[:-1] and Night.events[-1].endswith(f'Cancelled {jobs[-1]}')

    module.SPEED, module.TICK = 1e9, 0.005                       # each tick of the camera finishes a frame
    end = time.monotonic() + 2.0
    while any(share < 1.0 for share in Night.exposures.values()) and time.monotonic() < end:
        host.frame()                                              # runs plan when the camera's thread woke it
    assert all(share >= 1.0 for share in Night.exposures.values())

    type_into(host, draw_log, twins[1])                           # queued, each finished frame, the cancel
    assert len(nodes(host, line, inside=draw_log)) == 1 + len(jobs)
