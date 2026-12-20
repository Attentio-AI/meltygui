"""`draw_run_picker` (view/common/run_picker_view.py) through the GL test host: search, shortlist, chips."""
import math

import pytest
from editor_host import Host

import meltygui.core.windowing.window_constants as glfw
from meltygui.rust import draw_chip, draw_run_picker
from meltygui.view.common import run_picker_view as picker

RUNS = {f'{model}-seed{seed}': tuple(1.0 / (1.0 + step * .01 * (seed + 1)) for step in range(50))
        for model in ('adam', 'sgd', 'lion') for seed in range(10)}


@pytest.fixture
def show():
    hosts = []

    def open_picker(chosen, **arguments):
        host = Host(draw_run_picker, input_value=chosen, left=0.0, top=0.0, width=300.0, height=400.0, **arguments)
        hosts.append(host)
        return host

    yield open_picker
    for host in hosts:
        host.close()


def boxes(host, view):
    body = view.__gui_definition__[0]
    return [host.cache.graph.rect(node) for node, record in host.cache.records.items() if record[2] is body]


def shown(host):
    """The middle of each row in sight, top to bottom."""
    (list_x, list_y, _, _), = boxes(host, picker.found)
    rows = sorted(boxes(host, picker.run), key=lambda box: box[1])
    return [(list_x + x + width / 2, list_y + y + height / 2) for x, y, width, height in rows]


def press(host, point, shift=False):
    host.io.key_shift = shift
    host.frame(point, True)
    host.io.key_shift = False
    host.frame(point, False)
    return host.frame()


def row(host, at):
    return shown(host)[at]


def test_a_press_toggles_the_run_in_place(show):
    chosen = []
    host = show(chosen, options=RUNS)
    press(host, row(host, 1))
    assert chosen == ['adam-seed1'] and host.result == (False, chosen) and host.result[1] is chosen
    press(host, row(host, 1))
    assert chosen == []


def test_search_keeps_the_shortlist(show):
    chosen = []
    host = show(chosen, options=RUNS)
    press(host, row(host, 0))
    host.click(150.0, 8.0)
    host.frame(text='SGD seed')
    host.frame(keys=[(glfw.KEY_ENTER, 0)])
    host.frame()
    assert len(shown(host)) == 10
    press(host, row(host, 2))
    assert chosen == ['adam-seed0', 'sgd-seed2']
    assert len(boxes(host, draw_chip)) == 2           # the chip of a run the search hides stays


def test_a_chip_press_takes_the_run_out(show):
    chosen = ['adam-seed3', 'sgd-seed4']
    host = show(chosen, options=RUNS)
    host.frame()
    (chips_x, chips_y, _, strip), = boxes(host, picker.draw_chips)
    assert chips_y + strip == 400.0                    # a saved shortlist starts inside the pane
    x, y, width, height = boxes(host, draw_chip)[0]
    press(host, (chips_x + x + width / 2, chips_y + y + height / 2))
    assert chosen == ['sgd-seed4']


def test_shift_extends_from_the_last_plain_press(show):
    chosen = []
    host = show(chosen, options=RUNS)
    press(host, row(host, 1))
    press(host, row(host, 4), shift=True)
    assert chosen == ['adam-seed1', 'adam-seed2', 'adam-seed3', 'adam-seed4']
    press(host, row(host, 3))                          # out, and the new anchor
    press(host, row(host, 1), shift=True)
    assert chosen == ['adam-seed4']


def test_rows_stay_put_when_chips_appear(show):
    chosen = []
    host = show(chosen, options=RUNS)
    before = boxes(host, picker.found)[0][1]
    for at in range(6):
        press(host, row(host, at))
        assert boxes(host, picker.found)[0][1] == before
    _, top, _, tall = boxes(host, picker.found)[0]
    _, chips, _, strip = boxes(host, picker.draw_chips)[0]
    assert top + tall <= chips and chips + strip == 400.0      # under the list, at the bottom of the pane


def test_scrolling_reaches_the_last_run(show):
    host = show([], options=RUNS)
    (list_x, list_y, _, tall), = boxes(host, picker.found)
    inside = (list_x + 150.0, list_y + 10.0)
    for _ in range(20):
        host.frame(inside, wheel=-5.0)
    chosen = host.arguments['input_value']
    press(host, (list_x + 150.0, list_y + tall - 4.0))
    assert chosen == ['lion-seed9']


def test_empty_missing_and_odd_values(show):
    assert show([], options={}).result == (False, [])
    assert show([]).result == (False, [])
    odd = {'nan': (math.nan,) * 5, 'empty': (), 'inf': (1.0, math.inf, .5)}
    host = show(['gone'], options=odd)                 # a chosen name that is no run
    assert len(shown(host)) == 3
    omitted = Host(draw_run_picker, options=RUNS, left=0.0, top=0.0, width=300.0, height=400.0)
    try:
        press(omitted, shown(omitted)[0])
        assert omitted.result[1] == ['adam-seed0']   # a list of its own when nobody passes one
    finally:
        omitted.close()


def test_no_idle_runs(show):
    host = show([], options=RUNS)
    press(host, row(host, 0))
    host.frame()
    before = host.cache.executor.runs
    host.frame()
    host.frame()
    assert host.cache.executor.runs == before
