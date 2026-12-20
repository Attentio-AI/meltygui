"""`draw_run_picker` (view/common/run_picker_view.py): search, shortlist, and a shortlist that survives the search."""
import pytest
from editor_host import Host

import meltygui.core.windowing.window_constants as glfw
from explorer_support import clean, nodes, where

from meltygui.rust import draw_check, draw_chip, draw_run_picker
from meltygui.view.common.run_picker_view import matches

RUNS = {f'lr{lr}-seed{seed}': (1.0, 0.5) for lr in ('1e-3', '3e-4') for seed in range(3)}


@pytest.fixture
def show():
    hosts = []

    def make(selection, options=RUNS):
        host = Host(draw_run_picker, input_value=selection, options=options, left=10.0, top=10.0, width=300.0, height=400.0)
        hosts.append(host)
        host.frame()                                # the shelf of chips is measured in the first frame
        clean(host)
        return host
    yield make
    for host in hosts:
        clean(host)
        host.close()


def rows(host, view=draw_check):
    return sorted((where(host, node) for node in nodes(host, view)), key=lambda box: (box[1], box[0]))


def press(host, box, at=.5):
    x, y, w, h = box
    host.click(x + w * at, y + h * .5)


def search(host, text):
    host.click(40.0, 18.0)
    host.frame(text=text)
    host.frame()


def test_words_match_in_any_order_and_case():
    assert matches('SEED1 lr1', RUNS) == ('lr1e-3-seed1',)
    assert matches('', RUNS) == tuple(RUNS)
    assert matches('nothing', RUNS) == ()


def test_the_shortlist_survives_a_search(show):
    chosen = ['lr3e-4-seed2']
    host = show(chosen)
    assert len(rows(host)) == len(RUNS)
    search(host, 'seed0')
    assert len(rows(host)) == 2                     # the list is filtered, the chip still shows the hidden choice
    assert len(rows(host, draw_chip)) == 1
    press(host, rows(host)[1])
    assert chosen == ['lr3e-4-seed2', 'lr3e-4-seed0'] and host.arguments['input_value'] is chosen
    host.click(40.0, 18.0)
    host.frame(keys=[(glfw.KEY_END, 0)] + [(glfw.KEY_BACKSPACE, 0)] * 5)  # clear the search
    host.frame()
    assert len(rows(host)) == len(RUNS) and len(rows(host, draw_chip)) == 2
    assert chosen == ['lr3e-4-seed2', 'lr3e-4-seed0']


def test_a_chip_removes_its_run(show):
    chosen = ['lr1e-3-seed0', 'lr1e-3-seed1']
    host = show(chosen)
    press(host, rows(host, draw_chip)[0], at=.95)
    assert chosen == ['lr1e-3-seed1']


def test_rows_stay_put_while_the_shortlist_grows(show):
    chosen = []
    host = show(chosen)
    before = rows(host)
    for index in (0, 1, 2, 3):
        press(host, rows(host)[index])
        host.frame()
    assert chosen == list(RUNS)[:4]
    assert [box[1] for box in rows(host)] == [box[1] for box in before]
    shelf = rows(host, draw_chip)
    assert shelf and min(box[1] for box in shelf) >= max(box[1] + box[3] for box in rows(host))

def test_a_new_chip_row_settles_in_the_press(show):
    names = {f'Run {n:02d}': (1.0,) for n in range(100)}
    chosen = ['Run 02', 'Run 13']
    host = Host(draw_run_picker, input_value=chosen, options=names, left=0.0, top=0.0, width=225.0, height=460.0)
    try:
        host.frame()
        host.click(40.0, 8.0)
        host.frame(text='Run 95')
        host.frame()
        shelf = rows(host, draw_chip)
        x, y, w, h = rows(host)[0]
        executor = host.cache.executor
        executor.end_frame()
        host.frame((x + 16.0, y + h * .5), True)
        assert not executor.end_frame()                 # no view ran twice in the press frame
        chips = rows(host, draw_chip)
        assert chosen[-1] == 'Run 95' and len({box[1] for box in chips}) > len({box[1] for box in shelf})
        assert max(box[1] + box[3] for box in chips) == pytest.approx(460.0)    # the new row is inside the pane
        host.frame((x + 16.0, y + h * .5), False)
        assert not executor.end_frame()
        settled = rows(host), rows(host, draw_chip)
        assert max(box[1] + box[3] for box in settled[0]) <= min(box[1] for box in settled[1])
        before = executor.runs
        host.frame()
        assert executor.runs == before                  # settled: nothing woken after the release
        assert (rows(host), rows(host, draw_chip)) == settled
        clean(host)
    finally:
        host.close()


def test_empty_and_missing_options(show):
    assert show([], options={}).result == (False, [])
    assert show([], options=None).result == (False, [])
    assert show(None).result == (False, None)


def test_no_idle_runs(show):
    host = show(['lr1e-3-seed0'])
    host.frame()
    executor = host.cache.executor
    before = executor.runs
    host.frame()
    assert executor.runs == before
