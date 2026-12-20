"""A value view that wraps (`width=None`) is as wide as what it shows: its text and padding, the
dropdown's widest choice and arrow, the bool's chip. A fixed width is kept, and each axis wraps alone.

One view at (10, 10) per case, driven through the GL test host like the button's tests.
"""
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui.view.common.choice_view import ARROW, draw_dropdown
from meltygui.view.common.value_view import DIGITS, LEAD, PAD, draw_bool, draw_float, draw_int, draw_str

ROW = 13.0 + 2.0 * LEAD                 # value_view.row() at the test context's font (ImGui's own, 13 high)
LEFT, TOP = 10.0, 10.0
CHOICES = ('North', 'East', 'Southwest')


def text(string):
    return imgui.core._box_text(string).x


# name -> (view, the value, the width of what it shows)
VIEWS = {
    'str': (draw_str, 'Hello there', lambda: text('Hello there') + 2 * PAD),
    'empty str': (draw_str, '', lambda: 2 * PAD),
    'int': (draw_int, 12345, lambda: text('12345') + 2 * PAD),
    'float': (draw_float, 3.25, lambda: text(format(3.25, DIGITS)) + 2 * PAD),
    'bool': (draw_bool, True, lambda: max(text(' True'), text(' False')) + 2 * PAD),
    'dropdown': (draw_dropdown, 'North', lambda: max(text(c) for c in CHOICES) + 3 * PAD + text(ARROW)),
}


def make(view, value, **size):
    extra = {'choices': CHOICES} if view is draw_dropdown else {}

    def app(input_value=None, **kept):
        return view(input_value, name='view', left=LEFT, top=TOP, **extra, **kept)
    host = Host(app, input_value=value, **size)
    host.frame()
    body = view.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return host, tuple(host.cache.graph.rect(node)[2:])


@pytest.fixture
def shown():
    hosts = []

    def make_one(name, **size):
        view, value, wide = VIEWS[name]
        host, found = make(view, value, **size)
        hosts.append(host)
        return found, wide()
    yield make_one
    for host in hosts:
        host.close()


@pytest.mark.parametrize('name', VIEWS)
def test_a_wrapping_width_is_what_the_view_shows(shown, name):
    found, wide = shown(name, width=None, height=None)
    assert found == pytest.approx((wide, ROW), abs=1.0)


@pytest.mark.parametrize('name', VIEWS)
def test_a_wrapping_width_with_a_fixed_height(shown, name):
    found, wide = shown(name, width=None, height=40.0)
    assert found == pytest.approx((wide, 40.0), abs=1.0)


@pytest.mark.parametrize('name', VIEWS)
def test_a_wrapping_height_with_a_fixed_width(shown, name):
    found, _ = shown(name, width=200.0, height=None)
    assert found == (200.0, ROW)


@pytest.mark.parametrize('name', VIEWS)
def test_a_fixed_size_is_kept(shown, name):
    found, _ = shown(name, width=120.0, height=30.0)
    assert found == (120.0, 30.0)


@pytest.mark.parametrize('name', VIEWS)
def test_a_minimum_width_holds_a_wrapped_view(shown, name):
    found, wide = shown(name, width=None, height=None, min_width=300.0)
    assert found[0] == 300.0 and found[0] > wide
