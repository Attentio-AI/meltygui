"""With `width=None` the value views and the dropdown take their natural width (content plus padding), as
`draw_button` does; a fixed width and a fill are kept. Driven through the GL test host."""
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui.view.common.choice_view import ARROW, draw_dropdown
from meltygui.view.common.value_view import PAD, draw_bool, draw_float, draw_int, draw_none, draw_str, draw_value

LEFT, TOP = 10.0, 10.0
CHOICES = ('North', 'East', 'Southwest')


def text(string):
    return imgui.core._box_text(string).x


def chip():
    return max(text(' True'), text(' False')) + 2.0 * PAD


# view, its input, the natural width of that input
CASES = {
    'bool': (draw_bool, True, chip),
    'int': (draw_int, 12345, lambda: text('12345') + 2.0 * PAD),
    'float': (draw_float, 1.5, lambda: text('1.5') + 2.0 * PAD),
    'str': (draw_str, 'Some text', lambda: text('Some text') + 2.0 * PAD),
    'dropdown': (draw_dropdown, 'North', lambda: text('Southwest') + PAD + text(ARROW) + 2.0 * PAD),
}


def measure(view, value, **size):
    extra = {'choices': CHOICES} if view is draw_dropdown else {}
    host = Host(lambda **a: view(name='v', left=LEFT, top=TOP, **a), input_value=value, **extra, **size)
    try:
        host.frame()
        body = view.__gui_definition__[0]
        (node,) = [n for n, record in host.cache.records.items() if record[2] is body]
        return tuple(host.cache.graph.rect(node)[2:])
    finally:
        host.close()


@pytest.mark.parametrize('kind', CASES)
def test_wrap_takes_the_natural_width(kind):
    view, value, natural = CASES[kind]
    width, height = measure(view, value, width=None, height=None)
    assert width == pytest.approx(natural(), abs=1.0) and height > 0.0


@pytest.mark.parametrize('kind', CASES)
def test_a_fixed_width_and_a_fill_are_kept(kind):
    view, value, _ = CASES[kind]
    assert measure(view, value, width=77.0, height=None)[0] == 77.0
    assert measure(view, value, width=1e8, height=None)[0] > 500.0


def test_an_empty_text_is_still_a_field():
    width, _ = measure(draw_str, '', width=None, height=None)
    assert width > 2.0 * PAD + 4.0


def test_no_choices_is_still_a_box():
    host = Host(lambda **a: draw_dropdown(name='v', left=LEFT, top=TOP, **a), input_value=None, choices=(), width=None, height=None)
    host.frame()
    body = draw_dropdown.__gui_definition__[0]
    (node,) = [n for n, record in host.cache.records.items() if record[2] is body]
    width = host.cache.graph.rect(node)[2]
    host.close()
    assert width >= 2.0 * PAD + text(ARROW)


@pytest.mark.parametrize('view, value', [(draw_none, None), (draw_value, object())])
def test_read_only_views_wrap_too(view, value):
    width, _ = measure(view, value, width=None, height=None)
    assert width > 2.0 * PAD
