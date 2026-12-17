"""`draw_job` (view/common/job_view.py): Cancel reports the row's fraction, and only that row's.

The app is two job rows, one under the other, driven through the GL test host.
"""
import pytest

from editor_host import Host
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.job_view import draw_job

LEFT, TOP, STEP = 10.0, 10.0, 40.0


def app(jobs=(), width=400.0):
    return [draw_job(fraction, title=title, key=title, left=LEFT, top=TOP + at * STEP, width=width)
            for at, (title, fraction) in enumerate(jobs)]


def cancel_rects(host):
    body = draw_button.__gui_definition__[0]
    return sorted(host.cache.graph.rect(node) for node, record in host.cache.records.items() if record[2] is body)


@pytest.fixture
def host():
    host = Host(app, jobs=(('Render', 0.25), ('Upload', 0.75)))
    yield host
    host.close()


def test_cancel_reports_its_own_row(host):
    first, second = cancel_rects(host)
    assert first == second and first[2] > 0.0           # rects are local to the row
    x, y = LEFT + second[0] + 5.0, TOP + STEP + second[1] + 5.0
    assert host.frame((x, y), True) == [(False, 0.25), (True, 0.75)]
    assert host.frame((x, y), False) == [(False, 0.25), (False, 0.75)]


def test_progress_moves_only_the_bar(host):
    before = cancel_rects(host)
    assert host.frame(jobs=(('Render', 0.5), ('Upload', 1.0))) == [(False, 0.5), (False, 1.0)]
    assert cancel_rects(host) == before                 # the percent's width is fixed: Cancel stays put
