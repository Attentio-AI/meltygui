"""`draw_query` (view/common/query_view.py): typing, Clear and a query the caller replaces, driven
through the GL test host as a pane of a file browser calls it."""
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.query_view import CLEAR as CLEAR_LABEL, draw_query
from meltygui.view.common.value_view import PAD, draw_str

PATHS = ('docs/APPS.md', 'examples/gui_query.py', 'meltygui/view/common/query_view.py')
FIELD = (120.0, 8.0)            # a point on the field, right of the button
CLEAR = (8.0, 8.0)              # a point on the Clear button


@gui(listen=())
def pane(input_value: str, shown: list = None):
    """A pane's query and what it lets through, as the example's `pane` does."""
    _, query = draw_query(input_value, name='query')
    shown[:] = [path for path in PATHS if query in path]
    return query != input_value, query


@pytest.fixture
def browse():
    hosts = []

    def make(query):
        shown = []
        hosts.append(Host(pane, input_value=query, shown=shown))
        return hosts[-1], shown
    yield make
    for host in hosts:
        host.close()


def test_the_results_follow_each_keystroke(browse):
    host, shown = browse('')
    assert len(shown) == 3
    host.click(*FIELD)
    host.frame(text='q')
    assert host.arguments['input_value'] == 'q'
    assert shown == list(PATHS[1:])
    host.frame(text='uery_')
    assert shown == [PATHS[2]]


def test_clear_empties_the_query_and_the_results_follow(browse):
    host, shown = browse('')
    host.click(*FIELD)
    host.frame(text='query_')
    assert shown == [PATHS[2]]
    host.click(*CLEAR)
    host.frame()
    assert host.arguments['input_value'] == ''
    assert len(shown) == 3


def test_clear_on_a_query_that_was_never_typed(browse):
    host, shown = browse('view')
    assert shown == [PATHS[2]]
    host.click(*CLEAR)
    host.frame()
    assert host.arguments['input_value'] == ''
    assert len(shown) == 3


def test_a_query_the_caller_replaces_is_shown_while_typing(browse):
    host, shown = browse('')
    host.click(*FIELD)
    host.frame(text='doc')
    host.frame(input_value='.py')         # a saved search was picked
    assert shown == list(PATHS[1:])
    host.frame(text='x')                  # typing goes on from the replaced query
    assert host.arguments['input_value'] == '.pyx'


def widths(host):
    """(button, field) widths as laid out."""
    found = []
    for body in (draw_button.__gui_definition__[0], draw_str.__gui_definition__[0]):
        (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
        found.append(host.cache.graph.rect(node)[2])
    return tuple(found)


def test_a_wrapping_row_keeps_its_text_and_room_to_type():
    host = Host(lambda **arguments: draw_query(name='query', **arguments), input_value='wrapped', width=None)
    try:
        host.frame()
        button, field = widths(host)
        assert button == pytest.approx(imgui.calc_text_size(CLEAR_LABEL).x + 2.0 * PAD, abs=1.0)
        assert field >= imgui.calc_text_size('wrapped').x + 2.0 * PAD
    finally:
        host.close()
