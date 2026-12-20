"""`draw_marks` and `events` (view/common/marks_view.py): spikes and divergence found, a press centres the span."""
import math

import pytest
from editor_host import Host
from explorer_support import clean, nodes, where

from meltygui.rust import draw_marks
from meltygui.view.common.marks_view import centre, events

CALM = tuple(1. + .01 * math.sin(i * 1.7) for i in range(1000))
SPIKY = tuple(v + (2. if i == 600 else 0.) for i, v in enumerate(CALM))
GONE = CALM[:700] + (float('nan'),) * 300


def test_events_find_a_spike_and_a_divergence_only():
    assert events({'calm': CALM}) == ()
    assert events({'spiky': SPIKY, 'gone': GONE}) == ((600, 'spiky'), (700, 'gone'))
    assert events({}) == events(None) == events({'short': (1.,)}) == ()


def test_centre_keeps_the_width_and_narrows_the_whole():
    assert centre(600, (100, 199), (0, 999)) == (551, 650)
    assert centre(990, (100, 199), (0, 999)) == (900, 999)
    assert centre(600, (0, 999), (0, 999)) == (551, 650)
    assert sum(centre(1207, (0, 2999), (0, 2999))) // 2 == 1207


@pytest.fixture
def show():
    hosts = []

    def make(span=None, marks=((600, 'spiky'), (700, 'gone'))):
        host = Host(draw_marks, input_value=span, marks=marks, limits=(0, 999), left=0., top=0., width=1000.)
        hosts.append(host)
        clean(host)
        return host
    yield make
    for host in hosts:
        clean(host)
        host.close()


def test_a_press_on_a_mark_centres_the_span(show):
    host = show((0, 99))
    (node,) = nodes(host, draw_marks)
    x, y, w, h = where(host, node)
    host.frame((600.6, y + h * .5))                  # point first: the mark takes the press only where it is
    host.click(600.6, y + h * .5)
    assert host.arguments['input_value'] == (551, 650)


def test_a_press_between_marks_changes_nothing(show):
    host = show((0, 99))
    host.click(300., 5.)
    assert host.arguments['input_value'] == (0, 99) and host.result == (False, (0, 99))


def test_no_idle_runs(show):
    host = show()
    host.frame()
    executor = host.cache.executor
    before = executor.runs
    host.frame()
    assert executor.runs == before
