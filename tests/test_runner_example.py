"""examples/runner.py: a launched batch shows its shots, Cancel on one stops it, and the history says so.

The test drives the farm's tick itself (`Farm.step`) and no thread is started: the batch is launched
before the root has a wake to give the farm.
"""
import pytest

from editor_host import Host
from examples import runner
from meltygui import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.job_view import draw_job

root = gui(runner.runner)


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setattr(runner, 'farm', runner.Farm())
    monkeypatch.setattr(runner.Renders, 'history', ())
    monkeypatch.setattr(runner.Renders, 'split', [])
    monkeypatch.setattr(runner.Renders, 'launched', 0)
    runner.farm.launch(1)
    host = Host(root)
    yield host
    host.close()


def tick(host):
    runner.farm.step()
    runner.farm.wake()          # what the farm's thread does after each step
    host.frame()


def cancels(host):
    """The Cancel buttons on screen, top to bottom, as (x, y) of their centres."""
    job, button = draw_job.__gui_definition__[0], draw_button.__gui_definition__[0]
    buttons = {child for node, record in host.cache.records.items() if record[2] is job
               for child in host.cache.graph.info(node)['children'] if host.cache.records[child][2] is button}
    # Found by the pointer's own hit test: `cache.window_rect` is off by rows inside the scroll view.
    x = host.cache.window_rect(min(buttons))[0] + 5.0
    found, seen = [], set()
    for y in range(0, 400):
        node = host.cache.imgui_input.hit((x, y + 0.5))
        if node in buttons and node not in seen:
            seen.add(node)
            found.append((x, y + 4.5))
    return found


def test_cancel_stops_a_shot_and_is_in_the_history(app):
    tick(app)
    assert runner.Renders.history[0].endswith('batch 1 started: forest, 5 shots')
    assert len(runner.farm.batches[1]) == 5
    shot = next(iter(runner.farm.batches[1]))
    app.click(*cancels(app)[0])
    app.frame()
    assert shot not in runner.farm.batches[1]
    assert any(line.endswith(f'batch 1 {shot} cancelled at ' + line.rsplit(' ', 1)[-1])
               for line in runner.Renders.history)
    for _ in range(200):
        if not runner.farm.batches:
            break
        tick(app)
    assert not runner.farm.batches
    assert 'batch 1 finished:' in runner.Renders.history[-1] and '1 cancelled' in runner.Renders.history[-1]
