"""`draw_run_picker` (view/common/run_picker_view.py): search narrows the list, never the shortlist."""
import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.rust import draw_run_picker
from meltygui.view.common.checklist_view import draw_checklist
from meltygui.view.common.run_picker_view import matches
from strict_views import failures  # noqa: F401

pytestmark = pytest.mark.usefixtures('failures')

L, T, W, H = 10.0, 10.0, 220.0, 300.0
ROW = 13.0 + 4.0                                    # a row at the test font
RUNS = {name: (1.0, 0.5) for name in ('alpha-1', 'alpha-2', 'beta-1', 'Beta-2', 'gamma')}


def test_every_word_must_match_case_aside():
    assert matches(RUNS, '') == tuple(RUNS)
    assert matches(RUNS, 'beta') == ('beta-1', 'Beta-2')
    assert matches(RUNS, 'A 2') == ('alpha-2', 'Beta-2')
    assert matches(RUNS, 'zeta') == ()


@pytest.fixture
def host():
    made = Host(draw_run_picker, input_value=[], options=RUNS, left=L, top=T, width=W, height=H)
    yield made
    made.close()


def search(host, text):
    host.click(L + 20.0, T + ROW / 2)
    host.frame(keys=[(glfw.KEY_A, glfw.MOD_CONTROL)])
    host.frame(text=text)


def press_row(host, row):
    body = draw_checklist.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    y = T + host.cache.graph.rect(node)[1] + (row + .5) * ROW
    host.frame((L + 30.0, y), True)
    return host.frame((L + 30.0, y), False)


def test_a_search_keeps_choices_made_before_it(host):
    chosen = host.arguments['input_value']
    search(host, 'beta')
    press_row(host, 1)
    assert chosen == ['Beta-2']
    search(host, 'gamma')
    changed, value = press_row(host, 0)
    assert value is chosen and chosen == ['Beta-2', 'gamma']


def test_a_search_with_no_match_leaves_the_shortlist(host):
    chosen = host.arguments['input_value']
    press_row(host, 0)
    search(host, 'zeta')
    assert host.frame()[1] is chosen and chosen == ['alpha-1']


def test_missing_and_empty_options():
    made = Host(draw_run_picker, input_value=None, options={}, left=L, top=T, width=W, height=H)
    assert made.frame() == (False, [])
    made.close()
