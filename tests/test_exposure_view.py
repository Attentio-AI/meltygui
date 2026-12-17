"""`draw_exposure` (view/common/exposure_view.py): Neutral, a drag through zero, a change made by the
caller, and one row per photo.

The app is the row at (10, 10), 300 wide, driven through the GL test host.
"""
import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui import gui
from meltygui.view.common.exposure_view import draw_exposure
from meltygui.view.common.value_view import NOTCH

LEFT, TOP, WIDE = 10.0, 10.0, 300.0
BUTTON = (LEFT + 5.0, TOP + 5.0)                # on Neutral
FIELD = (LEFT + 250.0, TOP + 5.0)               # on the field, right of the button


def app(input_value=None):
    return draw_exposure(input_value, name='exposure', left=LEFT, top=TOP, width=WIDE)


@gui(listen=())
def photos(input_value: dict):
    """Two rows, keyed by photo, as an app draws them."""
    changed = False
    for at, key in enumerate(input_value):
        edited, input_value[key] = draw_exposure(input_value[key], key=key, left=LEFT, top=TOP + at * 40.0,
                                                 width=WIDE)
        changed = changed or edited
    return changed, input_value


@pytest.fixture
def show():
    hosts = []

    def make(view=app, **arguments):
        hosts.append(Host(view, **arguments))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def drag(host, start, *moves):
    """Press at `start`, move by each dx without releasing, and release. Returns the value after each move."""
    x, y = start
    host.frame((x, y), True)
    seen = []
    for dx in moves:
        host.frame((x + dx, y))
        seen.append(host.result[1])
    host.frame((x + moves[-1], y), False)
    return seen


def test_a_drag_goes_below_zero_and_back_without_letting_go(show):
    host = show(input_value=0.0)
    seen = drag(host, FIELD, 10 * NOTCH, -20 * NOTCH, 5 * NOTCH)
    assert seen == pytest.approx([0.1, -0.2, 0.05])
    assert host.result == (False, pytest.approx(0.05))      # the release changes nothing


def test_neutral_sets_zero_and_says_so_only_when_it_changed_something(show):
    host = show(input_value=-1.25)
    host.frame(BUTTON, True)
    assert host.result == (True, 0.0)
    host.frame(BUTTON, False)
    host.frame(BUTTON, True)
    assert host.result == (False, 0.0)


def test_a_change_made_elsewhere_shows_and_the_next_drag_starts_from_it(show):
    host = show(input_value=0.0)
    host.frame(input_value=2.0)
    assert host.result == (False, 2.0)
    assert drag(host, FIELD, 10 * NOTCH) == pytest.approx([2.0 + 10 * 0.02])


def test_a_whole_number_drags_in_hundredths(show):
    host = show(input_value=0)
    assert drag(host, FIELD, 3 * NOTCH) == pytest.approx([0.03])
    assert type(host.result[1]) is float


def test_nothing_passed_starts_neutral(show):
    host = show(lambda: draw_exposure(name='exposure', left=LEFT, top=TOP, width=WIDE))
    assert host.result == (False, 0.0)


def test_none_is_neutral_and_comes_back_as_a_number(show):
    host = show(input_value=None)
    assert host.result == (True, 0.0)
    host.frame()
    assert host.result == (False, 0.0)
    assert drag(host, FIELD, -4 * NOTCH) == pytest.approx([-0.04])


def test_each_photo_has_its_own_row(show):
    model = {'a.jpg': 0.5, 'b.jpg': -0.5}
    host = show(lambda input_value: photos(input_value, left=0.0, top=0.0), input_value=model)
    drag(host, (FIELD[0], FIELD[1] + 40.0), -10 * NOTCH)
    assert model == {'a.jpg': 0.5, 'b.jpg': pytest.approx(-0.6)}
    host.frame(BUTTON, True)
    assert model == {'a.jpg': 0.0, 'b.jpg': pytest.approx(-0.6)}


def test_a_narrow_row_keeps_the_field_and_neutral_gives_way(show):
    from meltygui.view.common.button_view import draw_button
    from meltygui.view.common.exposure_view import FIELD
    from meltygui.view.common.value_view import draw_float

    def rect(view):
        body = view.__gui_definition__[0]
        (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
        return host.cache.graph.rect(node)
    for wide in (100.0, 40.0):
        host = show(lambda: draw_exposure(1.5, name='exposure', left=LEFT, top=TOP, width=wide))
        assert rect(draw_button)[2] <= max(wide - FIELD, 1.0)
        field = rect(draw_float)
        assert field[2] > 0.0 and field[0] + field[2] == wide


def test_a_typed_negative_is_taken_and_neutral_wins_over_typing(show):
    host = show(input_value=0.0)
    host.click(*FIELD)
    host.frame(text='-2.5')
    host.frame(keys=[(glfw.KEY_ENTER, 0)])
    assert host.result == (True, -2.5)
    host.click(*FIELD)
    host.frame(text='3')
    host.frame(BUTTON, True)                            # Neutral while the field is typing
    assert host.result == (True, 0.0)
