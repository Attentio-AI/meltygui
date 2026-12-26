"""Behavioral checks for the throwaway retained graph, without a GPU."""
import pytest
from meltygui.core.rendering.retained_gui_prototype import RetainedGui


def test_old_binding_reports_required_dependency_before_graphics_setup(monkeypatch):
    import meltygui_imgui as imgui
    monkeypatch.delattr(imgui, 'DrawCapture')
    with pytest.raises(RuntimeError, match='requires meltygui-imgui 2.0.5 with DrawCapture'):
        RetainedGui()
    # Graph-only consumers do not need the native drawing API.
    cache = RetainedGui(graphics=False)
    cache.close()


def test_unchanged_caller_skips_result_acknowledgement_but_new_input_checks_it():
    cache = RetainedGui(graphics=False)
    reads = []
    graph = cache.graph

    class ObservedGraph:
        def __getattr__(self, name):
            return getattr(graph, name)

        def result(self, node, consume):
            reads.append(consume)
            return graph.result(node, consume)

        def conclude(self, node):
            # The declaration's single consuming read, combined with its extent.
            reads.append(True)
            return graph.conclude(node)

    cache.graph = ObservedGraph()

    @cache.gui()
    def view(input_value):
        return False, input_value

    try:
        assert view('first') == (False, 'first')
        reads.clear()
        assert view('first') == (False, 'first')
        assert reads == [True]
        reads.clear()
        assert view('second') == (False, 'second')
        assert reads == [False, True]
    finally:
        cache.close()


@pytest.mark.parametrize('position,claimed', [((60, 65), True), ((400, 400), False)])
def test_retained_window_claims_drag_but_background_still_moves_host(position, claimed):
    from meltygui.core.input.input_handler import InputHandler
    cache = RetainedGui(graphics=False)

    @cache.gui(width=100, height=80)
    def view(input_value: object):
        return False, input_value

    view(None, melty_window=True, left=50, top=50)
    handler = InputHandler()
    handler.begin_frame()
    handler.register_hovered('os-background', ['non_blocking_left_mouse_dragged'], priority=10000)
    cache.register_host_pointer(handler, position)
    handler.feed_down('left_mouse', *position, t=1.)
    handler.process_frame()
    handler.feed_move(position[0] + 50, position[1] + 50, t=1.1)
    events, _ = handler.process_frame()
    assert ('os-background' in events) is not claimed
    assert (('gui-pointer', id(cache)) in events) is claimed
    cache.close()


def test_independent_redraw_and_returned_scalar_replay():
    cache = RetainedGui(graphics=False)
    calls = dict(root=0, parent=0, child=0)
    ids = {}
    data = {'value': 1}

    @cache.gui
    def child(input_value: int, cache=None, view_events=None):
        calls['child'] += 1
        ids['child'] = cache.current
        return ('increment' in view_events, input_value + int('increment' in view_events))

    @cache.gui
    def parent(input_value: dict, cache=None):
        calls['parent'] += 1
        ids['parent'] = cache.current
        changed, value = child(input_value['value'])
        input_value['value'] = value
        return changed, input_value

    @cache.gui
    def root(input_value: dict):
        calls['root'] += 1
        return parent(input_value)

    root(data)
    baseline = calls.copy()
    cache.invalidate_id(ids['child'])
    cache.flush()
    assert calls == {**baseline, 'child': baseline['child'] + 1}
    cache.send(ids['child'], 'increment')
    cache.flush()
    assert data['value'] == 2
    before = calls.copy()
    cache.flush()
    assert calls == before  # result consumption converges, no permanent dirty loop
    assert root(data)[0] is True  # root return reaches its external caller once
    assert root(data)[0] is False
    cache.send(ids['child'], 'hover', 'plus')
    cache.flush()
    assert cache.graph.result(ids['child'], False) == (False, 2)
    assert data['value'] == 2  # a pixel-only redraw must not replay old input=1
    cache.close()


def test_conditional_window_reconciliation_under_cached_grandparent():
    cache = RetainedGui(graphics=False)
    state = {'closed': False}
    calls = [0, 0, 0]
    ids = {}

    @cache.gui
    def window(input_value: object, cache=None):
        calls[2] += 1
        ids['window'] = cache.current
        cache.region('click', (0, 0, 20, 20))
        return False, input_value

    @cache.gui
    def owner(input_value: dict, cache=None):
        calls[1] += 1
        ids['owner'] = cache.current
        cache.associate('/tmp/prototype-window-control')
        if not input_value['closed']:
            window(None, melty_window=True)
        return False, input_value

    @cache.gui
    def grandparent(input_value: object):
        calls[0] += 1
        return owner(state)

    grandparent(None)
    assert len(cache.graph.windows()) == 1
    assert cache.graph.contains(ids['window'])
    cache.flush()
    assert calls == [1, 1, 1]
    state['closed'] = True
    cache.invalidate_id(ids['window'])  # ownership removal wins over queued child work
    cache.invalidate('/tmp/prototype-window-control')
    cache.flush()
    assert calls == [1, 2, 1]
    assert cache.graph.windows() == []
    assert not cache.graph.contains(ids['window'])
    assert ids['window'] not in cache.records
    assert ids['window'] not in cache.regions
    state['closed'] = False
    cache.invalidate(state)
    cache.flush()
    assert calls == [1, 3, 2]
    assert len(cache.graph.windows()) == 1
    cache.close()


def test_external_host_frame_retires_roots_and_associated_references():
    import weakref
    import gc
    cache = RetainedGui(graphics=False)

    class Model:
        def __eq__(self, other):
            raise AssertionError('models must not be compared')

        def __hash__(self):
            raise AssertionError('models must not be hashed')

    @cache.gui
    def view(input_value: object):
        return False, input_value

    model = Model()
    reference = weakref.ref(model)
    with cache.frame():
        view(model)
    cache.invalidate(model)
    cache.flush()
    del model
    with cache.frame():
        pass  # external conditional no longer declares the root
    gc.collect()
    assert reference() is None
    assert cache.graph.nodes() == [] and cache.records == {}
    cache.close()


def test_replaced_input_does_not_retain_old_model_or_invalidation_alias():
    import weakref
    import gc
    cache = RetainedGui(graphics=False)

    class Model:
        pass

    @cache.gui
    def view(input_value: object):
        return False, input_value

    model = Model()
    reference = weakref.ref(model)
    view(model)
    view(Model())
    assert cache.invalidate(model) == 0
    del model
    gc.collect()
    assert reference() is None
    cache.close()


def test_body_hot_replacement_invalidates_without_changing_identity():
    cache = RetainedGui(graphics=False)

    @cache.gui
    def view(input_value: object):
        return False, input_value

    view(4)
    node = cache.graph.nodes()[0]

    def replacement(input_value: object, extra=2):
        return True, input_value + extra

    view.__wrapped__.__code__ = replacement.__code__
    view.__wrapped__.__defaults__ = replacement.__defaults__
    # The changed signal repeats forever in this artificial function; execute one
    # dirty root, whose returned result is consumed externally, without polling it.
    cache.flush()
    assert cache.graph.nodes() == [node]
    assert view(4) == (True, 6)
    cache.close()


def test_stale_caller_echo_does_not_undo_independent_edit():
    """Within the frames a caller has to answer in. After them its value shows: test_gui_immediate.py."""
    cache = RetainedGui(graphics=False)

    @cache.gui
    def number(input_value: int, view_events=None):
        return bool(view_events.get('plus')), input_value + int(bool(view_events.get('plus')))

    number(10)
    node = cache.graph.nodes()[0]
    cache.send(node, 'plus')
    cache.flush()
    assert number(10) == (True, 11)
    assert number(10) == (False, 11)
    cache.send(node, 'hover', True)
    cache.flush()
    assert number(10) == (False, 11)
    assert number(11) == (False, 11)  # caller acknowledges the return
    assert number(10) == (False, 10)  # now an intentional reset is a new input
    cache.close()


def test_fresh_injection_dynamic_args_and_state_alias():
    cache = RetainedGui(graphics=False)
    seen = []

    @cache.gui
    def view(input_value: object, draw_state=None, completely_new=3, view_events=None, **kwargs):
        seen.append((completely_new, dict(view_events)))
        return False, input_value

    _, _, state = view(None, completely_new=9, custom_caller='hello', return_extras=True)
    node = cache.graph.nodes()[0]
    cache.send(node, 'click')
    cache.flush()
    cache.invalidate(state)
    cache.flush()
    assert seen == [(9, {}), (9, {'click': True}), (9, {})]
    view(None, completely_new=10, custom_caller='hello')
    assert seen[-1][0] == 10
    cache.close()


def test_failed_owner_keeps_previous_declarations_and_retires_new_ones():
    cache = RetainedGui(graphics=False)
    broken = [False]

    @cache.gui
    def child(input_value: object):
        return False, input_value

    @cache.gui
    def owner(input_value: object):
        child(None, key='old', melty_window=True)
        if broken[0]:
            child(None, key='new', melty_window=True)
            raise ValueError('deliberate')
        return False, input_value

    owner(None)
    original = cache.graph.windows()
    broken[0] = True
    cache.invalidate(owner)
    with pytest.raises(ValueError, match='deliberate'):
        cache.flush()
    assert cache.graph.windows() == original
    cache.close()


def test_window_movement_is_compositor_only_and_does_not_poll_owners():
    cache = RetainedGui(graphics=False)
    count = [0]

    @cache.gui
    def window(input_value: object):
        count[0] += 1
        return False, input_value

    @cache.gui
    def owner(input_value: object):
        count[0] += 1
        return window(None, melty_window=True)

    owner(None)
    node = cache.graph.windows()[0]
    for x in range(20):
        cache.states[node].left, cache.states[node].top = (x, 30)
        cache.flush()
    assert count == [2]
    assert cache.graph.info(node)['rect'][:2] == (19, 30)
    cache.close()


def test_native_hit_query_matches_clipping_and_z_order_after_mutations():
    """Compare against the original Python geometry rules, including portal escape."""
    cache = RetainedGui(graphics=False)
    g = cache.graph
    def add(parent, key, rect, portal=False):
        node = g.declare(parent, 1, key, None, {}, rect, portal)
        g.begin(node)
        return node
    root = add(0, 'root', (10.25, 20.5, 180, 140))
    clipped = add(root, 'clip', (12.5, 15.25, 55, 40))
    leaf = add(clipped, 'leaf', (25.25, 20.5, 100, 90))
    g.commit(leaf, (False, None), False)
    escaped = add(clipped, 'portal', (80.25, 60.5, 100, 80), True)
    content = add(escaped, 'body', (5.25, 6.5, 160, 120))
    g.commit(content, (False, None), False)
    g.commit(escaped, (False, None), False)
    g.commit(clipped, (False, None), False)
    upper = add(root, 'upper', (105.5, 95.25, 110, 70), True)
    g.commit(upper, (False, None), False)
    g.commit(root, (False, None), False)
    def check():
        for x in range(-10, 300, 7):
            for y in range(-10, 300, 9):
                portal = next((n for n in reversed(g.windows())
                               if (lambda r: r[0] <= x < r[0] + r[2] and
                                   r[1] <= y < r[1] + r[3] + 28)(cache.window_rect(n))), None)
                expected = []
                for n in reversed(g.nodes()):
                    ancestor, owner = n, None
                    while ancestor:
                        info = g.info(ancestor)
                        if info['portal']:
                            owner = ancestor
                            break
                        ancestor = info['parent']
                    if owner == portal and cache._inside_clip(n, x, y):
                        expected.append((n, *cache._position(n)))
                assert g.hits(x, y) == (portal, expected)
    try:
        check()
        g.raise_window(escaped)
        check()
        g.state(escaped).left, g.state(escaped).top = (-8.25, 12.5)
        g.allocate(root, (20.5, 40.25, 100, 90))
        check()
        g.retire(upper)
        check()
    finally:
        cache.close()


def test_a_thread_without_the_interpreter_wakes_a_view_through_the_frame_loops_queue():
    """`RetainedCache.wake` is Python. A thread that never takes the interpreter lock (the Rust `Source`'s
    reading thread) gets a (handle, token) instead; what it queues becomes `cache.wake(node)` where a frame
    loop drains it."""
    import gc
    from meltygui.core.windowing import glfw_utils
    from meltygui.model.source_model import Source

    class Cache:
        def __init__(self):
            self.woken = []

        def wake(self, node):
            self.woken.append(node)

    cache, other = Cache(), Cache()
    handle, token = glfw_utils.waker(cache, 41)
    assert glfw_utils.waker(cache, 41) == (handle, token) and glfw_utils.waker(cache, 42)[1] != token != glfw_utils.waker(other, 41)[1]
    source = Source('x = 1\n')
    source.waker = (handle, token)
    source.ask()
    source.settle()
    assert cache.woken == [], 'nothing ran Python on the way'
    glfw_utils.drain_wakes()
    glfw_utils.drain_wakes()
    assert cache.woken == [41] and other.woken == []
    # A cache that is gone is woken no more; the thread may still call the handle.
    del cache
    gc.collect()
    source.splice(0, 0, 'y')
    source.ask()
    source.settle()
    glfw_utils.drain_wakes()
    glfw_utils.close_wakes()
    assert other.woken == []


def test_a_view_run_twice_between_presents_is_reported_once():
    cache = RetainedGui(graphics=False)
    ids = {}

    @cache.gui
    def leaf(input_value: int, cache=None):
        ids['leaf'] = cache.current
        return False, input_value

    @cache.gui
    def other(input_value: int, cache=None):
        ids['other'] = cache.current
        return False, input_value

    leaf(1)
    other(1)
    assert cache.executor.end_frame() is None       # one run each: nothing to report
    for _ in range(3):      # three runs in one frame: named once
        cache.invalidate_id(ids['leaf'])
        cache.flush()
    cache.invalidate_id(ids['other'])
    cache.flush()
    assert cache.executor.end_frame() == [ids['leaf']]
    cache.invalidate_id(ids['leaf'])
    cache.flush()
    assert cache.executor.end_frame() is None       # the next frame counts from zero
    cache.close()


@pytest.mark.parametrize('input_pass', [False, True])
def test_invalidate_node_during_a_run_after_a_run_and_between_frames(input_pass):
    cache = RetainedGui(graphics=False)
    runs, requests = [], []
    cache.request_frame = lambda: requests.append(True)

    @cache.gui
    def child(value):
        runs.append(cache.current)
        if len(runs) == 1:
            assert not cache.invalidate_node(cache.current)

    def frame(repeat=False):
        if input_pass:
            cache._take_later()
            cache.flush()
        with cache.frame():
            child(None)
            if repeat:
                for _ in range(5):
                    assert not cache.invalidate_node(runs[0])
        cache.flush()
        assert cache.executor.end_frame() is None

    try:
        frame(repeat=True)
        assert len(runs) == 1 and requests
        frame()
        assert len(runs) == 2
        requests.clear()
        frame()
        assert len(runs) == 2 and not requests
        for _ in range(5):
            assert cache.invalidate_node(runs[0])
        assert requests
        frame()
        assert len(runs) == 3
        with cache.frame():
            pass
        requests.clear()
        assert not cache.invalidate_node(runs[0]) and not requests
    finally:
        cache.close()


def test_invalidate_node_before_declaration_uses_this_frame():
    cache = RetainedGui(graphics=False)
    runs = []

    @cache.gui
    def child(value):
        runs.append(cache.current)

    try:
        for _ in range(2):
            cache._take_later()
            with cache.frame():
                if runs:
                    assert cache.invalidate_node(runs[0])
                child(None)
            cache.flush()
            assert cache.executor.end_frame() is None
        assert len(runs) == 2 and not cache.later
    finally:
        cache.close()


@pytest.mark.parametrize('when', ['input', 'retire', 'flush'])
@pytest.mark.parametrize('by_value', [False, True])
def test_invalidate_node_covers_the_whole_frame(when, by_value):
    cache = RetainedGui(graphics=False)
    data, runs = [], []

    def notify():
        if by_value:
            cache.invalidate(data)
        else:
            cache.invalidate_node(runs[0])

    @cache.gui
    def reader(value):
        runs.append(cache.current)

    @cache.gui
    def temporary(value):
        cache.on_retire(cache.current, notify)

    try:
        for index in range(4):
            cache._take_later()
            if index == 1:
                cache.graph.invalidate_node(runs[0])  # Raw ImGui input runs before the tree.
            cache.flush()
            if index == 1 and when == 'input':
                notify()
            with cache.frame():
                reader(data)
                if index == 0 and when == 'retire':
                    temporary(None)
            if index == 1 and when == 'flush':
                notify()
            cache.flush()
            assert cache.executor.end_frame() is None
            assert len(runs) == min(index + 1, 3)
    finally:
        cache.close()


@pytest.mark.parametrize('when', ['idle', 'input'])
@pytest.mark.parametrize('request_kind', ['invalidate_node', 'invalidate_id', 'invalidate', 'wake', 'event'])
@pytest.mark.parametrize('final', [140, 100])
def test_invalidate_node_draws_at_the_new_child_width(when, request_kind, final):
    cache = RetainedGui(graphics=False)
    sizes, nodes, data = [], [], []

    @cache.gui(height=30)
    def child(input_value, width=0.):
        sizes.append(width)
        nodes.append(cache.current)

    @cache.gui(height=100)
    def parent(input_value):
        child(data, width=input_value)
        if input_value == 140:
            cache.invalidate([])  # An unrelated change can thaw a drag, but cannot rerun this child.

    try:
        for index, width in enumerate((100, 140, final, final)):
            if when == 'input':
                cache._take_later()
            if index == 1:
                if request_kind == 'event':
                    cache.imgui_input.wake(nodes[0])
                else:
                    getattr(cache, request_kind)(data if request_kind == 'invalidate' else nodes[0])
            if when == 'idle':
                cache._take_later()
            cache.flush()
            with cache.frame():
                parent(width)
            cache.flush()
            assert cache.executor.end_frame() is None
        # A fresh event must run before its caller. Only then is the new width known.
        if request_kind == 'event' and when == 'input':
            assert sizes == [100, 100, final]
        else:
            assert sizes == ([100, 140] if final == 140 else [100, 140, final])
    finally:
        cache.close()


def test_input_already_served_a_queued_invalidation():
    cache = RetainedGui(graphics=False)
    runs = []

    @cache.gui()
    def view(value):
        runs.append(cache.current)

    try:
        for index in range(3):
            if index == 1:
                cache.invalidate_node(runs[0])
            cache._take_later()
            if index == 1:
                cache.graph.invalidate_node(runs[0])  # Raw ImGui input runs before the tree.
            cache.flush()
            with cache.frame():
                view(None)
            cache.flush()
        assert len(runs) == 2
    finally:
        cache.close()


def test_wake_next_runs_a_view_once_in_a_frame_that_also_resizes_it():
    cache = RetainedGui(graphics=False)
    runs, ids = [], {}

    @cache.gui
    def ticker(input_value: int, cache=None, width=0.0):
        runs.append(width)
        ids['ticker'] = cache.current
        cache.wake_next(cache.current)      # it animates: every frame

    @cache.gui
    def root(input_value: int, width=0.0):
        ticker(input_value, width=width)

    def frame(width):
        cache._take_later()     # process_host_input, without the pointer
        cache.flush()
        with cache.frame():
            root(1, width=width)
        cache.flush()
        return cache.executor.end_frame()

    assert frame(100.0) is None and runs == [100.0]
    assert frame(120.0) is None and runs == [100.0, 120.0]              # resized: once, at the new size
    assert frame(120.0) is None and runs == [100.0, 120.0, 120.0]       # nothing else ran it: the wake does
    cache.invalidate_id(ids['ticker'])                                  # its input ran it before the tree
    assert frame(120.0) is None and len(runs) == 4
    cache.close()


def test_pointer_moves_run_no_view_while_a_layout_gesture_has_the_pointer():
    from types import SimpleNamespace
    cache = RetainedGui(graphics=False)
    runs = []

    @cache.gui(width=100, height=100)
    def hovered(input_value: int):
        runs.append(input_value)

    hovered(1)

    def move(x, right=False):
        io = SimpleNamespace(mouse_pos=(x, 10.0), mouse_down=(False, right, False), keys_down=(), key_ctrl=False,
                             key_shift=False, key_alt=False, key_super=False, mouse_wheel=0.0, mouse_wheel_horizontal=0.0)
        cache.imgui_input.process(io)
        cache.flush()
        return len(runs)

    assert move(10.0) == 2 and move(11.0) == 3          # raw samples: it runs for every move over it
    assert move(12.0, right=True) == 4                  # the press, before the layout takes the drag
    cache.geometry.gesture = {'button': 1}              # what geometry.pointer holds during a resize drag
    assert move(13.0, right=True) == 4 and move(14.0, right=True) == 4      # the drag's moves run nothing
    assert move(14.0) == 5                              # the release reaches it: a right click acts on release
    cache.geometry.gesture = None
    assert move(14.0, right=True) == 6
    cache.geometry.gesture = {'button': 1}
    assert move(15.0, right=True) == 6
    cache.geometry.gesture = None
    assert move(15.0, right=True) == 7 and move(15.0, right=True) == 7      # once after the gesture, then at rest
    cache.close()


def test_a_reported_edit_runs_the_caller_once():
    cache = RetainedGui(graphics=False)
    runs, ids = dict(parent=0), {}

    @cache.gui
    def box(input_value: dict, cache=None, view_events=None):
        ids['box'] = cache.current
        if 'grow' in view_events:
            input_value['size'] += 1        # in place: the caller's object
            return True, input_value
        return False, input_value

    @cache.gui
    def number(input_value: int, cache=None, view_events=None, step=0):
        ids['number'] = cache.current
        grown = 'grow' in view_events or step > input_value
        return grown, input_value + grown

    @cache.gui
    def parent(input_value: dict, step=0):
        runs['parent'] += 1
        box(input_value['box'])
        changed, input_value['count'] = number(input_value['count'], step=step)
        return False, input_value

    data = {'box': {'size': 1}, 'count': 1}
    parent(data)
    assert cache.executor.end_frame() is None and runs['parent'] == 1
    for view, read in (('box', lambda: data['box']['size']), ('number', lambda: data['count'])):
        cache.send(ids[view], 'grow')       # the view runs on its own, then its caller for the edit
        cache.flush()
        assert read() == 2 and cache.executor.end_frame() is None
    assert runs['parent'] == 3
    parent(data, step=3)                    # an edit made in answer to the caller's own argument
    cache.flush()
    assert data['count'] == 3 and runs['parent'] == 4 and cache.executor.end_frame() is None
    cache.close()


def test_a_pointer_move_in_a_frame_that_resizes_the_window_runs_the_root_once():
    from types import SimpleNamespace
    cache = RetainedGui(graphics=False)
    runs, size = [], [None]

    @cache.gui
    def root(input_value: int = None, width=0.0, height=0.0):
        runs.append(width)

    def frame(x, width, right=True):
        io = SimpleNamespace(mouse_pos=(x, 10.0), mouse_down=(False, right, False), keys_down=(), key_ctrl=False,
                             key_shift=False, key_alt=False, key_super=False, mouse_wheel=0.0, mouse_wheel_horizontal=0.0)
        resizing, size[0] = size[0] not in (None, width), width      # _GuiWindow.draw
        cache._take_later()
        cache.imgui_input.process(io, resizing)     # process_host_input, without the layout's pointer
        cache.flush()
        with cache.frame():
            root(None, width=width, height=100.0)
        cache.flush()
        return cache.executor.end_frame()

    assert frame(10.0, 100.0) is None and runs == [100.0]
    assert frame(20.0, 110.0) is None and runs == [100.0, 110.0]            # the drag moves and resizes: once, at the new size
    assert frame(30.0, 120.0) is None and runs == [100.0, 110.0, 120.0]
    assert frame(40.0, 120.0) is None and runs[3:] == [120.0]               # the size held: the move reaches it
    assert frame(50.0, 130.0) is None and runs[4:] == [130.0]
    assert frame(50.0, 130.0, right=False) is None and runs[5:] == [130.0]  # the release, once
    cache.close()


def test_float_noise_in_an_allocation_is_no_new_place():
    """A layout frame's size is the difference of two edges on the surface: 266.72 comes back as
    266.72000000000116. Allocating that must not run the view again (a dropdown's list did, twice in
    the frame it opened: bug 4bb98dbe87c9)."""
    cache = RetainedGui(graphics=False)
    g = cache.graph
    try:
        node = g.declare(0, 1, 'list', None, {}, (0.0, 24.0, 266.72, 88.0), True)
        g.begin(node)
        g.commit(node, (False, None), False)
        assert not g.dirty(node)
        assert g.allocate(node, (0.0, 24.0, 41881.28 + 266.72 - 41881.28, 88.0)) is False
        assert not g.dirty(node)
        assert g.allocate(node, (0.0, 24.0, 267.0, 88.0)) is True       # a real move still is one
    finally:
        cache.close()
