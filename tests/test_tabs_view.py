"""`draw_tabs` (view/common/tabs_view.py): a press selects the tab's own value, also when two tabs
share a label, and a wrapping strip is as wide as its tabs. One strip at (10, 10) in the GL test host."""
import pytest

from editor_host import Host
from meltygui.view.common.tabs_view import GAP, draw_tabs, spans, tab
from meltygui.view.common.choice_view import entries

FILES = ('docs/README.md', 'src/README.md', 'src/main.py')
LEFT, TOP = 10.0, 10.0


def short(path):
    return path.rsplit('/', 1)[-1]


def app(input_value=None, **size):
    return draw_tabs(input_value, name='tabs', options=FILES, label=short, left=LEFT, top=TOP, **size)


@pytest.fixture
def host():
    host = Host(app, input_value=FILES[0], width=None)
    yield host
    host.close()


def centre(host, at):
    left, across = spans(entries(FILES, short), 1e8)[at]
    return LEFT + left + across * 0.5, TOP + 5.0


def tabs(host):
    body = tab.__gui_definition__[0]
    return [node for node, record in host.cache.records.items() if record[2] is body]


def test_a_tab_selects_its_own_value_when_labels_repeat(host):
    assert len(tabs(host)) == 3
    host.click(*centre(host, 1))
    host.frame()
    assert host.arguments['input_value'] == 'src/README.md'
    host.click(*centre(host, 0))
    host.frame()
    assert host.arguments['input_value'] == 'docs/README.md'
    host.click(*centre(host, 0))                        # the selected tab again: no change
    assert host.result == (False, 'docs/README.md')


def test_a_wrapping_strip_is_as_wide_as_its_tabs(host):
    body = draw_tabs.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    placed = spans(entries(FILES, short), 1e8)
    assert host.cache.graph.rect(node)[2] == pytest.approx(placed[-1][0] + placed[-1][1], abs=1.0)
    assert placed[1][0] == pytest.approx(placed[0][1] + GAP)


def test_empty_and_missing_values_draw(host):
    host.frame(input_value=None)
    Host(lambda: draw_tabs((), name='empty', left=0.0, top=0.0)).close()
