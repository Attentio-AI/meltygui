"""`draw_job` (view/common/job_view.py): a press on Cancel reports (True, share); rows are independent."""
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui.view.common.job_view import GAP, draw_job


def app(jobs=None):
    return [draw_job(done, key=name, title=name, left=0.0, top=40.0 * at, width=400.0)
            for at, (name, done) in enumerate(jobs.items())]


@pytest.fixture
def host():
    host = Host(app, jobs={'Fetch': 0.25, 'Train': 0.5})
    yield host
    host.close()


def cancel(name, at):
    """A point inside row `at`'s Cancel button: past its title and the gap, 5 px into the button."""
    return imgui.calc_text_size(name).x + GAP + 5.0, 40.0 * at + 5.0


def test_a_press_reports_the_share_of_that_row_only(host):
    assert [pressed for pressed, _ in host.result] == [False, False]
    x, y = cancel('Train', 1)
    assert host.frame((x, y), True) == [(False, 0.25), (True, 0.5)]
    assert host.frame((x, y), False) == [(False, 0.25), (False, 0.5)]


def test_rows_progress_and_an_untitled_row_draws(host):
    host.frame(jobs={'Fetch': 0.75, '': 0.0, 'Train': 1.5})
    assert [done for _, done in host.result] == [0.75, 0.0, 1.5]
