"""A1 intrinsic sizing: a value view called with `width=None` between two buttons is as wide as
what it shows (`value_view.wrap`), at the default and a larger style, and the next button follows it.
"""
import pytest

import meltygui_imgui as imgui

from editor_host import Host
from meltygui import gui, style
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.choice_view import draw_dropdown
from meltygui.view.common.color_picker_view import draw_color
from meltygui.view.common.value_view import PAD, draw_bool, draw_float, draw_int, draw_str

MODES = ('Source', 'Preview', 'Both')
FIELDS = {'str': (draw_str, 'Sunrise'), 'bool': (draw_bool, True), 'int': (draw_int, 42),
          'float': (draw_float, .75), 'color': (draw_color, (.15, .62, 1.4)),
          'dropdown': (draw_dropdown, 'Source')}


@gui(height=None)
def between(input_value: dict, field='str', large=False, w=None, h=None, least=0.):
    view, initial = FIELDS[field]
    args = (MODES,) if view is draw_dropdown else ()
    with style(font_size=5, margin=3) if large else style():
        draw_button('Reset', width=None)
        imgui.same_line()
        changed, value = view(input_value.get(field, initial), *args, width=w, height=h, min_width=least,
                               key=field)
        input_value[field] = value
        imgui.same_line()
        draw_button('After', width=None)


def rects(host, view):
    """(Reset, the field, After) as (x, y, width, height)."""
    errors = [(node, host.cache.invocations[node][0]) for node in host.cache.graph.windows()]
    assert not errors                                   # an error view takes no room: it would pass unseen
    found = {}
    for node, record in host.cache.records.items():
        found.setdefault(record[2], []).append(host.cache.graph.rect(node))
    reset, after = sorted(found[draw_button.__gui_definition__[0]])
    return reset, found[view.__gui_definition__[0]][0], after


@pytest.fixture
def show():
    hosts = []

    def make(**arguments):
        hosts.append(Host(between, input_value={}, **arguments))
        hosts[-1].frame()
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


@pytest.mark.parametrize('large', (False, True))
@pytest.mark.parametrize('field', tuple(FIELDS))
def test_the_next_button_follows_a_wrapping_field(show, field, large):
    host = show(field=field, large=large)
    reset, (x, y, width, height), after = rects(host, FIELDS[field][0])
    assert width > 2. * PAD
    assert after[0] - (x + width) == pytest.approx(x - (reset[0] + reset[2]), abs=1.)


@pytest.mark.parametrize('field', tuple(FIELDS))
def test_fixed_and_filling_axes_are_the_callers(show, field):
    host = show(field=field, w=180., h=52.)
    assert rects(host, FIELDS[field][0])[1][2:] == (180., 52.)
    host = show(field=field, w=180., h=None)
    assert rects(host, FIELDS[field][0])[1][2] == 180.
    host = show(field=field, w=1e8, h=None)
    reset, own, after = rects(host, FIELDS[field][0])
    assert own[2] > 300.


def test_larger_style_makes_a_wider_field(show):
    small = rects(show(field='str'), draw_str)[1][2]
    large = rects(show(field='str', large=True), draw_str)[1][2]
    assert large > small


def test_a_text_grows_as_it_is_typed_and_the_button_moves(show):
    host = show(field='str')
    _, (x, y, width, height), after = rects(host, draw_str)
    host.click(x + width - 3., y + height * .5)          # past the text: the caret goes to its end
    host.frame(text=' and sunset')
    host.frame()
    host.frame()
    assert host.arguments['input_value']['str'] == 'Sunrise and sunset'
    _, (_, _, wider, _), moved = rects(host, draw_str)
    assert wider > width + 20.
    assert moved[0] == pytest.approx(after[0] + wider - width, abs=1.)


def test_a_pick_does_not_move_the_next_button(show):
    host = show(field='dropdown')
    before = rects(host, draw_dropdown)[2][0]
    host.arguments['input_value']['dropdown'] = 'Both'
    host.arguments['input_value'] = dict(host.arguments['input_value'])
    host.frame()
    host.frame()
    assert rects(host, draw_dropdown)[2][0] == before


@pytest.mark.parametrize('field, initial, after', (('str', '', 'Z'), ('bool', False, True)))
def test_the_whole_min_width_is_the_field(show, field, initial, after):
    host = show(field=field, least=80.)
    host.arguments['input_value'] = {field: initial}
    host.frame()
    _, (x, y, width, height), _ = rects(host, FIELDS[field][0])
    assert width == 80.
    host.click(x + width - 4., y + height * .5)         # past the text, inside the minimum
    host.frame(text='Z' if field == 'str' else '')
    host.frame()
    assert host.arguments['input_value'][field] == after


@pytest.mark.parametrize('field', ('int', 'float'))
def test_a_number_grows_as_it_is_typed(show, field):
    host = show(field=field)
    _, (x, y, width, height), _ = rects(host, FIELDS[field][0])
    host.click(x + width * .5, y + height * .5)          # a click without a drag: type the number
    host.frame(text='1234567890')                        # replaces the selected number
    host.frame()
    _, (_, _, wider, _), _ = rects(host, FIELDS[field][0])
    assert wider > width + 20.


class Counted:
    """Values that count how often a view formats them."""
    calls = 0


class CountedInt(int, Counted):
    def __str__(self):
        Counted.calls += 1
        return int.__str__(self)


class CountedFloat(float, Counted):
    def __format__(self, spec):
        Counted.calls += 1
        return float.__format__(self, spec)


def counting_label(choice):
    Counted.calls += 1
    return str(choice)


SIZED = {'int': (draw_int, lambda: CountedInt(42), {}),
         'float': (draw_float, lambda: CountedFloat(.75), {}),
         'dropdown': (draw_dropdown, lambda: 1, {'choices': tuple(range(10_000)), 'label': counting_label})}


@pytest.mark.parametrize('width', (150., 1e8))
@pytest.mark.parametrize('field', tuple(SIZED))
def test_a_sized_view_formats_its_value_once(field, width):
    view, value, more = SIZED[field]
    Counted.calls = 0
    host = Host(view, input_value=value(), width=width, height=26., **more)
    try:
        host.frame()
        assert Counted.calls == 1                       # what the stock view does: the text it draws
    finally:
        host.close()


@pytest.mark.parametrize('width', (150., 1e8))
def test_a_sized_text_is_summarized_once(monkeypatch, width):
    from meltygui.view.common import value_view
    calls = []
    summary = value_view.summary
    monkeypatch.setattr(value_view, 'summary', lambda *a: calls.append(a) or summary(*a))
    host = Host(draw_str, input_value='Sunrise', width=width, height=26.)
    try:
        host.frame()
        assert len(calls) == 1
    finally:
        host.close()
