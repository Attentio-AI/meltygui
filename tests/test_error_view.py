"""Error windows driven through MeltyGUI's normal call, input and retirement paths."""
import gc
import sys
import weakref

import pytest
from editor_host import Host

import meltygui
from meltygui import Failure, Frame, gui, imgui
from meltygui.rust import draw_error, draw_frame


def lookup(marks):
    return marks['moving']


@gui
def row(input_value: bool):
    marks = {'open': {}}
    if input_value:
        marks['moving'] = {}
    lookup(marks)


@pytest.fixture
def show():
    hosts = []

    def open_view(view=row, **kwargs):
        host = Host(view, width=750, height=520, **kwargs)
        hosts.append(host)
        return host

    yield open_view
    for host in hosts:
        host.close()
    meltygui.on_error(None)


def nodes(host, name):
    return [node for node, record in host.cache.records.items() if record[2].__name__ == name]


def click(host, view, caption=None, shift=False):
    cache = host.cache
    node, = [n for n in nodes(host, view) if caption is None or cache.invocations[n][0] == caption]
    x, y = cache.position(node)
    host.io.key_shift = shift
    host.frame((x + 7, y + 7), True)
    host.io.key_shift = False
    host.frame((x + 7, y + 7), False)
    host.frame()


def test_renderer_can_delegate_and_reset_while_a_failure_is_visible(show):
    seen = []

    @gui
    def custom(input_value: Failure):
        seen.append(input_value)
        draw_error(input_value)

    host = show(input_value=False)
    window, = host.cache.graph.windows()
    original = host.cache.graph.rect(window)
    meltygui.on_error(custom)
    host.frame()
    host.frame()
    failure = seen[0]
    assert failure.summary == "row  KeyError: 'moving'"
    assert 'KeyError' in failure.traceback and 'lookup' in failure.traceback
    assert [f.name for f in failure.frames] == ['row', 'lookup']
    assert failure.frames[-1].locals == {'marks': {'open': {}}}
    assert nodes(host, 'custom') and nodes(host, 'draw_error')
    meltygui.on_error(None)
    host.frame()
    host.frame()
    assert not nodes(host, 'custom') and nodes(host, 'draw_error')
    assert host.cache.graph.rect(window) == original
    assert host.cache.graph.info(1)['executions'] == 1
    host.frame(input_value=True)
    assert not host.cache.graph.windows()


@pytest.mark.parametrize('decorated', [True, False])
def test_broken_renderer_keeps_original_error_and_never_recurses(show, monkeypatch, capsys, decorated):
    messages = []
    monkeypatch.setattr(imgui, 'text_wrapped', messages.append)

    def broken(input_value):
        raise RuntimeError('broken renderer')

    meltygui.on_error(gui(broken) if decorated else broken)
    host = show(input_value=False)
    assert len(host.cache.graph.windows()) == 1
    assert messages == ["row  KeyError: 'moving'"]
    assert 'broken renderer' in capsys.readouterr().err
    host.frame(input_value=True)
    assert not host.cache.graph.windows()


def test_public_views_work_inline_and_without_a_source(show):
    frame = Frame('generated', '<generated>', 1, {'x': 4})

    @gui
    def root():
        draw_error(height=None)
        draw_frame(height=None)
        draw_error(Failure(ValueError('empty')), name='message', height=52)
        draw_frame(frame, name='generated')

    host = show(root)
    assert not host.cache.graph.windows() and nodes(host, 'draw_collection')
    host.frame()
    count = host.cache.executor.runs
    host.frame()
    assert count == host.cache.executor.runs


def test_expand_compare_collapse_and_pin_across_recovery(show):
    host = show(input_value=False)
    cache = host.cache
    window, = cache.graph.windows()
    rect = cache.graph.rect(window)
    assert not nodes(host, 'draw_editor')
    click(host, '_summary')
    host.frame()
    assert cache.graph.rect(window)[3] > rect[3]
    frame, = nodes(host, 'draw_frame')
    assert cache.invocations[frame][0].name == 'lookup'
    assert cache.states[frame].variable == 'marks'
    click(host, 'draw_tab', 'row', shift=True)
    assert len(nodes(host, 'draw_editor')) == 2
    click(host, 'draw_tab', 'lookup')
    assert len(nodes(host, 'draw_editor')) == 1
    click(host, 'draw_button', 'Pin')
    pin, = cache.error_pins.values()
    assert pin.before == {'marks': {'open': {}}}
    click(host, '_summary')
    host.frame()
    assert cache.graph.rect(window) == rect
    host.frame(input_value=True)
    host.frame()
    assert not nodes(host, '_error') and nodes(host, '_pinned')
    if hasattr(sys, 'monitoring'):
        assert pin.after == {'marks': {'open': {}, 'moving': {}}}
    click(host, 'draw_button', 'Unpin')
    assert not cache.error_pins and not cache.graph.windows() and pin.code is None


def test_snapshot_is_bounded_and_does_not_keep_the_frame():
    class Large:
        def __repr__(self):
            raise AssertionError('repr should not run')

    def fail():
        large = Large()
        cycle = []
        cycle.append(cycle)
        try:
            lookup({'data': large, 'cycle': cycle, 'numbers': list(range(1000))})
        except KeyError as error:
            return Failure(error), weakref.ref(large)

    failure, held = fail()
    gc.collect()
    assert held() is None
    marks = failure.frames[-1].locals['marks']
    assert marks['data'] == '<Large>' and len(marks['numbers']) < 40
