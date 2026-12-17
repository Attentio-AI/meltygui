"""`draw_exposure` (view/common/exposure_view.py): Neutral, a drag below zero, a value the app
changes elsewhere, keyed rows and the row's size.

The app is one row at (10, 10), driven through the GL test host.
"""
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common import exposure_view
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.exposure_view import FIELD, LABEL, draw_exposure
from meltygui.view.common.value_view import LEAD, NOTCH, PAD, draw_float

# A value view's row at the font of the test's ImGui context (ImGui's own, 13 high).
ROW = 13.0 + 2.0 * LEAD

LEFT, TOP = 10.0, 10.0


def app(input_value=None, **size):
    return draw_exposure(input_value, name='exposure', left=LEFT, top=TOP, **size)


def rows(input_value=None):
    """A row for each photo, two rows apart."""
    changed = False
    for at, key in enumerate(input_value):
        edited, input_value[key] = draw_exposure(input_value[key], key=key, left=LEFT, top=TOP + at * 2.0 * ROW,
                                                 width=300.0)
        changed = changed or edited
    return changed, input_value


@pytest.fixture
def show():
    hosts = []

    def make(view, value, **size):
        hosts.append(Host(view, input_value=value, **size))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def rect(host, view, at=0):
    """(left, top, width, height) of the `at`th node drawn by `view`, in its parent."""
    body = view.__gui_definition__[0]
    nodes = [node for node, record in host.cache.records.items() if record[2] is body]
    return tuple(host.cache.graph.rect(sorted(nodes)[at]))


def middle(host, view, at=0):
    """The surface position of the middle of the `at`th row's button or field."""
    row = rect(host, draw_exposure, at)
    left, top, width, height = rect(host, view, at)
    return row[0] + left + width * 0.5, row[1] + top + height * 0.5


def drag(host, start, dx):
    """Press at `start`, move `dx` sideways, release. Returns the value after the release."""
    host.frame(start, True)
    host.frame((start[0] + dx, start[1]))
    host.frame(down=False)
    host.frame()
    return host.arguments['input_value']


def test_neutral_sets_zero_and_is_no_edit_at_zero(show):
    host = show(app, -1.5)
    host.click(*middle(host, draw_button))
    assert host.arguments['input_value'] == 0.0
    host.frame(input_value=0.0)
    host.frame(middle(host, draw_button), True)
    assert host.result == (False, 0.0)


def test_a_drag_left_goes_below_zero(show):
    host = show(app, 0.0)
    assert drag(host, middle(host, draw_float), -10.0 * NOTCH) == pytest.approx(-0.1)


def test_a_drag_released_with_its_last_motion_keeps_all_of_it(show):
    host = show(app, 0.0)
    x, y = middle(host, draw_float)
    host.frame((x, y), True)
    host.frame((x + 4.0 * NOTCH, y))
    host.frame((x + 10.0 * NOTCH, y), False)       # a quick flick: the last motion and the release in one frame
    host.frame()
    assert host.arguments['input_value'] == pytest.approx(0.1)


def test_a_value_changed_elsewhere_is_shown_and_dragged_from(show):
    host = show(app, 0.0)
    host.frame(input_value=2.0)
    assert drag(host, middle(host, draw_float), 10.0 * NOTCH) == pytest.approx(2.2)


@pytest.mark.parametrize('start', [1.0, 0.0])
def test_neutral_wins_over_a_number_being_typed(show, start):
    host = show(app, start)
    host.click(*middle(host, draw_float))
    host.frame(text='-3')
    host.click(*middle(host, draw_button))
    for _ in range(6):                  # past the field's settling frames (retained.rs, SETTLE)
        host.frame()
        assert host.arguments['input_value'] == 0.0


def test_each_keyed_row_keeps_its_own_value(show):
    photos = {'harbor': -1.0, 'snow': 1.5}
    host = show(rows, photos)
    host.click(*middle(host, draw_button, 1))
    assert photos == {'harbor': -1.0, 'snow': 0.0}
    assert drag(host, middle(host, draw_float, 0), -10.0 * NOTCH) == {'harbor': pytest.approx(-1.1), 'snow': 0.0}


def test_the_row_fills_wraps_or_keeps_a_fixed_size(show):
    button = imgui.calc_text_size(LABEL).x + 2.0 * PAD
    host = show(app, 0.0, width=300.0)
    assert rect(host, draw_exposure)[2:] == (300.0, ROW)
    assert rect(host, draw_float)[0] + rect(host, draw_float)[2] == 300.0         # the field fills the rest
    host = show(app, 0.0, width=None)
    spacing = rect(host, draw_float)[0] - rect(host, draw_button)[0] - rect(host, draw_button)[2]
    assert rect(host, draw_exposure)[2:] == pytest.approx((button + spacing + FIELD, ROW), abs=1.0)
    host = show(app, 0.0, width=240.0, height=40.0)
    assert rect(host, draw_exposure)[2:] == (240.0, 40.0)
    assert rect(host, draw_button)[3] == rect(host, draw_float)[3] == 40.0


@gui(listen=())
def brighten(input_value: dict):
    """A sibling of the rows that changes every exposure in place: the app changing it elsewhere."""
    pressed, _ = draw_button('Brighten', name='brighten', left=0.0, top=0.0, width=80.0)
    if not pressed:
        return False, input_value
    for key in input_value:
        input_value[key] += 1.0
    return True, input_value


def toolbar_and_rows(input_value=None):
    brighten(input_value, name='tools', left=LEFT, top=TOP + 4.0 * ROW, width=100.0, height=ROW)
    return rows(input_value)


def test_a_change_from_elsewhere_right_after_a_drag_is_kept(show):
    photos = {'harbor': 0.0, 'snow': 2.5}
    host = show(toolbar_and_rows, photos)
    drag(host, middle(host, draw_float, 1), -10.0 * NOTCH)     # the field keeps the keyboard
    assert photos == {'harbor': 0.0, 'snow': pytest.approx(2.25)}
    host.click(LEFT + 40.0, TOP + 4.5 * ROW)                    # Brighten, which takes it away
    host.frame()
    assert photos == {'harbor': 1.0, 'snow': pytest.approx(3.25)}


def own(input_value=None):
    return draw_exposure(name='exposure', left=LEFT, top=TOP)


def test_nothing_passed_starts_at_zero_and_keeps_its_own_edit(show):
    host = show(own, None)
    assert host.result == (False, 0.0)
    drag(host, middle(host, draw_float), -10.0 * NOTCH)
    assert host.result[1] == pytest.approx(-0.1)
    host.click(*middle(host, draw_button))
    host.frame()
    assert host.result[1] == 0.0


def test_idle_runs_no_body_and_a_press_runs_it_once_a_frame(show, monkeypatch):
    runs = []
    button = exposure_view.draw_button

    def counted(*arguments, **options):
        runs.append(1)
        return button(*arguments, **options)
    monkeypatch.setattr(exposure_view, 'draw_button', counted)
    host = show(app, -1.0)
    host.frame((LEFT + 300.0, TOP + 300.0))
    runs.clear()
    for _ in range(5):
        host.frame()
    assert runs == []
    at = middle(host, draw_button)
    total = 0
    for down in (True, False, None):
        runs.clear()
        host.frame(at, down)
        assert len(runs) <= 1
        total += len(runs)
    assert total >= 1 and host.arguments['input_value'] == 0.0
