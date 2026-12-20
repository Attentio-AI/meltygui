"""A value view with `width=None` is as wide as its content (value_view.fit), as `draw_button` is:
never the 1 px line that a wrapping box of draw list shapes measures when nothing reserves its width."""
import pytest

import meltygui.core.windowing.window_constants as glfw
import meltygui_imgui as imgui
from editor_host import Host
from meltygui.view.common.choice_view import ARROW, draw_dropdown
from meltygui.view.common.value_view import PAD, REPR, draw_bool, draw_float, draw_int, draw_none, draw_str, draw_value

CHOICES = ('North', 'Northeast by east', 'East')
VIEWS = {
    'dropdown': (draw_dropdown, lambda: dict(input_value='North', choices=CHOICES)),
    'str': (draw_str, lambda: dict(input_value='hello world')),
    'bool': (draw_bool, lambda: dict(input_value=True)),
    'int': (draw_int, lambda: dict(input_value=12345)),
    'float': (draw_float, lambda: dict(input_value=1.5)),
    'none': (draw_none, lambda: dict(input_value=None)),
    'value': (draw_value, lambda: dict(input_value=CHOICES)),
}
TEXT = {'dropdown': 'Northeast by east' + ARROW, 'str': 'hello world', 'bool': ' False', 'int': '12345', 'float': '1.5', 'none': 'None', 'value': REPR.repr(CHOICES)}
measured = {}


def app(name='str', **more):
    view, arguments = VIEWS[name]
    measured['text'] = imgui.core._box_text(TEXT[name]).x
    return view(name=name, left=10.0, top=10.0, width=None, height=None, **arguments(), **more)


def size(host, name):
    body = VIEWS[name][0].__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return host.cache.graph.rect(node)[2:]


@pytest.mark.parametrize('name', list(VIEWS))
def test_a_wrapping_value_view_is_as_wide_as_its_content(name):
    host = Host(app, name=name)
    try:
        host.frame()
        width, height = size(host, name)
        assert height > 8.0
        assert width >= measured['text'] + 2.0 * PAD - 1.0, (name, width)
        assert width < measured['text'] + 4.0 * PAD + 20.0, (name, width)
    finally:
        host.close()


def test_a_fixed_or_filling_width_is_the_callers_and_a_wrapped_one_is_never_a_line():
    def edges(**more):
        def view():
            draw_str('', name='str', left=10.0, top=10.0, **more)
            draw_dropdown('', name='dropdown', left=10.0, top=60.0, choices=(), **more)
        host = Host(view)
        try:
            host.frame()
            return size(host, 'str'), size(host, 'dropdown')
        finally:
            host.close()
    for found in edges(width=None, height=None), edges(width=None, height=30.0):
        assert all(width >= 2.0 * PAD and height > 8.0 for width, height in found)      # empty content
    assert all(width == 200.0 for width, _ in edges(width=200.0))
    assert all(width == 200.0 and height == 30.0 for width, height in edges(width=200.0, height=30.0))


def test_a_wrapped_field_grows_as_it_is_typed_in_and_keeps_its_text_in_sight():
    host = Host(app, name='str')
    try:
        host.frame()
        host.click(20.0, 18.0)
        host.frame(keys=[(glfw.KEY_END, 0)])
        for letter in ' and more':
            host.frame(text=letter)
        host.frame()
        body = VIEWS['str'][0].__gui_definition__[0]
        (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
        field = host.cache.states[node].field
        assert field.text.endswith(' and more') and field.shift == 0.0
    finally:
        host.close()
