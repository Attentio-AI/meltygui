"""`draw_alias` (view/common/alias_view.py): a port's name field with a Clear button, on the GL test host.

The row is at (10, 10), 300 wide unless a test wraps it. A press at x 20 is in the field, one near
the right end on the button.
"""
import pytest

import meltygui_imgui as imgui
from editor_host import Host
from meltygui import gui
from meltygui.core.windowing import window_constants as keys
from meltygui.view.common.alias_view import GAP, LABEL, LEAST, draw_alias
from meltygui.view.common.value_view import LEAD, PAD

ROW = 13.0 + 2.0 * LEAD             # a value row at the test context's font (ImGui's own, 13 high)
LEFT, TOP, WIDE = 10.0, 10.0, 300.0
FIELD = (LEFT + 20.0, TOP + 5.0)
CLEAR = (LEFT + WIDE - 5.0, TOP + 5.0)


def app(input_value=None, **size):
    return draw_alias(input_value, name='alias', left=LEFT, top=TOP, **size)


@pytest.fixture
def show():
    hosts = []

    def make(name, **size):
        hosts.append(Host(app, input_value=name, **({'width': WIDE} | size)))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


def typed(host, text):
    """Type `text` a key a frame; the returns, one per key."""
    return [host.frame(keys=[(ord(char.upper()), 0)], text=char) for char in text]


def size(host):
    body = draw_alias.__gui_definition__[0]
    (node,) = [node for node, record in host.cache.records.items() if record[2] is body]
    return tuple(host.cache.graph.rect(node)[2:])


def test_every_keystroke_is_returned(show):
    host = show('Kick')
    host.click(*FIELD)
    host.frame(keys=[(keys.KEY_END, 0)])
    assert typed(host, ' in') == [(True, 'Kick '), (True, 'Kick i'), (True, 'Kick in')]
    assert host.arguments['input_value'] == 'Kick in'


def test_clear_empties_the_name_and_typing_starts_over(show):
    host = show('Snare')
    host.click(*CLEAR)
    assert host.arguments['input_value'] == ''
    host.click(*FIELD)
    assert typed(host, 'hat')[-1] == (True, 'hat')


def test_clear_on_an_empty_name_is_no_edit(show):
    host = show('')
    host.frame(CLEAR, True)
    assert host.result == (False, '')


def test_a_patch_change_replaces_the_name_while_it_is_typed(show):
    host = show('Mic 1')
    host.click(*FIELD)
    host.frame(keys=[(keys.KEY_END, 0)])
    typed(host, 'x')
    host.frame(input_value='Synth L')               # the patch changed under the typing
    host.frame(keys=[(keys.KEY_END, 0)])
    assert typed(host, '!') == [(True, 'Synth L!')]


def test_one_row_per_port_keeps_its_own_name():
    names = {'In 1': 'Kick', 'In 2': 'Snare'}

    @gui
    def bay(input_value: dict, width=0.0, height=0.0):
        changed = False
        for at, port in enumerate(input_value):
            edited, input_value[port] = draw_alias(input_value[port], key=port, left=0.0, top=at * 30.0, width=200.0)
            changed = changed or edited
        return changed, input_value

    host = Host(bay, input_value=names, left=0.0, top=0.0, width=300.0, height=100.0)
    try:
        host.click(10.0, 35.0)                      # the second row's field
        host.frame(keys=[(keys.KEY_END, 0)])
        typed(host, '2')
        host.click(195.0, 5.0)                      # the first row's Clear
        host.frame()
        assert names == {'In 1': '', 'In 2': 'Snare2'}
    finally:
        host.close()


def test_idle_runs_nothing_and_no_body_runs_twice(show):
    host = show('Kick')
    host.cache.executor.end_frame()
    doubles = []
    frames = [dict(position=FIELD, down=True), dict(down=False)]
    frames += [dict(keys=[(ord(char.upper()), 0)], text=char) for char in 'ab']
    frames += [dict(position=CLEAR, down=True), dict(down=False), {}, {}]
    for frame in frames:
        host.frame(**frame)
        doubles.append(host.cache.executor.end_frame())
    assert host.arguments['input_value'] == ''
    assert not any(doubles)
    runs = host.cache.executor.runs
    for _ in range(5):
        host.frame()
    assert host.cache.executor.runs == runs


def test_a_wrapping_row_is_its_name_and_the_button(show):
    host = show('A rather long port name', width=None)
    clear = imgui.calc_text_size(LABEL).x + 2.0 * PAD
    name = imgui.calc_text_size('A rather long port name').x + 2.0 * PAD
    assert size(host) == pytest.approx((name + GAP + clear, ROW), abs=1.0)
    host = show('', width=None)
    assert size(host) == pytest.approx((LEAST + GAP + clear, ROW), abs=1.0)


def test_a_fixed_size_is_kept(show):
    host = show('Kick', width=240.0, height=40.0)
    assert size(host) == (240.0, 40.0)


def test_nothing_passed_starts_empty_and_keeps_what_is_typed():
    host = Host(draw_alias, name='alias', left=LEFT, top=TOP, width=WIDE)
    try:
        assert host.result == (False, '')
        host.click(*FIELD)
        assert typed(host, 'Bass')[-1] == (True, 'Bass')
        host.frame()
        assert host.result == (False, 'Bass')
    finally:
        host.close()
