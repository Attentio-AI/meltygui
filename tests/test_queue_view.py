"""`draw_queue` (view/common/queue_view.py): Cancel removes that one job from the caller's dict."""
import math

import pytest

from editor_host import Host
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.queue_view import draw_queue, overall

LEFT, TOP = 10.0, 10.0


def app(input_value=None):
    return draw_queue(input_value, name='queue', left=LEFT, top=TOP, width=400.0)


def buttons(host):
    """The Cancel buttons' rects, top to bottom."""
    body = draw_button.__gui_definition__[0]
    graph = host.cache.graph
    rects = [(*graph.origin(node), *graph.rect(node)[2:]) for node, record in host.cache.records.items()
             if record[2] is body]
    return sorted(rects, key=lambda rect: rect[1])


def test_cancel_removes_only_that_job():
    batch = {'fetch': 0.25, 'train': 0.5, 'export': 1.0}
    host = Host(app, input_value=batch)
    try:
        cancels = buttons(host)
        assert len(cancels) == 2                    # export is finished: no Cancel
        x, y, w, h = cancels[1]
        host.frame((x + w * 0.5, y + h * 0.5), True)
        assert host.result == (True, batch)
        assert host.result[1] is batch
        assert batch == {'fetch': 0.25, 'export': 1.0}
        host.frame(down=False)
        host.frame()
        assert host.result[0] is False
        assert len(buttons(host)) == 1
    finally:
        host.close()


def test_overall_and_empty():
    assert overall({'a': 0.0, 'b': 1.0, 'c': 2.0, 'd': math.nan}) == pytest.approx(0.5)
    assert math.isnan(overall({}))
    host = Host(app, input_value={})
    try:
        assert host.result == (False, {})
    finally:
        host.close()
