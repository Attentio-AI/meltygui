"""The value views on a wrapping axis (value_view.py `fit`): `width=None` is the control's own width,
`height=None` its row, and each axis is independent of the other. Fixed sizes are kept.

Each view is one call at (10, 10), driven through the GL test host.
"""
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui.view.common.choice_view import ARROW, draw_dropdown
from meltygui.view.common.value_view import LEAD, PAD, draw_bool, draw_float, draw_int, draw_str

# A value view's row at the font of the test's ImGui context (ImGui's own, 13 high).
ROW = 13.0 + 2.0 * LEAD

LEFT, TOP = 10.0, 10.0
CHOICES = ('North', 'East', 'Southwest')
WIDE = 100.0, 40.0


def text(string):
    return imgui.calc_text_size(string).x


def app(shape, **arguments):
    return shape(name='view', left=LEFT, top=TOP, **arguments)


# view, a value, the text its width is at least, extra arguments
VIEWS = {
    'dropdown': (draw_dropdown, 'North', 'Southwest' + ARROW, {'choices': CHOICES}),
    'str': (draw_str, 'hello', 'hello', {}),
    'bool': (draw_bool, True, ' False', {}),
    'int': (draw_int, 1234, '1234', {}),
    'float': (draw_float, 2.5, '2.5', {}),
}


@pytest.fixture
def show():
    hosts = []

    def make(kind, value=None, **size):
        view, first, _, more = VIEWS[kind]
        host = Host(app, shape=view, input_value=first if value is None else value, **more, **size)
        host.frame()
        hosts.append(host)
        return host
    yield make
    for host in hosts:
        host.close()


def size(host):
    body = host.arguments['shape'].__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return tuple(host.cache.graph.rect(node)[2:])


@pytest.mark.parametrize('kind', VIEWS)
def test_wrapping_both_axes_is_the_controls_own_size(show, kind):
    width, height = size(show(kind, width=None, height=None))
    assert height == pytest.approx(ROW, abs=1.0)
    assert width >= text(VIEWS[kind][2]) + 2.0 * PAD - 1.0
    assert width <= text(VIEWS[kind][2]) + 4.0 * PAD + text(ARROW) + 20.0       # and not much more


@pytest.mark.parametrize('kind', VIEWS)
def test_width_wraps_with_a_fixed_height(show, kind):
    width, height = size(show(kind, width=None, height=WIDE[1]))
    assert height == WIDE[1]
    assert width >= text(VIEWS[kind][2]) + 2.0 * PAD - 1.0


@pytest.mark.parametrize('kind', VIEWS)
def test_height_wraps_with_a_fixed_width(show, kind):
    assert size(show(kind, width=WIDE[0], height=None)) == pytest.approx((WIDE[0], ROW), abs=1.0)


@pytest.mark.parametrize('kind', VIEWS)
def test_fixed_sizes_are_kept(show, kind):
    assert size(show(kind, width=WIDE[0], height=WIDE[1])) == WIDE


def test_an_empty_text_is_still_a_field_to_click(show):
    width, height = size(show('str', '', width=None, height=None))
    assert width >= text('0000') + 2.0 * PAD - 1.0
    host = show('str', '', width=None, height=None)
    host.click(LEFT + 5.0, TOP + 5.0)
    host.frame(text='a')
    assert host.result == (True, 'a')


def test_a_text_is_as_wide_as_what_it_says(show):
    short = size(show('str', 'abcdefgh', width=None, height=None))[0]
    long = size(show('str', 'abcdefghijklmnop', width=None, height=None))[0]
    assert long - short == pytest.approx(text('abcdefghijklmnop') - text('abcdefgh'), abs=1.0)


def test_a_boolean_does_not_move_its_edge_on_a_flip(show):
    assert size(show('bool', True, width=None, height=None)) == size(show('bool', False, width=None, height=None))


def test_a_dropdown_is_as_wide_as_its_widest_choice(show):
    widths = {size(show('dropdown', choice, width=None, height=None))[0] for choice in CHOICES}
    assert len(widths) == 1
    assert widths.pop() >= text('Southwest') + text(ARROW) + 2.0 * PAD
