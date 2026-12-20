"""Drive draw_scrub through the native input path."""
import pytest
from editor_host import Host

from meltygui.core.windowing.window_constants import KEY_END, KEY_HOME, KEY_LEFT, KEY_RIGHT, MOD_SHIFT
from meltygui.view.common.scrub_view import column, draw_scrub, step_at
from meltygui.view.common.value_view import box_row

LEFT, TOP, WIDTH = 10.0, 10.0, 200.0
SPAN = (0, 99)


@pytest.fixture(scope='module')
def host():
    host = Host(draw_scrub, left=LEFT, top=TOP, width=WIDTH, height=30.0, input_value=5, span=SPAN)
    yield host
    host.close()


def at(x):
    return (LEFT + x, TOP + 10.0)


def run(host, *args, **kwargs):
    executor = host.cache.executor
    executor.end_frame()
    result = host.frame(*args, **kwargs)
    return result


def reset(host, value=5, span=SPAN):
    host.frame((-100.0, -100.0), False, input_value=value, span=span)
    host.arguments['input_value'] = value


def test_press_drag_release(host):
    reset(host)
    assert run(host, at(101.0), True) == (True, step_at(101.0, 0, 99, WIDTH))
    assert run(host, at(101.0), True) == (False, 50)
    assert run(host, at(WIDTH + 80.0), True) == (True, 99)
    assert run(host, at(WIDTH + 80.0), False) == (False, 99)
    assert run(host, at(10.0), False) == (False, 99)


def test_press_selected_step_is_unchanged(host):
    reset(host, 50)
    assert run(host, at(column(50, 0, 99, WIDTH)), True) == (False, 50)
    run(host, at(1.0), False)


def test_keys(host):
    reset(host, 50)
    run(host, at(column(50, 0, 99, WIDTH)), True)
    run(host, at(column(50, 0, 99, WIDTH)), False)
    assert run(host, keys=[(KEY_RIGHT, 0)]) == (True, 51)
    assert run(host, keys=[(KEY_LEFT, 0)]) == (True, 50)
    assert run(host, keys=[(KEY_RIGHT, MOD_SHIFT)]) == (True, 60)
    assert run(host, keys=[(KEY_END, 0)]) == (True, 99)
    assert run(host, keys=[(KEY_RIGHT, 0)]) == (False, 99)
    assert run(host, keys=[(KEY_HOME, 0)]) == (True, 0)
    assert run(host, keys=[(KEY_LEFT, MOD_SHIFT)]) == (False, 0)


def test_body_runs_once_per_press_and_release(host):
    reset(host)
    executor = host.cache.executor
    executor.end_frame()
    host.frame(at(20.0), True)
    assert not executor.end_frame()
    host.frame(at(20.0), False)
    assert not executor.end_frame()


def test_none_and_outside_input_are_not_changes(host):
    reset(host, None)
    assert run(host) == (False, 0)
    reset(host, 500)
    assert run(host) == (False, 99)
    assert run(host, at(WIDTH - 1.0), True) == (True, 99)
    run(host, at(WIDTH - 1.0), False)


def test_empty_span_takes_nothing(host):
    reset(host, 3, span=(5, 2))
    assert run(host, at(50.0), True) == (False, 3)
    assert run(host, keys=[(KEY_RIGHT, 0)]) == (False, 3)
    run(host, at(50.0), False)


def test_wrapped_height_is_a_row():
    wrapped = Host(draw_scrub, left=LEFT, top=TOP, width=WIDTH, height=None, input_value=5, span=SPAN)
    try:
        wrapped.frame()
        body = draw_scrub.__gui_definition__[0]
        graph = wrapped.cache.graph
        rects = [graph.rect(n) for n, r in wrapped.cache.records.items() if r[2] is body]
        assert rects[0][3] == box_row()
    finally:
        wrapped.close()
