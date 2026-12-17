"""`draw_count` (view/common/count_view.py): its buttons, its field, a caller's corrections and its size.

The app is one count at (10, 10), driven through the GL test host, which passes a returned edit
back as the caller would.
"""
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.count_view import draw_count
from meltygui.view.common.value_view import LEAD, PAD, draw_int

ROW = 13.0 + 2.0 * LEAD             # a value view's row at the test context's font (13)
LEFT, TOP = 10.0, 10.0


def app(**arguments):
    return draw_count(name='count', left=LEFT, top=TOP, **arguments)


@pytest.fixture
def show():
    hosts = []

    def make(**arguments):
        hosts.append(Host(app, **arguments))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def rects(host, view):
    """The rectangles of `view`'s nodes, in the parent's coordinates, in the order they were made."""
    body = view.__gui_definition__[0]
    return [tuple(host.cache.graph.rect(node)) for node, record in host.cache.records.items() if record[2] is body]


def middle(rect):
    return LEFT + rect[0] + rect[2] * 0.5, TOP + rect[1] + rect[3] * 0.5


def parts(host):
    less, more = rects(host, draw_button)
    (field,) = rects(host, draw_int)
    return middle(less), middle(more), middle(field)


def test_the_buttons_step_the_count_past_zero(show):
    host = show(input_value=1)
    less, more, _ = parts(host)
    for _ in range(3):
        host.click(*less)
    assert host.arguments['input_value'] == -2
    host.click(*more)
    assert host.arguments['input_value'] == -1


def test_quick_presses_each_count(show):
    host = show(input_value=0)
    _, more, _ = parts(host)
    host.click(*more, count=4)
    assert host.arguments['input_value'] == 4


def test_a_correction_from_the_caller_is_shown_and_not_stepped_again(show):
    host = show(input_value=5)
    less, more, _ = parts(host)
    host.click(*more)
    assert host.arguments['input_value'] == 6
    host.frame(input_value=42)
    host.frame()
    host.frame()
    assert host.result == (False, 42)
    host.click(*less)
    assert host.arguments['input_value'] == 41


def test_a_caller_that_keeps_its_value_keeps_it(show):
    host = show(input_value=3)
    host.adopt = False
    _, more, _ = parts(host)
    host.click(*more)
    host.frame()
    assert host.result == (False, 3)


def test_the_field_drags_and_takes_a_typed_number_before_a_press(show):
    host = show(input_value=10)
    _, more, field = parts(host)
    x, y = field
    host.frame((x, y), True)
    host.frame((x + 20.0, y), True)             # 4 px a notch: 5 notches
    host.frame((x + 20.0, y), False)
    assert host.arguments['input_value'] == 15
    host.click(x, y)
    host.frame(text='-3')
    host.click(*more)                           # ends the typing, then steps from what was typed
    assert host.arguments['input_value'] == -2


def test_nothing_passed_keeps_its_own_count(show):
    host = show()
    assert host.result == (False, 0)
    _, more, _ = parts(host)
    host.click(*more)
    host.frame()
    assert host.result == (False, 1)


def test_a_wrapping_row_is_as_wide_as_its_buttons_and_number(show):
    host = show(input_value=-12345, width=None)
    (row,) = rects(host, draw_count)
    less, more = rects(host, draw_button)
    (field,) = rects(host, draw_int)
    assert field[2] == pytest.approx(imgui.calc_text_size('-12345').x + 2.0 * PAD, abs=1.0)
    assert row[2] == pytest.approx(field[0] + field[2], abs=1.0)
    assert row[3] == pytest.approx(ROW, abs=1.0)


def test_a_given_size_is_filled(show):
    host = show(input_value=7, width=300.0, height=40.0)
    less, more = rects(host, draw_button)
    (field,) = rects(host, draw_int)
    assert less[3] == more[3] == field[3] == 40.0
    assert field[0] + field[2] == pytest.approx(300.0, abs=1.0)


def test_hover_and_idle_run_no_row(show, monkeypatch):
    from meltygui.view.common import count_view
    runs = []
    button = count_view.draw_button

    def counted(*args, **kwargs):
        runs.append(args[0])
        return button(*args, **kwargs)
    host = show(input_value=2)
    less, more, field = parts(host)
    monkeypatch.setattr(count_view, 'draw_button', counted)
    for position in (less, more, field, (500.0, 500.0)):
        host.frame(position)
        host.frame()
    assert runs == []
    host.frame(more, True)
    assert runs == ['-1', '+1']                 # the press: the row runs once to receive it
    runs.clear()
    host.frame(more, False)
    assert runs == ['-1', '+1']                 # the caller passes the new count
    runs.clear()
    host.frame()
    assert runs == []
