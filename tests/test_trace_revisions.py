"""Drive both editors using real GL captures and the normal wheel and keyboard paths."""
import pytest

from editor_host import Host
from examples import trace_revisions as demo
from meltygui.core.windowing import window_constants as glfw
from meltygui.editor import syntax


@pytest.fixture
def editors():
    syntax.tools()
    host = Host(lambda: demo.observe(demo.pages, demo.compare, 800., 480.))
    try:
        scene = host.window.scene
        host.views = sorted(scene.views(demo.draw_editor), key=lambda v: v.origin[0])
        for view in host.views:
            view.value.settle()
        host.frame()
        host.cache.executor.end_frame()
        yield host
    finally:
        host.close()


def positions(host):
    return tuple(view.state.state.pane.scroll[1] for view in host.views)


def turn(host, side, notches):
    for _ in range(abs(notches)):
        host.frame((100. + 440. * side, 212.), wheel=-1. if notches > 0 else 1.)
        assert not host.cache.executor.end_frame()
    return positions(host)


@pytest.mark.parametrize('side', [0, 1])
def test_reverse_same_wheel_distance_from_opposite_pane(editors, side):
    start = turn(editors, side, 22)
    past = turn(editors, side, 7)
    assert past[1] > past[0] > start[0]
    assert turn(editors, 1 - side, -7) == start
    assert turn(editors, 1 - side, -22) == (0., 0.)


@pytest.mark.parametrize('side', [0, 1])
def test_handoff_at_largest_gap_and_idle(editors, side):
    right = editors.views[side].clip[2]
    editors.click(right - 74, 19)
    editors.frame()
    editors.cache.executor.end_frame()
    start = positions(editors)
    assert min(start) > 0
    for driver in (0, 1):
        middle = turn(editors, driver, 3)
        assert middle != start
        assert turn(editors, 1 - driver, -3) == start
    editors.frame()
    editors.frame()
    runs = editors.cache.executor.runs
    for _ in range(12):
        editors.frame()
    assert editors.cache.executor.runs == runs


def test_edit_in_the_insertion(editors):
    editors.click(730, 19)
    editors.frame()
    editors.click(527, 130)
    editors.frame(keys=[(glfw.KEY_END, 0)])
    editors.frame(keys=[(glfw.KEY_ENTER, 0)])
    editors.frame(text='toe_custom = 0.5')
    old, new = editors.views
    assert 'toe_custom' in new.value.text and 'toe_custom' not in old.value.text
    compare = next(editors.window.scene.views(demo.compare))
    editors.cache.executor.end_frame()
    assert any(tag == 'insert' and d - c == 73 for tag, _, _, c, d in compare.state.scrolling.alignment.blocks)
    start = positions(editors)
    turn(editors, 1, 4)
    assert turn(editors, 0, -4) == start


def test_alternating_subpixel_wheel_steps_accumulate_and_reverse(editors):
    start = turn(editors, 0, 22)
    for direction in (1, -1):
        for i in range(80):
            editors.frame((100. + 440. * (i % 2), 201.), wheel=-direction * .375 / 40.)
            assert not editors.cache.executor.end_frame()
        if direction == 1:
            left, right = positions(editors)
            assert right == start[1] + 30
            assert abs(left - start[0] - 30 / 7) < 1
    assert positions(editors) == start


def test_both_panes_cover_both_gaps_and_reverse_every_step(editors):
    seen = [positions(editors)]
    for i in range(80):
        seen.append(turn(editors, i % 2, 1))
    assert all(0 <= b - a <= 40 for pair, after in zip(seen, seen[1:]) for a, b in zip(pair, after))
    assert all(px > 125 * v.state.state.pane.line_height for px, v in zip(seen[-1], editors.views))
    for i in reversed(range(80)):
        assert turn(editors, 1 - i % 2, -1) == seen[i]
