"""`draw_queue` (view/common/queue_view.py): Cancel deletes one unfinished job from the caller's
mapping in place, and the batch bar follows the mapping.

The app is one queue at (10, 10), driven through the GL test host.
"""
from collections import OrderedDict

import pytest

from editor_host import Host
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.progress_view import draw_progress
from meltygui.view.common.queue_view import draw_queue

LEFT, TOP = 10.0, 10.0


def app(input_value=None, **size):
    if input_value is None:
        return draw_queue(name='queue', left=LEFT, top=TOP, width=400.0)
    return draw_queue(input_value, name='queue', left=LEFT, top=TOP, width=400.0)


@pytest.fixture
def show():
    hosts = []

    def make(jobs):
        hosts.append(Host(app, input_value=jobs))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def rects(host, view):
    """The window rects (x, y, w, h) of each `view` drawn, top to bottom."""
    body = view.__gui_definition__[0]
    cache = host.cache
    nodes = [node for node, record in cache.records.items() if record[2] is body]
    return sorted(((*cache._position(node), *cache.graph.rect(node)[2:]) for node in nodes),
                  key=lambda rect: (rect[1], rect[0]))


def press(host, button):
    x, y, w, h = button
    host.click(x + 5.0, y + h * 0.5)


def test_cancel_deletes_one_unfinished_job_in_place(show):
    jobs = OrderedDict(decode=0.5, resize=1.0, encode=None, upload=0.25)
    host = show(jobs)
    buttons = rects(host, draw_button)
    assert len(buttons) == 3                            # resize is finished: no Cancel
    press(host, buttons[1])                             # encode's
    assert host.arguments['input_value'] is jobs        # the same mapping, same type
    assert type(jobs) is OrderedDict
    assert list(jobs.items()) == [('decode', 0.5), ('resize', 1.0), ('upload', 0.25)]
    host.frame()
    assert len(rects(host, draw_button)) == 2
    assert len(rects(host, draw_progress)) == 4         # the batch and three jobs


def test_the_press_reports_an_edit_once(show):
    jobs = {'a': 0.1, 'b': 0.2}
    host = show(jobs)
    x, y, w, h = rects(host, draw_button)[0]
    host.frame((x + 5.0, y + h * 0.5), True)
    assert host.result == (True, jobs) and list(jobs) == ['b']
    host.frame((x + 5.0, y + h * 0.5), False)
    assert host.result[0] is False


def test_empty_and_omitted_draw_an_empty_batch(show):
    for jobs in ({}, None):
        host = show(jobs)
        assert host.result[0] is False and host.result[1] == {}
        assert rects(host, draw_button) == []
        assert len(rects(host, draw_progress)) == 1     # the batch bar, empty
