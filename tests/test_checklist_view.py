"""`draw_checklist` (view/common/checklist_view.py): toggles, hidden members, shift range, wheel."""
import pytest

from editor_host import Host
from meltygui.view.common.checklist_view import draw_checklist
from strict_views import failures  # noqa: F401

pytestmark = pytest.mark.usefixtures('failures')

LEFT, TOP, WIDTH, HEIGHT = 10.0, 10.0, 200.0, 100.0
STEP = 13.0 + 4.0                                   # a row at the test font (box_row() outside a frame is the UI font's)
NAMES = [f'run{i}' for i in range(30)]


def app(input_value=None, **arguments):
    return draw_checklist(input_value, name='list', left=LEFT, top=TOP, **arguments)


@pytest.fixture
def show():
    hosts = []

    def make(selection, options=NAMES, **arguments):
        arguments.setdefault('width', WIDTH)
        arguments.setdefault('height', HEIGHT)
        hosts.append(Host(app, input_value=selection, options=options, **arguments))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def press(host, row, shift=False):
    host.io.key_shift = shift
    result = host.frame((LEFT + 20.0, TOP + (row + .5) * STEP), True)
    host.frame((LEFT + 20.0, TOP + (row + .5) * STEP), False)
    host.io.key_shift = False
    return result


def test_toggle_on_and_off_in_place(show):
    chosen = ['run5']
    host = show(chosen)
    changed, value = press(host, 2)
    assert changed and value is chosen and chosen == ['run5', 'run2']
    changed, value = press(host, 2)
    assert changed and value is chosen and chosen == ['run5']


def test_hidden_members_stay(show):
    chosen = ['other', 'run1']
    host = show(chosen, options=['run0', 'run1', 'run2'])
    press(host, 1)
    press(host, 2)
    assert chosen == ['other', 'run2']


def test_shift_range_takes_the_state_of_the_last_row(show):
    chosen = ['run3']
    host = show(chosen)
    press(host, 1)                                  # on
    changed, _ = press(host, 4, shift=True)         # 1..4 on: run3 already is
    assert changed and sorted(chosen) == ['run1', 'run2', 'run3', 'run4']
    press(host, 2)                                  # off, remembered as last row
    press(host, 0, shift=True)                      # 0..2: this row goes on, so all on
    assert {'run0', 'run1', 'run2'} <= set(chosen)
    press(host, 1)                                  # off
    press(host, 3, shift=True)                      # row 3 is on, so it goes off: 1..3 off
    assert not {'run1', 'run2', 'run3'} & set(chosen)


def test_wheel_scrolls_then_press_hits_the_right_row(show):
    chosen = []
    host = show(chosen)
    host.frame((LEFT + 20.0, TOP + 20.0), wheel=-2.0)
    host.frame((LEFT + 20.0, TOP + 20.0))
    assert press(host, 0)[0] is True
    first = int(chosen[0][3:])
    assert first == pytest.approx(6, abs=1)         # two steps of NOTCH rows (the wheel is away-positive)
    host.frame((LEFT + 20.0, TOP + 20.0), wheel=50.0)
    host.frame((LEFT + 20.0, TOP + 20.0), wheel=50.0)
    press(host, 0)
    assert 'run0' in chosen                         # clamped at the top


def test_scroll_clamps_at_the_end(show):
    chosen = []
    host = show(chosen)
    for _ in range(20):
        host.frame((LEFT + 20.0, TOP + 20.0), wheel=-5.0)
    press(host, int(HEIGHT // STEP))
    assert chosen == ['run29']


def test_empty_options_and_missing_selection(show):
    host = show([], options=[])
    assert press(host, 0)[0] is False
    host = show(None, options=[])
    assert press(host, 0) == (False, None)
    host = show(None)
    changed, value = press(host, 1)
    assert changed and value == ['run1']
