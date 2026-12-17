"""`draw_progress` (view/common/progress_view.py): its size on each axis, odd fractions, and a
keyed list that reorders without running a bar again. Driven through the GL test host."""
import pytest

from editor_host import Host
from benchmark_widget_comparison import check_render
from meltygui import imgui
from meltygui.view.common.progress_view import THICK, WIDE, draw_progress
from meltygui.view.common.value_view import LEAD, ROW

LINE = 13.0 + 2.0 * LEAD           # value_view.row() at the test context's font (ImGui's own, 13)
BODY = draw_progress.__gui_definition__[0]


def bars(host):
    """value -> (left, top, width, height) of every bar."""
    cache = host.cache
    return {cache.invocations[node][0]: tuple(cache.graph.rect(node))
            for node, record in cache.records.items() if record[2] is BODY}


def one(value, **size):
    def app():
        return draw_progress(value, left=10.0, top=10.0, **size)
    host = Host(app)
    try:
        host.frame()
        check_render(host)
        (rect,) = bars(host).values()
        return host.result, rect[2:]
    finally:
        host.close()


def test_sizes_wrap_fix_and_fill():
    _, wrapped = one(0.5, width=None, height=None)
    assert wrapped == pytest.approx((WIDE * LINE / ROW, -(-LINE * THICK // 1.0)), abs=1.0)
    _, fixed = one(0.5, width=90.0, height=30.0)
    assert fixed == (90.0, 30.0)
    _, filled = one(0.5, width=1e8, height=None)
    assert filled[0] > 300.0


@pytest.mark.parametrize('value', [None, 0, 0.0, 0.3, 1.0, 1, -2.0, 7.5, float('nan'), float('inf')])
def test_any_fraction_draws_and_comes_back_unchanged(value):
    result, _ = one(value, width=None, height=None)
    changed, back = result
    assert changed is False
    assert back is value or (back != back and value != value)


def test_reorder_moves_bars_without_running_them():
    jobs = {'index': 0.0, 'preview': 0.4, 'export': 1.0}
    order = list(jobs)

    def app():
        for at, job in enumerate(order):
            draw_progress(jobs[job], key=job, left=0.0, top=at * 20.0, width=200.0, height=8.0)

    host = Host(app)
    executor = host.cache.executor
    twice = []                                          # views that ran twice in one frame

    def frame(*pointer):
        host.frame(*pointer)
        twice.extend(executor.end_frame() or ())
    try:
        twice.extend(executor.end_frame() or ())
        frame()
        before = executor.runs
        frame()
        assert executor.runs == before                  # idle: nothing runs
        order.reverse()
        frame((5.0, 5.0))
        frame()
        check_render(host)
        assert executor.runs == before                  # a move runs no bar
        tops = {value: rect[1] for value, rect in bars(host).items()}
        assert tops == {1.0: 0.0, 0.4: 20.0, 0.0: 40.0}     # export, preview, index
        jobs['preview'] = 0.7
        before = executor.runs
        frame()
        assert executor.runs - before == 1              # only the job that moved on
        assert not twice
    finally:
        host.close()
