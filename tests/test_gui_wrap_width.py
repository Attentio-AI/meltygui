"""The value views and the dropdown on a wrapping width (`width=None`): as wide as their content, never a sliver.

Each view is one app at (10, 10), driven through the GL test host. A fixed width and a fill keep their size.
"""
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui.view.common.choice_view import draw_dropdown
from meltygui.view.common.value_view import PAD, draw_bool, draw_float, draw_int, draw_str

LEFT, TOP = 10.0, 10.0
FILL = 1e8
CHOICES = ('North', 'East', 'South', 'West')
VIEWS = {
    'bool': (draw_bool, True, {}),
    'int': (draw_int, 42, {}),
    'float': (draw_float, 0.75, {}),
    'str': (draw_str, 'Sunrise', {}),
    'dropdown': (draw_dropdown, 'East', {'choices': CHOICES}),
}
EMPTY = {
    'int': (draw_int, 0, {}),
    'str': (draw_str, '', {}),
    'dropdown': (draw_dropdown, None, {'choices': ()}),
}
TEXT = {'bool': ' False', 'int': '42', 'float': '0.75', 'str': 'Sunrise', 'dropdown': 'South'}


@pytest.fixture
def show():
    hosts = []

    def make(table, name, **size):
        view, value, more = table[name]
        hosts.append(Host(view, input_value=value, name='box', left=LEFT, top=TOP, **more, **size))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def size(host, view):
    body = view.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return tuple(host.cache.graph.rect(node)[2:])


@pytest.mark.parametrize('name', VIEWS)
def test_a_wrapping_width_is_as_wide_as_the_text(show, name):
    host = show(VIEWS, name, width=None, height=None)
    wide, high = size(host, VIEWS[name][0])
    assert wide >= imgui.calc_text_size(TEXT[name]).x + 2.0 * PAD
    assert wide < 160.0 and high > 13.0


@pytest.mark.parametrize('name', VIEWS)
def test_a_fixed_width_and_a_fill_keep_their_size(show, name):
    view = VIEWS[name][0]
    assert size(show(VIEWS, name, width=160.0, height=None), view)[0] == 160.0
    assert size(show(VIEWS, name, width=FILL, height=None), view)[0] > 160.0


@pytest.mark.parametrize('name', EMPTY)
def test_an_empty_value_wraps_to_something_to_click(show, name):
    host = show(EMPTY, name, width=None, height=None)
    assert size(host, EMPTY[name][0])[0] >= imgui.calc_text_size('0000').x + 2.0 * PAD


def test_a_wrapped_number_is_clicked_and_typed_into(show):
    host = show(VIEWS, 'int', width=None, height=None)
    host.click(LEFT + 6.0, TOP + 6.0)
    host.frame()
    host.frame(text='7')
    host.frame(keys=[(257, 0)])
    assert host.arguments['input_value'] == 7


def test_the_box_does_not_move_per_keystroke_while_typing(show):
    host = show(VIEWS, 'str', width=None, height=None)
    host.click(LEFT + 6.0, TOP + 6.0)
    widths = []
    for char in 'abcdefghij':
        host.frame(text=char)
        host.frame()
        widths.append(size(host, draw_str)[0])
    assert widths[0] > 2.0 * PAD and widths[-1] > widths[0]
    assert len(set(widths)) < len(widths) // 2 + 1     # grows in steps, not at each key
