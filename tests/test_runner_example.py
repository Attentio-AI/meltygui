"""examples/runner.py: launch a batch, watch it run on a test clock, cancel a job, and find the error in the history.

The example is copied to a temp folder so its `Runner.pkl` lands there.
"""
import importlib.util
import pathlib
import shutil
import sys

import pytest

from editor_host import Host

EXAMPLE = pathlib.Path(__file__).parent.parent / 'examples' / 'runner.py'


@pytest.fixture
def runner(tmp_path):
    shutil.copy(EXAMPLE, tmp_path / 'runner_under_test.py')
    spec = importlib.util.spec_from_file_location('runner_under_test', tmp_path / 'runner_under_test.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    clock = [0.0]
    host = Host(lambda: module.manager(name='manager', clock=lambda: clock[0]))
    yield module, host, clock
    host.close()
    del sys.modules[spec.name]


def nodes(host, view):
    """The nodes of `view` (a published view or a body), top to bottom."""
    body = getattr(view, '__gui_definition__', (view,))[0]
    found = [node for node, record in host.cache.records.items() if record[2] is body]
    return sorted(found, key=lambda node: position(host, node)[1])


def position(host, node):
    """A node's place in the window: its rect summed up its parents."""
    x = y = 0.0
    while node:
        left, top, _, _ = host.cache.graph.rect(node)
        x, y, node = x + left, y + top, host.cache.graph.parent(node)
    return x, y


def press(host, node):
    x, y = position(host, node)
    host.click(x + 4.0, y + 4.0)
    host.frame()


def test_launch_cancel_and_search_the_error(runner):
    module, host, clock = runner
    from meltygui.view.common.button_view import draw_button
    from meltygui.view.common.job_view import draw_job
    launch, clear = nodes(host, draw_button)[:2]
    clock[0] = 100.0                                            # a while after the window opened
    host.frame()
    press(host, launch)
    assert len(nodes(host, draw_job)) == len(module.SHOTS)
    assert module.Runner.batch == 2 and 'batch 1 launched' in module.Runner.history[-1]

    clock[0] = 102.0                                            # sh030_river (72 frames) fails at 0.45
    host.frame()
    history = '\n'.join(module.Runner.history)
    assert 'ERROR b1 sh030_river at frame 32 of 72: Out of GPU memory' in history
    assert 'b1 sh010_intro done' in history and 'b1 sh060_outro done' in history
    # Left running, top to bottom: sh020_forest at frame 48 of 96, sh040_cave, sh050_storm.
    running = nodes(host, draw_job)
    assert len(running) == 3
    (cancel,) = [node for node in nodes(host, draw_button) if host.cache.graph.parent(node) == running[0]]
    press(host, cancel)
    assert module.Runner.history[-1].endswith('b1 sh020_forest cancelled at frame 48 of 96')
    assert len(nodes(host, draw_job)) == 2

    clock[0] = 110.0                                            # everything else ends
    host.frame()
    history = '\n'.join(module.Runner.history)
    assert 'ERROR b1 sh050_storm at frame 96 of 120: Missing texture' in history
    assert 'sh020_forest done' not in history and 'b1 sh040_cave done' in history
    assert nodes(host, draw_job) == []

    press(host, clear)
    assert module.Runner.history == ()
