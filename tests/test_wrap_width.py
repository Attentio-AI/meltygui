"""`width=None` on the value views: a field between two buttons takes the width of its content.

The app is a row at (10, 10): a wrapping button, the field, a wrapping button.
"""
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.choice_view import ARROW, draw_dropdown
from meltygui.view.common.color_picker_view import draw_color
from meltygui.view.common.value_view import LEAD, PAD, draw_bool, draw_float, draw_int, draw_str

ROW = 13.0 + 2.0 * LEAD             # a value view's row at the test context's font (13 high)
LEFT, TOP = 10.0, 10.0
MODES = ('Source', 'Preview', 'Both')


def text(label):
    return imgui.core._box_text(label).x


CASES = {
    'str': (draw_str, 'Sunrise', (), lambda: text('Sunrise') + 2.0 * PAD),
    'bool': (draw_bool, True, (), lambda: max(text(' True'), text(' False')) + 2.0 * PAD),
    'int': (draw_int, 42, (), lambda: text('42') + 2.0 * PAD),
    'float': (draw_float, 0.75, (), lambda: text('0.75') + 2.0 * PAD),
    'color': (draw_color, (0.15, 0.62, 1.4), (), lambda: 2.0 * ROW),
    'dropdown': (draw_dropdown, 'Source', (MODES,), lambda: text('Preview') + 3.0 * PAD + text(ARROW)),
}


def app(input_value=None, field=None, args=(), **size):
    draw_button('Before', name='before', width=None)
    imgui.same_line()
    edit = field(input_value, *args, name='field', **size)
    imgui.same_line()
    draw_button('After', name='after', width=None)
    return edit


def rect(host, view, name=None):
    body = view.__gui_definition__[0]
    found = [node for node, record in host.cache.records.items() if record[2] is body]
    if name is not None:
        found = [node for node in found if name in repr(node)]
    found.sort(key=lambda node: host.cache.graph.rect(node)[0])
    return [tuple(host.cache.graph.rect(node)) for node in found]


@pytest.fixture
def show():
    hosts = []

    def make(case, **size):
        view, value, args, _ = CASES[case]
        hosts.append(Host(app, **{'input_value': value, 'field': view, 'args': args, **size}))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


@pytest.mark.parametrize('case', CASES)
def test_a_wrapping_field_sits_between_two_buttons(show, case):
    host = show(case, width=None)
    view, _, _, wide = CASES[case]
    (field,) = rect(host, view)
    before, after = rect(host, draw_button)
    assert field[2:] == pytest.approx((wide(), ROW), abs=3.0)
    spacing = field[0] - (before[0] + before[2])
    assert spacing >= 0.0
    assert after[0] - (field[0] + field[2]) == pytest.approx(spacing, abs=1.0)


@pytest.mark.parametrize('case', CASES)
def test_wrapping_both_axes(show, case):
    host = show(case, width=None, height=None)
    view, _, _, wide = CASES[case]
    (field,) = rect(host, view)
    assert field[2:] == pytest.approx((wide(), ROW), abs=3.0)


@pytest.mark.parametrize('case', CASES)
def test_a_fixed_width_is_kept(show, case):
    host = show(case, width=150.0)
    view = CASES[case][0]
    (field,) = rect(host, view)
    assert field[2] == 150.0


def test_typed_text_widens_the_field(show):
    host = show('str', width=None)
    (field,) = rect(host, draw_str)
    first = field[2]
    host.click(field[0] + 5.0, field[1] + 5.0)
    host.frame(text='abcdefgh')
    host.frame()
    (field,) = rect(host, draw_str)
    assert 'abcdefgh' in host.result[1]
    assert field[2] == pytest.approx(text(host.result[1]) + 2.0 * PAD, abs=3.0)
    assert field[2] > first


def test_an_empty_text_stays_clickable(show):
    host = show('str', width=None, input_value='')
    (field,) = rect(host, draw_str)
    assert field[2] >= ROW - 1.0
