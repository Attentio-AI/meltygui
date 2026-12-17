"""`draw_progress` (view/common/progress_view.py): the drawn share, its size, and jobs that keep
their bars when they are reordered. Driven through the GL test host."""
import pytest

from editor_host import Host
from meltygui.view.common import progress_view
from meltygui.view.common.progress_view import draw_progress, share
from meltygui.view.common.value_view import LEAD

ROW = 13.0 + 2.0 * LEAD          # a value row at the test context's font (see test_button_view.py)


def jobs(input_value=None):
    for at, (job, fraction) in enumerate(input_value):
        draw_progress(fraction, key=job, left=10.0, top=10.0 + 30.0 * at, width=200.0)


@pytest.fixture
def runs(monkeypatch):
    """The jobs whose bar body ran, in order."""
    seen = []
    drawn = progress_view.share

    def counted(value):
        seen.append(value)
        return drawn(value)
    monkeypatch.setattr(progress_view, 'share', counted)
    return seen


def test_share_is_clamped():
    assert [share(v) for v in (-0.5, 0.0, 0.25, 1.0, 3.0, float('nan'))] == [0.0, 0.0, 0.25, 1.0, 1.0, 0.0]


def test_a_bar_is_a_value_row_high_and_returns_its_value():
    host = Host(lambda input_value: draw_progress(input_value, name='bar', width=120.0), input_value=0.5)
    try:
        body = draw_progress.__gui_definition__[0]
        (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
        assert tuple(host.cache.graph.rect(node)[2:]) == (120.0, ROW)
        assert host.result == (False, 0.5)
    finally:
        host.close()


def test_reordered_jobs_keep_their_bars_and_only_a_changed_one_runs(runs):
    host = Host(jobs, input_value=(('a', 0.0), ('b', 0.5), ('c', 1.0)))
    try:
        assert runs == [0.0, 0.5, 1.0]
        runs.clear()
        host.frame(input_value=(('c', 1.0), ('a', 0.0), ('b', 0.5)))
        assert runs == [1.0, 0.0, 0.5]              # each key's bar moved with its own value
        runs.clear()
        host.frame()
        assert runs == []                           # idle: nothing runs
        host.frame(input_value=(('c', 1.0), ('a', 0.75), ('b', 0.5)))
        assert runs == [0.75]
    finally:
        host.close()
