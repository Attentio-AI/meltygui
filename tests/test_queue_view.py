"""`draw_queue` (view/common/queue_view.py): a batch bar and a row per job; Cancel removes that job
from the caller's dict in place. Driven through the GL test host."""
import pytest

from editor_host import Host
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.queue_view import draw_queue, overall


def app(input_value=None):
    return draw_queue(input_value, name='queue', left=10.0, top=10.0, width=400.0)


def buttons(host):
    """The screen rect of each Cancel button, top to bottom."""
    body = draw_button.__gui_definition__[0]
    nodes = [node for node, record in host.cache.records.items() if record[2] is body]
    return sorted((screen(host, node) for node in nodes), key=lambda rect: rect[1])


def screen(host, node):
    """A view's rect in the window: graph rects are in their parent's space."""
    graph = host.cache.graph
    x, y, w, h = graph.rect(node)
    while node := graph.parent(node):
        x, y = x + graph.rect(node)[0], y + graph.rect(node)[1]
    return x, y, w, h


@pytest.fixture
def host():
    hosts = []

    def make(batch):
        hosts.append(Host(app, input_value=batch))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for each in hosts:
        each.close()


def test_cancel_removes_only_that_job(host):
    batch = {'a': 0.2, 'b': 1.0, 'c': 0.6}
    shown = host(batch)
    rects = buttons(shown)
    assert len(rects) == 2                              # a finished job has no Cancel
    x, y, w, h = rects[1]                               # job 'c'
    shown.click(x + w * 0.5, y + h * 0.5)
    assert shown.arguments['input_value'] is batch      # the same dict, edited in place
    assert batch == {'a': 0.2, 'b': 1.0}
    assert overall(batch) == pytest.approx(0.6)
    assert len(buttons(shown)) == 1


def test_an_empty_batch_draws(host):
    shown = host({})
    assert buttons(shown) == []
    assert overall({}) == 0.0
