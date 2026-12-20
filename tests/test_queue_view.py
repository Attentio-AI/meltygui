"""`draw_queue` (view/common/queue_view.py): Cancel deletes one unfinished job in place, the top row is the batch.

The app is one queue at (10, 10), 400 across, driven through the GL test host.
"""
import pytest

from editor_host import Host
from meltygui.view.common import queue_view
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.queue_view import draw_queue

LEFT, TOP = 10.0, 10.0


@pytest.fixture
def show(monkeypatch):
    hosts, rows = [], []
    real = queue_view.row

    def spy(value, title='', **rest):                 # what each row was asked to draw
        rows.append((title, value, rest.get('cancel')))
        return real(value, title=title, **rest)
    monkeypatch.setattr(queue_view, 'row', spy)

    def make(jobs, **size):
        size.setdefault('width', 400.0)
        hosts.append(Host(lambda input_value: draw_queue(input_value, name='queue', left=LEFT, top=TOP, **size),
                          input_value=jobs))
        return hosts[-1], rows
    yield make
    for host in hosts:
        host.close()


def test_cancel_deletes_only_that_job_and_keeps_the_dict():
    jobs = {'render': .4, 'encode': 1.0, 'upload': None}
    host = Host(lambda input_value: draw_queue(input_value, name='queue', left=LEFT, top=TOP, width=400.0),
                input_value=jobs)
    try:
        body = draw_button.__gui_definition__[0]
        buttons = [node for node, record in host.cache.records.items() if record[2] is body]
        assert len(buttons) == 2                        # encode is finished: no Cancel
        # Rows are 17 high in the test font, the first job row starts 31 below the queue's top.
        x = LEFT + host.cache.graph.rect(buttons[0])[0] + 5.0
        host.frame((x, TOP + 31.0 + 5.0), True)
        assert host.result == (True, jobs) and host.result[1] is jobs
        assert jobs == {'encode': 1.0, 'upload': None}
        host.frame((x, TOP + 31.0 + 5.0), False)
        assert jobs == {'encode': 1.0, 'upload': None}  # the row that moved under the pointer was not pressed
        buttons = [node for node, record in host.cache.records.items() if record[2] is body]
        assert len(buttons) == 1
    finally:
        host.close()


def test_the_batch_row_is_the_mean_and_the_count(show):
    host, rows = show({'a': .5, 'b': 1.0, 'c': float('nan'), 'd': 2.0})
    title, value, cancel = rows[0]
    assert title == '2 of 4 done' and value == pytest.approx((.5 + 1.0 + 0.0 + 1.0) / 4) and cancel is False
    assert [(t, c) for t, _, c in rows[1:5]] == [('a', True), ('b', False), ('c', True), ('d', False)]


def test_an_empty_batch_draws_and_changes_nothing(show):
    jobs = {}
    host, rows = show(jobs)
    assert host.result == (False, jobs) and host.result[1] is jobs
    assert rows == [('No jobs', None, False)]


def test_a_wrapping_queue_is_as_wide_as_its_widest_row(show):
    host, _ = show({'render': .4}, width=None)
    body = draw_queue.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    width = host.cache.graph.rect(node)[2]
    assert 200.0 < width < 400.0
