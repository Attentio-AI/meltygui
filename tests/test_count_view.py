"""`draw_count` (view/common/count_view.py): its steps, a correction from the caller, typing ended by a
step, its size when it wraps, is fixed or fills, and that it rests when nothing happens.

The app is one count at (10, 10), driven through the GL test host.
"""
import pytest

import meltygui.core.windowing.window_constants as keys
import meltygui_imgui as imgui
from editor_host import Host
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.count_view import ROOM, draw_count
from meltygui.view.common.value_view import LEAD, PAD, draw_int

# A value view's row at the font of the test's ImGui context (ImGui's own, 13 high).
ROW = 13.0 + 2.0 * LEAD

LEFT, TOP = 10.0, 10.0


def app(**arguments):
    return draw_count(name='count', left=LEFT, top=TOP, **arguments)


@pytest.fixture
def show():
    hosts = []

    def make(**arguments):
        hosts.append(Host(app, **arguments))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def rects(host, view):
    """The surface rects of every `view` in the host, left to right. A part's rect is in the row's
    content, so the row's corner is added."""
    body = view.__gui_definition__[0]
    nodes = [node for node, record in host.cache.records.items() if record[2] is body]
    left, top = (0.0, 0.0) if view is draw_count else (LEFT, TOP)
    found = []
    for node in nodes:
        x, y, width, height = host.cache.graph.rect(node)
        found.append((x + left, y + top, width, height))
    return sorted(found)


def middle(rect):
    x, y, width, height = rect
    return x + width * 0.5, y + height * 0.5


def test_each_press_takes_or_adds_one_and_goes_below_zero(show):
    host = show(input_value=0, width=300.0)
    minus, plus = rects(host, draw_button)
    for _ in range(3):
        host.click(*middle(plus))
    assert host.arguments['input_value'] == 3
    for _ in range(5):
        host.click(*middle(minus))
    assert host.arguments['input_value'] == -2
    assert type(host.arguments['input_value']) is int


def test_a_correction_from_the_caller_shows_and_steps_from_there(show):
    host = show(input_value=5, width=300.0)
    _, plus = rects(host, draw_button)
    assert host.frame(input_value=40) == (False, 40)
    host.click(*middle(plus))
    assert host.arguments['input_value'] == 41


def test_typing_ended_by_a_step_is_taken_first(show):
    host = show(input_value=2, width=300.0)
    _, plus = rects(host, draw_button)
    (field,) = rects(host, draw_int)
    host.click(*middle(field))                          # opens the field with its text selected
    host.frame(text='7')
    host.frame(keys=[(keys.KEY_ENTER, 0)])
    assert host.arguments['input_value'] == 7
    host.click(*middle(field))
    host.frame(text='9')
    host.click(*middle(plus))                           # typing 9, then +1
    host.frame()
    assert host.arguments['input_value'] == 10


def test_a_step_back_to_the_old_count_stays(show):
    """Typing 3 over 2, then -1: the count is 2 again, which the field held before the typing."""
    host = show(input_value=2, width=300.0)
    minus, _ = rects(host, draw_button)
    (field,) = rects(host, draw_int)
    host.click(*middle(field))
    host.frame(text='3')
    host.click(*middle(minus))
    for _ in range(3):
        host.frame()
    assert host.arguments['input_value'] == 2


def test_nothing_passed_keeps_its_own_count(show):
    host = show()
    _, plus = rects(host, draw_button)
    host.click(*middle(plus))
    host.click(*middle(plus))
    assert host.frame() == (False, 2)


def test_a_wrapping_row_holds_its_buttons_and_number(show):
    host = show(input_value=-7, width=None, height=None)
    (row,) = rects(host, draw_count)
    minus, plus = rects(host, draw_button)
    (field,) = rects(host, draw_int)
    assert field[2] == pytest.approx(imgui.calc_text_size(ROOM).x + 2.0 * PAD, abs=1.0)
    assert minus[0] < plus[0] < field[0]
    assert row[2] == pytest.approx(field[0] + field[2] - row[0], abs=1.0)
    assert row[3] == pytest.approx(ROW, abs=1.0)
    wide = -12345678
    host.frame(input_value=wide)
    host.frame()
    (field,) = rects(host, draw_int)
    assert field[2] == pytest.approx(imgui.calc_text_size(str(wide)).x + 2.0 * PAD, abs=1.0)


def test_a_fixed_size_reaches_every_part(show):
    host = show(input_value=0, width=260.0, height=40.0)
    (row,) = rects(host, draw_count)
    (field,) = rects(host, draw_int)
    assert row[2:] == (260.0, 40.0)
    assert all(rect[3] == 40.0 for rect in rects(host, draw_button))
    assert field[0] + field[2] == pytest.approx(row[0] + row[2], abs=1.0)     # the field takes the rest


def test_it_rests_and_runs_once_a_frame(show):
    host = show(input_value=0, width=300.0)
    minus, plus = rects(host, draw_button)
    executor = host.cache.executor
    duplicates = list(executor.end_frame() or ())
    host.frame()
    before = executor.runs
    for _ in range(5):
        host.frame()
    assert executor.runs == before
    for at in (plus, minus, plus):
        for down in (True, False):
            host.frame(middle(at), down)
            duplicates.extend(executor.end_frame() or ())
    assert not duplicates
    assert host.arguments['input_value'] == 1
