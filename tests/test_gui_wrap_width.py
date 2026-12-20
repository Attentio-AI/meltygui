"""A value view with `width=None` is as wide as what it shows, not a 1 px line (value_view.high).

One view at (10, 10) per case, driven through the GL test host.
"""
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui.view.common.choice_view import draw_dropdown
from meltygui.view.common.value_view import LEAD, PAD, draw_bool, draw_float, draw_int, draw_str, draw_value

ROW = 13.0 + 2.0 * LEAD         # a value view's row at the test context's font
LEFT, TOP = 10.0, 10.0
CHOICES = ('North', 'East')

# view, value, extra arguments, text it shows
CASES = {
    'dropdown': (draw_dropdown, 'North', dict(choices=CHOICES), 'North'),
    'str': (draw_str, 'Hello there', {}, 'Hello there'),
    'int': (draw_int, 1234, {}, '1234'),
    'float': (draw_float, 1.5, {}, '1.5'),
    'bool': (draw_bool, True, {}, ' False'),
    'value': (draw_value, (1, 2), {}, '(1, 2)'),
}


@pytest.fixture
def show():
    hosts = []

    def make(case, **size):
        view, value, extra, text = CASES[case]

        def app(input_value=None, **arguments):
            return view(input_value, name='value', left=LEFT, top=TOP, **extra, **arguments)
        hosts.append(Host(app, input_value=value, **size))
        hosts[-1].frame()
        host = hosts[-1]
        body = view.__gui_definition__[0]
        (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
        return tuple(host.cache.graph.rect(node)[2:]), imgui.calc_text_size(text).x
    yield make
    for host in hosts:
        host.close()


@pytest.mark.parametrize('case', CASES)
def test_a_wrapping_value_view_is_as_wide_as_its_text(show, case):
    (width, height), text = show(case, width=None, height=None)
    assert width >= text + 2.0 * PAD - 1.0
    assert width <= text + 80.0                 # the text, its padding and a chevron at most
    assert height == pytest.approx(ROW, abs=1.0)


@pytest.mark.parametrize('case', CASES)
def test_one_axis_can_wrap_alone(show, case):
    (width, height), text = show(case, width=None, height=40.0)
    assert width >= text + 2.0 * PAD - 1.0 and height == 40.0
    (width, height), _ = show(case, width=90.0, height=None)
    assert width == 90.0 and height == pytest.approx(ROW, abs=1.0)


@pytest.mark.parametrize('case', CASES)
def test_a_fixed_size_is_kept(show, case):
    (width, height), _ = show(case, width=100.0, height=30.0)
    assert (width, height) == (100.0, 30.0)
