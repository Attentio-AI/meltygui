"""draw_brush (view/common/brush_view.py): drag to mark, move and widen the interval, a mark to
narrow around an event, a double click or All for the whole."""
import pytest
from editor_host import Host

import meltygui.view.common.brush_view as brush_view
from meltygui.rust import draw_brush, draw_button, draw_marks
from meltygui.view.common.lines_view import place
from meltygui.view.common.marks_view import HEIGHT, events

LEFT = TOP = 10.0
SPIKY = {'a': tuple(10.0 if i == 600 else i % 2 * 0.01 for i in range(1000))}


@pytest.fixture
def show():
    hosts = []

    def make(**arguments):
        hosts.append(Host(draw_brush, left=LEFT, top=TOP, width=900.0, height=160.0, **arguments))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def rect(host, view):
    body = view.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return host.cache.graph.rect(node)


def at(host, step):
    """The window point over the curves at `step`."""
    return LEFT + place(step, (0, 999), rect(host, draw_marks)[2]), TOP + HEIGHT + 40.0


def drag(host, start, end):
    for _ in range(30):                                     # past the double click time
        host.frame()
    host.frame(at(host, start), True)
    result = host.frame(at(host, end))
    host.frame(down=False)
    return result


def test_mounting_reports_nothing(show):
    assert show(input_value=None, series=SPIKY).result == (False, None)


def test_drag_marks_moves_and_widens(show):
    host = show(input_value=None, series=SPIKY)
    assert drag(host, 200, 400) == (True, (200, 400))
    assert drag(host, 300, 350) == (True, (250, 450))        # inside: the length is kept
    assert drag(host, 450, 600) == (True, (250, 600))        # the right edge


def test_double_click_and_all_return_to_the_whole(show):
    host = show(input_value=(200, 400), series=SPIKY)
    host.click(*at(host, 300))
    assert host.frame(at(host, 300), True) == (True, (0, 999))
    host.frame(down=False)
    host.arguments['input_value'] = (200, 400)
    for _ in range(30):
        host.frame()
    x, y, width, height = rect(host, draw_button)
    assert host.frame((LEFT + x + width / 2, TOP + y + height / 2), True) == (True, (0, 999))


def test_a_mark_narrows_around_its_event(show):
    host = show(input_value=None, series=SPIKY)
    assert 600 in events(SPIKY)
    x = LEFT + place(600, (0, 999), rect(host, draw_marks)[2])
    host.frame((x, TOP + HEIGHT / 2))
    changed, (lo, hi) = host.frame((x, TOP + HEIGHT / 2), True)
    assert changed and hi - lo == 999 // brush_view.ZOOM and lo <= 600 <= hi


def test_empty_series(show):
    host = show(input_value=(3, 4), series={})
    assert host.result == (False, (3, 4))
    assert host.frame((LEFT + 100.0, TOP + 60.0), True) == (False, (3, 4))
