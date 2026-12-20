"""`draw_stepper` (examples/stepper.py): -1 / +1, typing, a caller's correction and idle, through the GL test host."""
import importlib.util
import sys
from pathlib import Path

import pytest
from editor_host import Host

import meltygui.core.windowing.window_constants as keys
from meltygui.rust import draw_button, draw_int

spec = importlib.util.spec_from_file_location('stepper', Path(__file__).parents[1] / 'examples' / 'stepper.py')
stepper = sys.modules['stepper'] = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stepper)

LEFT, TOP = 10.0, 10.0


@pytest.fixture
def show():
    hosts = []

    def make(value):
        hosts.append(Host(stepper.draw_stepper, input_value=value, left=LEFT, top=TOP, width=240.0))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def centres(host, view):
    body = view.__gui_definition__[0]
    graph = host.cache.graph
    (row,) = [node for node, record in host.cache.records.items() if record[2] is stepper.draw_stepper.__gui_definition__[0]]
    x0, y0 = graph.rect(row)[:2]
    return [(x0 + x + w / 2, y0 + y + h / 2)
            for node, record in host.cache.records.items() if record[2] is body
            for x, y, w, h in [graph.rect(node)]]


def press(host, point):
    host.click(*point)
    host.frame()
    return host.arguments['input_value']


def type_in(host, text, enter=True):
    host.click(*centres(host, draw_int)[0])
    for char in text:
        host.frame(keys=[(ord(char.upper()), 0)], text=char)
    if enter:
        host.frame(keys=[(keys.KEY_ENTER, 0)])
    host.frame()
    return host.arguments['input_value']


def test_buttons_step_below_zero(show):
    host = show(0)
    down, up = centres(host, draw_button)
    assert press(host, down) == -1 and press(host, down) == -2 and press(host, up) == -1


def test_typing_a_negative_number(show):
    host = show(3)
    assert type_in(host, '-12') == -12


def test_a_press_steps_from_what_was_typed(show):
    host = show(3)
    type_in(host, '40', enter=False)
    assert press(host, centres(host, draw_button)[1]) == 41


def test_a_correction_from_the_caller_is_shown_and_stepped_from(show):
    host = show(5)
    host.frame(input_value=-7)
    assert host.result == (False, -7)
    assert press(host, centres(host, draw_button)[1]) == -6


def test_no_idle_runs(show):
    host = show(0)
    press(host, centres(host, draw_button)[1])
    host.frame()
    executor = host.cache.executor
    before = executor.runs
    for _ in range(3):
        host.frame()
    assert executor.runs == before
