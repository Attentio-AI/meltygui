"""Drive the run picker: search, shortlist, and keep choices the search hides."""
import pytest
from editor_host import Host

import meltygui.core.windowing.window_constants as glfw
from meltygui.rust import draw_button, draw_chip, draw_run_picker, draw_str
from meltygui.view.common.run_picker_view import run_row

ENTER = glfw.KEY_ENTER
RUNS = {
    'adam_lr3e-4': (3.0, 2.0, 1.0),
    'adam_lr1e-3': (3.0, 1.5, float('nan')),
    'sgd_lr3e-4': (2.5, 1.0, 0.5),
    'lion_LR1e-3': (),
}


@pytest.fixture
def show():
    hosts = []

    def open_picker(**arguments):
        host = Host(draw_run_picker, left=10.0, top=10.0, width=360.0, height=400.0, **arguments)
        hosts.append(host)
        host.frame()
        return host

    yield open_picker
    for host in hosts:
        host.close()


def boxes(host, view=run_row):
    """Screen boxes of the drawn `view`s, top to bottom."""
    body = view.__gui_definition__[0]
    graph = host.cache.graph
    shown = [(*graph.origin(node), *graph.rect(node)[2:]) for node, record in host.cache.records.items()
             if record[2] is body]
    return sorted(shown, key=lambda box: (box[1], box[0]))


def press(host, box, where=0.5, **arguments):
    """Press and release at `where` across `box`; the press frame's result."""
    x, y, width, height = box
    point = (x + width * where, y + height / 2)
    host.cache.executor.end_frame()
    host.frame(point, **arguments)
    result = host.frame(point, True)
    host.cache.executor.end_frame()
    host.frame(point, False)
    return result


def test_press_toggles_a_run_in_place(show):
    chosen = []
    host = show(input_value=chosen, options=RUNS)
    assert len(boxes(host)) == len(RUNS)
    assert press(host, boxes(host)[1]) == (True, chosen) and chosen == ['adam_lr1e-3']
    assert press(host, boxes(host)[0]) == (True, chosen) and chosen == ['adam_lr1e-3', 'adam_lr3e-4']
    assert press(host, boxes(host)[1]) == (True, chosen) and chosen == ['adam_lr3e-4']
    assert host.result == (False, chosen) and host.result[1] is chosen


@pytest.mark.parametrize('query, count', [('sgd', 1), ('LR1E-3', 2), ('adam 3e-4', 1), ('nothing', 0), ('', 4)])
def test_search_matches_every_word_in_any_case(show, query, count):
    host = show(input_value=[], options=RUNS, query=query)
    assert len(boxes(host)) == count


def test_choices_hidden_by_the_search_stay_and_can_be_dropped(show):
    chosen = ['adam_lr3e-4']
    host = show(input_value=chosen, options=RUNS, query='sgd')
    assert len(boxes(host, draw_chip)) == 1
    row = boxes(host)[0]
    assert press(host, row) == (True, chosen) and chosen == ['adam_lr3e-4', 'sgd_lr3e-4']
    assert len(boxes(host, draw_chip)) == 1 and boxes(host)[0] == row      # the rows stay put
    assert press(host, boxes(host, draw_chip)[0], where=.95) == (True, chosen) and chosen == ['sgd_lr3e-4']
    assert not boxes(host, draw_chip) and len(boxes(host)) == 1
    host.frame(query='')
    assert not boxes(host, draw_chip) and len(boxes(host)) == len(RUNS)


def test_typed_search_is_kept_by_the_view(show):
    host = show(input_value=[], options=RUNS)
    (field,) = (box for box in boxes(host, draw_str))
    press(host, field)
    host.frame(text='lion')
    host.frame(keys=[(ENTER, 0)])
    host.frame()
    assert len(boxes(host)) == 1


def test_order_button_ranks_by_last_value_and_back(show):
    chosen = []
    host = show(input_value=chosen, options=RUNS)
    (order,) = boxes(host, draw_button)
    press(host, order)
    for at in range(len(RUNS)):
        press(host, boxes(host)[at])
    assert chosen == ['sgd_lr3e-4', 'adam_lr3e-4', 'adam_lr1e-3', 'lion_LR1e-3']    # 0.5, 1.0, 1.5, none
    chosen.clear()
    press(host, order)
    press(host, boxes(host)[0])
    assert chosen == ['adam_lr3e-4']


def test_empty_and_omitted(show):
    assert show().result == (False, [])
    assert show(input_value=[], options={}).result == (False, [])
    host = show(options=RUNS)
    assert press(host, boxes(host)[2])[0]
    assert host.result == (False, ['sgd_lr3e-4'])


def test_no_idle_runs(show):
    host = show(input_value=[], options=RUNS)
    press(host, boxes(host)[0])
    host.frame()
    executor = host.cache.executor
    before = executor.runs
    host.frame()
    host.frame()
    assert executor.runs == before
