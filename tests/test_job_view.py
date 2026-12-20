"""`draw_job` (view/common/job_view.py): a name, a bar and Cancel on one row; a press reports the fraction."""
import pytest

from editor_host import Host
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.job_view import draw_job
from meltygui.view.common.progress_view import draw_progress

LEFT, TOP = 10.0, 10.0


def app(input_value=None, **size):
    return draw_job(input_value, name='job', left=LEFT, top=TOP, **size)


@pytest.fixture
def show():
    hosts = []

    def make(value, **arguments):
        hosts.append(Host(app, input_value=value, **arguments))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def rect(host, view):
    body = view.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return tuple(host.cache.graph.rect(node))


def test_cancel_reports_the_fraction(show):
    host = show(.4, title='Train', width=400.0)
    x, y, w, h = rect(host, draw_button)
    assert x + w == pytest.approx(400.0, abs=1.0)                # Cancel ends where the row does
    at = (LEFT + x + 5.0, TOP + y + 5.0)
    host.frame(at, True)
    assert host.result == (True, .4)
    host.frame(at, False)
    assert host.result == (False, .4)


def test_the_bar_fills_between_name_and_button(show):
    host = show(.4, title='Train', width=400.0)
    bx, _, bw, _ = rect(host, draw_progress)
    cx, *_ = rect(host, draw_button)
    assert bx > 0. and bx + bw < cx
    assert rect(host, draw_job)[2:] == pytest.approx((400.0, rect(host, draw_button)[3]))


@pytest.mark.parametrize('value', [None, float('nan'), 0., 1.5, -1.])
def test_empty_and_out_of_range(show, value):
    host = show(value, title='')
    assert host.result == (False, value) or value != value
    assert rect(host, draw_progress)[0] == 0.                     # no name, no gap


def test_wraps_to_its_parts(show):
    host = show(.5, title='A rather long job name', width=None)
    _, _, w, _ = rect(host, draw_job)
    cx, _, cw, _ = rect(host, draw_button)
    assert cx + cw == pytest.approx(w, abs=1.0)
