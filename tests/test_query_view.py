"""`draw_query` (view/common/query_view.py): a Clear button and a field that returns every keystroke.

The app is one strip at (10, 10), driven through the GL test host, plus two keyed strips for panes.
"""
import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.view.common import query_view
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.query_view import LEAST, draw_query
from meltygui.view.common.value_view import LEAD, draw_str

# A value view's row at the font of the test's ImGui context (ImGui's own, 13 high).
ROW = 13.0 + 2.0 * LEAD
LEFT, TOP = 10.0, 10.0


def app(input_value=None, **size):
    return draw_query(input_value, name='query', left=LEFT, top=TOP, **size)


@pytest.fixture
def show():
    hosts = []

    def make(value='', view=app, **arguments):
        hosts.append(Host(view, input_value=value, **arguments))
        hosts[-1].frame()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


@pytest.fixture
def runs(monkeypatch):
    """How many times the strip's body ran: it calls `draw_button` once per run."""
    count = []

    def counted(*args, **kwargs):
        count.append(1)
        return draw_button(*args, **kwargs)
    monkeypatch.setattr(query_view, 'draw_button', counted)
    return count


def rects(host, view):
    body = view.__gui_definition__[0]
    return [tuple(host.cache.graph.rect(node)) for node, record in host.cache.records.items() if record[2] is body]


def field(host, at=0):
    """A point near the right end of the field of the `at`th strip, on the surface: past its text."""
    (strip, (left, top, wide, _)) = rects(host, draw_query)[at], rects(host, draw_str)[at]
    return strip[0] + left + wide - 10.0, strip[1] + top + ROW * 0.5


def clear(host):
    strip, button = rects(host, draw_query)[0], rects(host, draw_button)[0]
    return strip[0] + button[0] + 5.0, strip[1] + button[1] + ROW * 0.5


def typed(host, char):
    return host.frame(keys=[(getattr(glfw, f'KEY_{char.upper()}'), 0)], text=char)


@pytest.mark.parametrize('size, strip, text', [
    ({}, (782.0, ROW), 727.0),                                   # fills across, as high as a row
    ({'width': None}, (55.0 + LEAST, ROW), LEAST),                # the button, then LEAST of field
    ({'width': 300.0, 'height': 40.0}, (300.0, 40.0), 245.0),     # both parts take the given height
    ({'width': None, 'height': None}, (55.0 + LEAST, ROW), LEAST)])
def test_the_field_takes_what_the_button_leaves(show, size, strip, text):
    host = show('hello', **size)
    assert rects(host, draw_query)[0][2:] == pytest.approx(strip, abs=1.0)
    (button,), (line,) = rects(host, draw_button), rects(host, draw_str)
    assert line[0] == pytest.approx(button[2] + 8.0, abs=1.0)       # after the button and ImGui's spacing
    assert line[2:] == pytest.approx((text, strip[1]), abs=1.0)
    assert button[3] == line[3]


def test_a_wrapped_strip_widens_with_its_query(show):
    host = show('x' * 60, width=None)
    assert rects(host, draw_str)[0][2] > LEAST


def test_every_keystroke_is_returned_and_idle_runs_nothing(show, runs):
    host = show('')
    host.click(*field(host))
    assert typed(host, 'a') == (True, 'a')
    assert typed(host, 'b') == (True, 'ab')
    host.frame()
    before = len(runs)
    for _ in range(3):
        assert host.frame() == (False, 'ab')
    assert len(runs) == before, 'the strip ran with nothing happening'


def test_clear_empties_the_field_on_the_press(show):
    host = show('draft')
    assert host.frame(clear(host), True) == (True, '')
    assert host.frame(clear(host), False) == (False, '')
    host.click(*field(host))
    assert typed(host, 'n') == (True, 'n')


def test_a_query_the_caller_sets_shows_while_typing(show):
    host = show('')
    host.click(*field(host))
    typed(host, 'a')
    assert host.frame(input_value='saved') == (False, 'saved')
    assert typed(host, 's') == (True, 'saveds')


def test_with_nothing_passed_the_strip_keeps_its_own_query():
    host = Host(lambda: draw_query(name='query', left=LEFT, top=TOP))
    try:
        assert host.result == (False, '')
        host.click(*field(host))
        assert typed(host, 'q') == (True, 'q')
        assert host.frame() == (False, 'q')
    finally:
        host.close()


def panes(input_value=None):
    """Two strips side by side, each keeping its edit in the dict, as a file browser's panes do."""
    _, input_value['left'] = draw_query(input_value['left'], key='left', left=LEFT, top=TOP, width=300.0)
    _, input_value['right'] = draw_query(input_value['right'], key='right', left=LEFT + 320.0, top=TOP, width=300.0)


def test_panes_keep_their_own_fields_and_run_once_a_frame(show):
    queries = {'left': 'one', 'right': 'two'}
    host = show(queries, view=panes)
    doubles = host.cache.executor.end_frame
    doubles()
    x, y = field(host, 1)
    for step in ({'position': (x, y), 'down': True}, {'down': False}, {'keys': [(glfw.KEY_S, 0)], 'text': 's'}, {}):
        host.frame(**step)
        assert not doubles(), f'a view ran twice in the frame of {step}'
    assert queries == {'left': 'one', 'right': 'twos'}


# --- experiment: a field handed the keyboard (draw_str `focus=`) ------------------------------------
def fields(input_value=None, focus=False):
    """Two fields; the first is handed the keyboard in a run `focus` is true."""
    _, input_value['a'] = draw_str(input_value['a'], key='a', focus=focus, left=LEFT, top=TOP, width=200.0)
    _, input_value['b'] = draw_str(input_value['b'], key='b', left=LEFT + 220.0, top=TOP, width=200.0)


def test_a_field_handed_the_keyboard_types_at_the_end_and_gives_it_up(show):
    texts = {'a': 'saved', 'b': ''}
    host = show(texts, view=fields)
    doubles = host.cache.executor.end_frame
    doubles()

    def step(**arguments):
        host.frame(**arguments)
        assert not doubles(), f'a view ran twice in the frame of {arguments}'

    step(focus=True)
    step(keys=[(glfw.KEY_X, 0)], text='x')
    assert texts == {'a': 'savedx', 'b': ''}
    # `focus` is still True in the first field's state: a press on the second keeps the keyboard there.
    step(position=(LEFT + 300.0, TOP + ROW * 0.5), down=True)
    step(down=False)
    step(keys=[(glfw.KEY_Y, 0)], text='y')
    step()
    assert texts == {'a': 'savedx', 'b': 'y'}
    # A new ask is a run where it turns true again.
    step(focus=False)
    step(focus=True)
    step(keys=[(glfw.KEY_Z, 0)], text='z')
    assert texts == {'a': 'savedxz', 'b': 'y'}
