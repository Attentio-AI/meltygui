"""`draw_pan` (view/common/pan_view.py): a drag field and a Center button in one row, driven through
the GL test host. The row is at (0, 0); a channel list puts its rows one under the other.
"""
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.pan_view import FIELD, GAP, draw_pan
from meltygui.view.common.value_view import LEAD, NOTCH, PAD, draw_float

# A value view's row at the font of the test's ImGui context (ImGui's own, 13 high).
ROW = 13.0 + 2.0 * LEAD
WIDTH = 300.0
Y = ROW * 0.5
STEP = 30.0             # a channel row's pitch in the mixer below


@pytest.fixture
def show():
    hosts = []

    def make(view=draw_pan, **arguments):
        hosts.append(Host(view, name='pan', left=0.0, top=0.0, **arguments))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def rects(host, view):
    body = view.__gui_definition__[0]
    return [tuple(host.cache.graph.rect(node)) for node, record in host.cache.records.items() if record[2] is body]


def button():
    return imgui.calc_text_size('Center').x + 2.0 * PAD


def drag(host, x, dx, y=Y):
    host.frame((x, y), True)
    host.frame((x + dx, y), True)
    return host.frame((x + dx, y), False)


@gui(listen=(), height=None)
def mixer(input_value: dict, width=0.0, height=0.0):
    """One row per channel, keyed by its name, as a mixer calls it."""
    changed = False
    for at, name in enumerate(input_value):
        edited, input_value[name] = draw_pan(input_value[name], key=name, left=0.0, top=at * STEP, width=width)
        if edited:
            changed = True
    return changed, input_value


def test_the_field_fills_up_to_the_button_on_its_right(show):
    host = show(input_value=0.0, width=WIDTH)
    (field,) = rects(host, draw_float)
    (center,) = rects(host, draw_button)
    assert field[:2] == (0.0, 0.0)
    assert field[2] == pytest.approx(WIDTH - GAP - button(), abs=1.0)
    assert center[0] == pytest.approx(field[2] + GAP, abs=1.0)
    assert center[2] == pytest.approx(button(), abs=1.0)
    assert field[3] == center[3] == ROW


def test_a_drag_left_goes_negative_and_center_brings_it_back(show):
    host = show(input_value=0.0, width=WIDTH)
    drag(host, 20.0, -10 * NOTCH)
    assert host.arguments['input_value'] == pytest.approx(-0.1)
    assert host.frame((WIDTH - button() * 0.5, Y), True) == (True, 0.0)
    host.frame((WIDTH - button() * 0.5, Y), False)
    assert host.arguments['input_value'] == 0.0


def test_it_shows_what_the_caller_passes_and_a_drag_starts_there(show):
    """Automation writes the pan elsewhere: the row follows it."""
    host = show(input_value=0.0, width=WIDTH)
    assert host.frame(input_value=-0.6) == (False, -0.6)
    drag(host, 20.0, 5 * NOTCH)
    assert host.arguments['input_value'] == pytest.approx(-0.55)


def test_each_channel_keeps_to_its_own_pan(show):
    channels = {'kick': 0.25, 'bass': -0.4}
    host = show(mixer, input_value=channels, width=WIDTH, height=100.0)
    host.click(WIDTH - button() * 0.5, STEP + Y)
    assert channels == {'kick': 0.25, 'bass': 0.0}
    drag(host, 20.0, -10 * NOTCH)
    assert channels == pytest.approx({'kick': 0.15, 'bass': 0.0})


def test_an_int_pan_drags_as_a_float(show):
    host = show(input_value=0, width=WIDTH)
    drag(host, 20.0, 10 * NOTCH)
    assert host.arguments['input_value'] == pytest.approx(0.1)


def test_a_wrapping_row_is_the_field_and_the_button(show):
    host = show(input_value=0.0, width=None)
    (field,) = rects(host, draw_float)
    (center,) = rects(host, draw_button)
    assert field[2] == FIELD
    assert center[0] == pytest.approx(FIELD + GAP, abs=1.0)


def test_a_given_height_is_both_controls(show):
    host = show(input_value=0.0, width=WIDTH, height=30.0)
    (field,) = rects(host, draw_float)
    (center,) = rects(host, draw_button)
    assert field[3] == center[3] == 30.0


def test_nothing_passed_starts_at_zero_and_keeps_its_own(show):
    host = show(width=WIDTH)
    assert host.result == (False, 0.0)
    drag(host, 20.0, -10 * NOTCH)
    assert host.frame()[1] == pytest.approx(-0.1)
