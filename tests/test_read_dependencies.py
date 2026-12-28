"""Retained handle reads, with no observer API in the reader."""
from math import isnan
from pathlib import Path
from runpy import run_path

import pytest

from meltygui.core.rendering.retained_gui_prototype import RetainedGui


@pytest.fixture
def cache():
    cache = RetainedGui(graphics=False)
    try:
        yield cache
    finally:
        cache.close()


def test_nan_and_flat_tuple_are_values(cache):
    seen, handles = [], []

    @cache.gui
    def producer(draw_state=None):
        draw_state.picked = float('nan')
        draw_state.xy = (float('1'), float('2'))
        handles.append(cache.current)

    @cache.gui
    def reader(a):
        seen.append((a.picked, a.xy))

    @cache.gui
    def scene():
        reader(producer(return_extras=True)[2])

    scene()
    cache.invalidate_id(handles[0])
    cache.flush()
    assert len(seen) == 1 and isnan(seen[0][0]) and seen[0][1] == (1., 2.)


def test_selective_fields_get_missing_and_mutation(cache):
    values, records, runs = [], [], []
    nodes = {}

    @cache.gui
    def producer(draw_state=None, picked=2, here='field'):
        nodes['source'] = cache.current
        draw_state.points = data
        data['n'] += 1

    @cache.gui
    def scalar(a, use_name):
        values.append((a.get('missing', 'none') if use_name else a.picked, a.here))

    @cache.gui
    def mutable(a):
        records.append(a.get('points')['n'])

    @cache.gui
    def scene(use_name=False):
        runs.append(cache.current)
        a = producer(return_extras=True)[2]
        assert a is cache.states[nodes['source']]
        scalar(a, use_name)
        mutable(a)

    data = {'n': 0}
    scene()
    node = nodes['source']
    cache.invalidate_id(node)
    cache.flush()
    assert values == [(2, 'field')] and records == [1, 2]
    a = cache.states[node]
    a.picked = 3
    cache.flush()
    assert values[-1] == (3, 'field') and records == [1, 2, 3]
    scene(True)
    a.picked = 4
    cache.flush()
    assert len(values) == 3 and values[-1] == ('none', 'field')
    a.missing = 0
    cache.flush()
    assert values[-1] == (0, 'field') and len(runs) == 2


def test_reader_is_the_scrolling_ancestor(cache):
    seen = []

    @cache.gui(width=35, height=120)
    def dot():
        pass

    @cache.gui(width=65, height=60, scroll=True)
    def scene():
        seen.append(dot(key='dot', left=2, top=8, return_extras=True)[2].here)

    state = scene(return_extras=True)[2]
    state.scroll_offset = 0., 20.
    cache.flush()
    assert seen == [(2, 8, 35, 120), (2, -12, 35, 120)]


def test_relative_replay_and_raw_placement(cache):
    boxes, raw, runs, ids = [], [], [], {}

    @cache.gui(width=60, height=25)
    def producer():
        runs.append(cache.current)

    @cache.gui(width=160, height=120)
    def group():
        ids['group'] = cache.current
        handles.append(producer(left=18, top=40, return_extras=True)[2])

    @cache.gui(width=80, height=45)
    def reader(a):
        ids['reader'] = cache.current
        box = a.here
        assert box(3, 4) == (box.x + 3, box.y + 4)
        assert box[2:] == (box.width, box.height)
        boxes.append(box)

    @cache.gui
    def placement(a):
        raw.append((a.left, a.get('top'), a.width, a.height))

    @cache.gui(width=400, height=300)
    def scene():
        ids['parent'] = cache.current
        group(left=12, top=9)
        reader(handles[-1], left=5, top=6)
        placement(handles[-1])

    handles = []
    scene()
    a = handles[-1]
    assert a.here is None
    assert boxes == [(25, 43, 60, 25)]
    cache.states[ids['parent']].left = 200
    cache.flush()
    assert len(boxes) == 1
    cache.states[ids['group']].scroll_offset = 3, 11
    cache.flush()
    assert boxes[-1] == (22, 32, 60, 25)
    cache.states[ids['reader']].top = 20
    cache.flush()
    assert boxes[-1] == (22, 18, 60, 25)
    assert raw == [(18, 40, 60, 25)]
    a.left = 26
    cache.flush()
    assert raw[-1] == (26, 40, 60, 25)
    assert boxes[-1] == (30, 18, 60, 25) and len(runs) == 1
    a.width = 77
    cache.flush()
    assert boxes[-1] == (30, 18, 77, 25)
    assert len(boxes) == 5 and len(raw) == 3


def test_parent_and_nested_closure_restore(cache):
    seen, children, ids = [], [], {}

    @cache.gui
    def producer(picked=0):
        ids['p'] = cache.current

    @cache.gui
    def child():
        children.append(handles[0].picked)

    @cache.gui
    def parent():
        ids['parent'] = cache.current
        a = producer(return_extras=True)[2]
        handles[:] = [a]
        child()
        seen.append(a.picked)

    handles = []
    parent()
    cache.states[ids['p']].picked = 1
    cache.flush()
    assert seen == children == [0, 1]
    cache.invalidate_id(ids['parent'])
    cache.flush()
    assert seen == [0, 1, 1] and children == [0, 1]


def test_retirement_and_cross_window(cache):
    seen, others, held = [], [], []

    @cache.gui
    def producer():
        pass

    @cache.gui
    def reader(a):
        seen.append(a.here)

    @cache.gui
    def scene(show=True, listen=True):
        if show:
            held[:] = [producer(return_extras=True)[2]]
        if listen:
            reader(held[0])

    scene()
    other = RetainedGui(graphics=False)
    try:
        @other.gui
        def foreign():
            others.append(held[0].here)
        foreign()
        assert others == [None]
    finally:
        other.close()
    scene(False)
    assert len(seen) == 2 and seen[-1] is None
    scene(True)
    assert seen[-1] is not None
    scene(True, False)
    held[0].left = 125
    cache.flush()
    assert len(seen) == 3
    cache.close()
    assert held[0].here is None


def test_replaced_native_state_detaches_old_handle(cache):
    seen, held, ids = [], [], []

    @cache.gui(width=40, height=30)
    def producer():
        ids.append(cache.current)

    @cache.gui
    def reader(a):
        seen.append(a.here)

    @cache.gui
    def scene():
        held.append(producer(left=23, top=8, return_extras=True)[2])
        reader(held[-1])

    scene()
    cache.declarations[ids[0]].native.clear()
    cache.invalidate_id(ids[0])
    cache.flush()
    assert seen == [(23, 8, 40, 30), None]
    cache.invalidate(scene)
    cache.flush()
    assert held[0] is not held[-1] and seen[-1] == (23, 8, 40, 30)
    held[-1].left = 42
    cache.flush()
    assert seen[-1] == (42, 8, 40, 30)


def test_memoized_child_returns_replacement_in_same_frame():
    from editor_host import Host
    from meltygui import gui
    held, nodes, boxes = [], [], []

    @gui(width=40, height=24)
    def child(input_value, cache=None):
        nodes.append(cache.current)

    @gui(width=120, height=30)
    def overlay(a):
        boxes.append(a.here)

    @gui
    def scene(input_value=0, cache=None):
        if input_value == 3:
            cache.declarations[nodes[0]].native.clear()
            cache.invalidate_id(nodes[0])
        _, _, a = child(42, key='a', left=5, top=4, return_extras=True)
        held.append(a)
        overlay(a, key='link', left=40, top=3)

    host = Host(scene, input_value=0, left=0., top=0., width=400., height=300.)
    try:
        for step in (1, 2, 3):
            host.frame(input_value=step)
        assert held[-1] is host.cache.states[nodes[0]] and held[-1] is not held[0]
        assert boxes == [(-35, 1, 40, 24)] * 2
    finally:
        held.clear()
        host.close()


def test_conditional_read_and_hidden_mutable_cycle(cache):
    held, nodes, reads = {}, {}, []

    @cache.gui
    def view(label, points: dict):
        nodes[label] = cache.current
        other = held.get(1 - label)
        if other is not None:
            reads.append(len(other.points))

    @cache.gui
    def scene(link=True):
        held[0] = view(0, key=0, return_extras=True)[2]
        held[1] = view(1, key=1, return_extras=True)[2]
        if link:
            assert held[0].here is not None

    scene()
    scene(False)
    cache.invalidate_id(nodes[0])
    cache.flush()
    count = cache.executor.runs
    cache.flush()
    assert cache.executor.runs == count and len(reads) == 3


def test_no_incidental_declaration_reads_or_user_comparison(cache):
    roots, readers, held = [], [], []

    class Opaque:
        def __eq__(self, other):
            pytest.fail('user equality called')

    @cache.gui
    def producer(draw_state=None):
        draw_state.object = (Opaque(),)
        held.append(cache.current)

    @cache.gui
    def reader(a):
        readers.append(a.object)

    @cache.gui
    def scene():
        roots.append(cache.current)
        a = producer(return_extras=True)[2]
        reader(a)

    scene()
    cache.invalidate_id(roots[0])
    cache.flush()
    cache.states[held[0]].left = 20
    cache.flush()
    assert len(roots) == 2 and len(readers) == 1
    cache.invalidate_id(held[0])
    cache.flush()
    assert len(roots) == len(readers) == 2


def test_error_unwind(cache):
    seen = []

    @cache.gui
    def producer(count=2):
        pass

    @cache.gui
    def fails(a):
        assert a.here is not None
        raise ValueError('abort')

    @cache.gui
    def scene():
        a = producer(return_extras=True)[2]
        try:
            fails(a)
        except ValueError:
            seen.append(a.here)
        raise RuntimeError('outer')

    with pytest.raises(RuntimeError, match='outer'):
        scene()
    assert seen[0] is not None
    assert all(state.here is None for state in cache.states.values())


def test_graphics_idle_and_drag():
    """Keep a pin through an orbit. Different projections and link shapes are fine."""
    from editor_host import Host
    example = run_path(str(Path(__file__).parents[1] / 'examples' / 'point_pair.py'))
    host = Host(example['draw_pair'], before=example['helix'](0), after=example['helix'](1.25),
                left=0., top=0., width=780., height=390.)
    try:
        cache = host.cache
        left, right = [cache.states[n] for n, r in cache.records.items() if r[2].__name__ == 'draw_cloud']
        links = next(n for n, r in cache.records.items() if r[2].__name__ == 'draw_motion')
        before = cache.executor.runs
        point = left.points[0][:2]
        host.frame(point)
        assert left.nearest == 0 and cache.executor.ran_since(links, before)
        host.click(*point)
        host.frame((15, 20))
        assert left.pin == 0 and left.nearest is None
        before = cache.executor.runs
        host.frame((310, 39), True)
        host.frame((390, 50), True)
        host.frame((390, 50), False)
        assert left.yaw != right.yaw and cache.executor.ran_since(links, before)
        host.click(*left.points[0][:2])
        assert left.pin is None
        host.frame()
        runs = cache.executor.runs
        host.frame()
        assert cache.executor.runs == runs
    finally:
        host.close()
