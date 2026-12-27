"""A real drag through cached views, including a late wake and shared callers."""
import sys

import pytest

from editor_host import Host
from meltygui import gui


def stack():
    names = []
    frame = sys._getframe(1)
    while frame:
        if frame.f_code.co_filename == __file__ and not frame.f_code.co_name.startswith('test_'):
            names.append(frame.f_code.co_name)
            if names[-1] == 'app':
                break
        frame = frame.f_back
    return names


@pytest.mark.parametrize('windows', [0, 1, 2])
def test_drag_runs_under_live_callers_with_511_siblings_asleep(windows):
    calls, cells, picked, gains = [], [], [], [0.5]
    enabled = True

    @gui(width=120, height=30)
    def control(input_value: float, event):
        if event.left_mouse_drag():
            calls.append(stack())
            return True, input_value + event.dx / 200
        return False, input_value

    @gui
    def inspector(input_value: float, cache):
        picked.append(cache.current)
        return control(input_value)

    def bar(gain):
        return inspector(gain, name='Gain', melty_window=windows == 2,
                         initial=dict(left=8, top=8, width=145, height=68))

    @gui(listen=())
    def meter(input_value: int, cache):
        cells.append(input_value)
        if input_value == 0:
            # In the demo the inspectable drawing makes this request.
            cache.with_callers(enabled)
            changed, value = bar(gains[0])
            if changed:
                gains[0] = value
                cache.invalidate_node(cache.current)

    @gui(listen=())
    def rack():
        meter(0, key=0, name='Mixer', melty_window=windows > 0,
              initial=dict(left=5, top=5, width=190, height=120))
        for i in range(1, 512):
            meter(i, key=i, left=230 + i % 32, top=i // 32, width=1, height=1)

    @gui(width=400, height=260, listen=())
    def app():
        rack(None)

    host = Host(app)
    try:
        cache = host.cache
        assert len(cells) == 512
        cache.executor.end_frame()
        node = next(n for n, (_, _, f) in cache.records.items() if f.__name__ == 'control')
        x, y = cache.position(node)
        cells.clear()
        host.frame((x + 20, y + 12), True)
        assert not cache.executor.end_frame()
        for i in range(1, 5):
            cells.clear()
            host.frame((x + 20 + 5 * i, y + 12), True, resizing=i == 2)
            assert not cache.executor.end_frame()
            assert cells == [0]
            assert calls == [['control', 'inspector', 'bar', 'meter', 'rack', 'app']] * i
            assert gains[0] == pytest.approx(.5 + 5 * i / 200)
        host.frame((x + 40, y + 12), False)
        assert not cache.executor.end_frame()
        host.frame()
        before = cache.executor.runs
        host.frame()
        assert cache.executor.runs == before
        # Opt out and compare the same drag on the same control.
        enabled = False
        cache.invalidate_node(cache.graph.parent(picked[-1]))
        host.frame()
        host.frame((x + 30, y + 12), True)
        host.frame((x + 40, y + 12), True)
        assert calls[-1] == ['control']
    finally:
        host.close()


def test_wrapped_inspector_captures_visible_rows_with_their_callers_on_first_draw():
    from meltygui.rust import draw_any

    class Look:
        margin = (2, 1, 0, 0)
        radius = 7.

    @gui(width=400, height=240)
    def app(cache):
        cache.with_callers()
        draw_any(Look, height=None)

    host = Host(app)
    try:
        cache = host.cache
        rows = [n for n, (_, _, fn) in cache.records.items() if fn.__name__ in ('branch', 'draw_float')]
        assert len(rows) == 2
        assert all(cache.graph.info(n)['executions'] == 1 for n in rows)
        host.frame()
        before = cache.executor.runs
        host.frame()
        assert cache.executor.runs == before
    finally:
        host.close()


def test_two_selected_branches_share_a_caller_and_an_unrelated_wake_stays_local():
    nodes, calls = {}, []

    @gui(listen=())
    def tool(input_value: int, cache, view_events):
        nodes[input_value] = cache.current
        if 'read' in view_events:
            calls.append((input_value, stack()))

    @gui(listen=())
    def panel(input_value: int, cache):
        cache.with_callers(input_value < 2)
        tool(input_value)

    @gui(width=240, height=120, listen=())
    def app():
        for i in range(3):
            panel(i, key=i, height=32)

    host = Host(app)
    try:
        cache = host.cache
        cache.executor.end_frame()
        cache.send(nodes[2], 'read')
        host.frame()
        assert calls == [(2, ['tool'])]
        assert not cache.executor.end_frame()
        cache.send(nodes[1], 'read')
        cache.send(nodes[0], 'read')
        host.frame()
        assert calls[1:] == [(i, ['tool', 'panel', 'app']) for i in (0, 1)]
        assert not cache.executor.end_frame()
    finally:
        host.close()


def test_a_late_request_waits_for_the_next_call_and_retires_with_it():
    target, deliveries, runs = [], [], []

    @gui(listen=())
    def tool(input_value=None, cache=None, view_events=None):
        cache.with_callers()
        target.append(cache.current)
        runs.append(stack())
        if 'edit' in view_events:
            deliveries.append(view_events['edit'])

    @gui(listen=())
    def panel():
        tool(None)

    @gui(width=240, height=100, listen=())
    def app(input_value: str, cache):
        if input_value != 'gone':
            panel(None)
        if input_value == 'late' and not deliveries and len(target) == 1:
            cache.send(target[0], 'edit', 42)

    host = Host(app, input_value='start')
    try:
        cache = host.cache
        cache.executor.end_frame()
        host.frame(input_value='late')
        assert not deliveries and not cache.executor.end_frame()
        host.frame(input_value='ready')
        assert deliveries == [42] and not cache.executor.end_frame()
        cache.wake_next(target[0])
        host.frame()
        assert runs == [['tool', 'panel', 'app']] * 3
        assert not cache.executor.end_frame()
        cache.wake(target[0])
        cache.wake(target[0])
        host.frame()
        assert runs == [['tool', 'panel', 'app']] * 4 and deliveries == [42]
        assert not cache.executor.end_frame()
        cache.wake(target[0])
        host.frame(input_value='gone')
        assert target[0] not in cache.records
        host.frame()
        assert len(runs) == 4
        assert not cache._inspected and not cache._callers
    finally:
        host.close()


@pytest.mark.parametrize('cached', [True, False])
def test_request_on_the_host_root_reaches_a_nested_control(cached):
    nodes, runs = [], []

    @gui(height=32, listen=())
    def control(input_value: float, cache, view_events):
        nodes.append(cache.current)
        if view_events:
            runs.append(stack())

    @gui(height=48, listen=())
    def inspector(input_value: float):
        control(input_value)

    @gui(use_cache=cached, width=240, height=128)
    def app(cache):
        cache.with_callers()
        inspector(0.5)

    host = Host(app)
    try:
        host.cache.send(nodes[0], 'read')
        host.frame()
        assert runs == [['control', 'inspector', 'app']]
        host.frame()
        assert len(nodes) == 2
    finally:
        host.close()
