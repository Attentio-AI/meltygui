"""Window annotations own @gui dispatch and lifetime, not application code."""
from types import SimpleNamespace

import pytest
from test_relative_style import typeface as typeface

from meltygui.core.conversion.dict_conversion import DictConversion
from meltygui.core.rendering.gui_prototype import _window, gui
from meltygui.core.rendering.gui_window_prototype import _GuiWindow


def host(monkeypatch, *, graphics=False):
    from meltygui.core.melty import Melty
    monkeypatch.setattr(Melty, 'root_fill', (400., 250., 30.), raising=False)
    window = _GuiWindow(graphics=graphics)
    if graphics:
        window.input_backend = SimpleNamespace(drag_mouse_pos=None)
    monkeypatch.setattr(window.cache, 'process_host_input', lambda **kwargs: None)
    monkeypatch.setattr(window.cache, 'present', lambda origin: None)
    surface = SimpleNamespace(_gui_prototype=window, request_frame=lambda: None)
    return window, surface


def test_public_gui_requires_window_scope():
    @gui
    def view(input_value: object):
        return False, input_value

    with pytest.raises(RuntimeError, match='@glfw_window'):
        view(None)


def test_window_dispatch_caches_and_forwards_dynamic_inputs(monkeypatch):
    from meltygui.core.runtime.app import _root_body
    window, surface = host(monkeypatch)
    calls = []

    @gui
    def view(input_value: object, draw_state=None, new_argument=3, **kwargs):
        calls.append((new_argument, draw_state.width, draw_state.height))
        return False, input_value

    config = {'view_kwargs': {'new_argument': 8}}
    body = _root_body(view, 'native root', config=config)
    body(surface)
    body(surface)
    assert calls == [(8, 400., 250.)]
    config['view_kwargs']['new_argument'] = 9
    body(surface)
    assert calls[-1] == (9, 400., 250.) and len(calls) == 2
    window.cache.invalidate(view)
    body(surface)
    assert len(calls) == 3
    assert _window.get() is None
    window.close()


def test_settings_edit_reaches_the_root_without_more_input(monkeypatch):
    from meltygui.core.runtime.app import _root_body
    window, surface = host(monkeypatch)
    values = {'grid': False}
    draws = []

    @gui
    def root():
        draws.append(values['grid'])

    def edit(width):
        changed = not values['grid']
        values['grid'] = True
        return changed

    surface.settings = SimpleNamespace(draw=edit)
    try:
        draw = _root_body(root, 'settings')
        draw(surface)
        assert draws == [False]
        draw(surface)
        draw(surface)
        assert draws == [False, True]
    finally:
        window.close()

def test_two_windows_own_separate_injected_state_and_close_releases_it(monkeypatch):
    import weakref
    import gc

    class LocalState(DictConversion):
        def __init__(self):
            super().__init__()
            self.count = 0

    states = []

    @gui(use_cache=False)
    def app(input_value: object, state: LocalState = None):
        state.count += 1
        states.append(weakref.ref(state))
        return False, state.count

    first, left = host(monkeypatch)
    second, right = host(monkeypatch)
    assert first.draw(left, app, {}) == (False, 1)
    assert first.draw(left, app, {}) == (False, 2)
    assert second.draw(right, app, {}) == (False, 1)
    assert states[0]() is states[1]() and states[0]() is not states[2]()
    first.close()
    gc.collect()
    assert states[0]() is None and states[2]() is not None
    second.close()
    assert _window.get() is None


@pytest.mark.parametrize('cached', [True, False])
def test_render_error_keeps_value_and_recovers(monkeypatch, gl_context, style_rules, cached):
    from conftest import begin_frame, end_frame
    from meltygui import style
    import meltygui_imgui as imgui

    window = _GuiWindow()
    messages, results, continued = [], [], []
    text = imgui.text_wrapped

    def record(message):
        messages.append(message)
        text(message)

    monkeypatch.setattr(imgui, 'text_wrapped', record)

    @gui(use_cache=cached)
    def child(input_value, margin=None):
        # A bad property should leave the other edit visible.
        with style(margin=margin, outline=float("inf") if margin == 1 else -1):
            if margin == 0:
                raise ValueError('bad value')
            imgui.text('inside')
            bottom = imgui.get_item_rect_max().y
            imgui.dummy(20, 8)
            gap = imgui.get_item_rect_min().y - bottom - imgui.get_style().item_spacing.y
            draw = imgui.get_window_draw_list()
            draw.add_rect_filled(10, 10, 80, 40, 0xff202020)
            before = draw.vtx_buffer_size
            draw.add_rect(10, 10, 80, 40, 0xffffffff)
            continued.append((gap, draw.vtx_buffer_size > before))
        imgui.text('after')
        return margin == 3, input_value + (margin == 3)

    @style(background=0)  # Start with paint active so even the first bad edit has a visible control.
    @gui
    def root(margin=None):
        results.append(child(7, margin=margin, width=240, height=None))
        imgui.text('still here')

    token = _window.set(window)
    try:
        for margin in ((1, 2), 0, 1, 3):
            begin_frame()
            imgui.begin('render errors')
            try:
                with window.cache.frame():
                    root(margin, width=280, height=220)
                window.cache.flush()
            finally:
                imgui.end()
                end_frame()
        assert continued == [(0, False), (2, True), (6, False)]
        assert results == [(False, 7)] * 3 + [(True, 8)]
        assert len(messages) == 3
        assert 'TypeError' in messages[0] and 'style(margin=' in messages[0]
        assert 'ValueError: bad value' in messages[1]
        assert 'style(outline=' in messages[2]
    finally:
        _window.reset(token)
        window.close()


def test_render_error_floats_without_moving_content():
    from editor_host import Host
    from meltygui import style
    import meltygui_imgui as imgui

    positions = []

    @gui
    def root(broken=False):
        imgui.text('before')
        with style(margin=float('inf') if broken else None):
            positions.append(tuple(imgui.get_cursor_screen_pos()))
            imgui.text('after')

    host = Host(root, width=240, height=None)
    try:
        graph = host.cache.graph
        rect = graph.rect(1)
        host.frame(broken=True)
        assert positions[-1] == positions[0]
        assert graph.rect(1) == rect
        error, = graph.windows()
        assert graph.parent(error) == 1
        assert 'style(margin=' in host.cache.invocations[error][0]
        host.frame()
        runs = host.cache.executor.runs
        host.frame()
        assert host.cache.executor.runs == runs
        host.frame(broken=False)
        assert not graph.windows() and graph.rect(1) == rect
    finally:
        host.close()


def test_render_error_windows_leave_each_other_visible():
    from editor_host import Host
    from meltygui import style

    @gui
    def root():
        style(margin=float('inf'), outline=float('inf'))

    host = Host(root, width=240, height=120)
    try:
        cache = host.cache
        first, second = cache.graph.windows()
        x, y, w, h = cache.window_rect(first)
        left, top, width, height = cache.window_rect(second)
        assert left >= x + w or x >= left + width or top >= y + h or y >= top + height
    finally:
        host.close()


def test_render_error_keeps_moved_margin_window_when_outline_fails():
    from editor_host import Host
    from meltygui import style

    @gui
    def root(outline=2):
        style(margin=float('inf'), outline=outline)

    host = Host(root, width=240, height=120)
    try:
        cache = host.cache
        margin, = cache.graph.windows()
        moved = (60., 100., 320., 90.)
        cache.graph.allocate(margin, moved)
        host.frame()
        host.frame(outline=float('inf'))
        assert 'style(margin=' in cache.invocations[margin][0]
        assert cache.graph.rect(margin) == moved
        assert len(cache.graph.windows()) == 2
    finally:
        host.close()


def test_render_error_in_child_arguments_keeps_parent_running(monkeypatch, gl_context):
    from conftest import begin_frame, end_frame
    import meltygui_imgui as imgui

    window = _GuiWindow()
    messages, results = [], []
    monkeypatch.setattr(imgui, 'text_wrapped', messages.append)

    @gui
    def child(input_value):
        return True, input_value + 1

    @gui
    def root():
        results.append(child(7, width=float('nan')))
        results.append(child(8, key='sibling', width=120, height=30))

    token = _window.set(window)
    begin_frame()
    imgui.begin('child arguments')
    try:
        with window.cache.frame():
            root(width=280, height=220)
        assert results == [(False, 7), (True, 9)]
        assert len(messages) == 1 and 'child' in messages[0] and 'width' in messages[0]
    finally:
        imgui.end()
        end_frame()
        _window.reset(token)
        window.close()


def test_render_error_outside_body(monkeypatch, gl_context):
    from conftest import begin_frame, end_frame
    import meltygui_imgui as imgui

    window = _GuiWindow()
    surface = SimpleNamespace(request_frame=lambda: None)
    monkeypatch.setattr(window.cache, 'process_host_input', lambda **kwargs: None)
    window.input_backend = SimpleNamespace(drag_mouse_pos=None)
    messages = []
    monkeypatch.setattr(imgui, 'text_wrapped', messages.append)

    @gui
    def root():
        pass

    begin_frame()
    imgui.begin('host error')
    try:
        assert window.draw(surface, root, {'width': float('nan')}) == (False, None)
        assert len(messages) == 1 and 'width' in messages[0]
        assert _window.get() is None
    finally:
        imgui.end()
        end_frame()
        window.close()


def test_render_error_before_root_is_presented(monkeypatch, gl_context):
    from conftest import begin_frame, end_frame
    import meltygui_imgui as imgui

    window = _GuiWindow()
    window.input_backend = SimpleNamespace(drag_mouse_pos=None)
    surface = SimpleNamespace(request_frame=lambda: None)
    shown = []

    def fail(**kwargs):
        raise ValueError('host input')

    monkeypatch.setattr(window.cache, 'process_host_input', fail)
    monkeypatch.setattr(window.cache, '_draw_image', lambda dl, node, *rect: shown.append(node))

    @gui
    def root():
        pass

    begin_frame()
    imgui.begin('early error')
    try:
        assert window.draw(surface, root, {}) == (False, None)
        error, = window.cache.graph.windows()
        assert shown == [error]
    finally:
        imgui.end()
        end_frame()
        window.close()


def test_window_scope_unwinds_on_error_and_survives_replaced_body(monkeypatch):
    window, surface = host(monkeypatch)

    @gui(use_cache=False)
    def app(input_value: object):
        raise ValueError('deliberate')

    with pytest.raises(ValueError, match='deliberate'):
        window.draw(surface, app, {})
    assert _window.get() is None

    def replacement(input_value: object, added=5):
        return False, added

    app.__wrapped__.__code__ = replacement.__code__
    app.__wrapped__.__defaults__ = replacement.__defaults__
    assert window.draw(surface, app, {}) == (False, 5)
    window.close()


def test_returned_edits_reach_uncached_window_caller(monkeypatch):
    window, surface = host(monkeypatch)
    model = {'value': 10}

    @gui
    def child(input_value: int, view_events=None):
        return bool(view_events.get('plus')), input_value + int(bool(view_events.get('plus')))

    @gui(use_cache=False)
    def app(input_value: object):
        changed, model['value'] = child(model['value'])
        return changed, model['value']

    assert window.draw(surface, app, {}) == (False, 10)
    node = window.cache.graph.nodes()[0]
    window.cache.send(node, 'plus')
    assert window.draw(surface, app, {}) == (True, 11)
    assert window.draw(surface, app, {}) == (False, 11)
    window.close()


@pytest.fixture
def desktop_frames(monkeypatch):
    from meltygui.core.windowing import surface as desktop
    windows = {}

    def start(root, *, render=False):
        class Surface:
            session = None
            closed = False

            def __init__(self, name, body, **kwargs):
                self.body = body
                self.on_close = kwargs.get('on_close')
                self._gui_prototype = host(monkeypatch, graphics=render)[0]
                self.requested = False
                windows[name] = self

            def request_frame(self):
                self.requested = True

        def frame(name='parent'):
            surface = windows[name]
            surface.requested = False
            window = surface._gui_prototype
            with window.cache.capture_frame():
                window.cache._take_later()
                surface.body(surface)
            window.sync_children()
            return window.cache

        monkeypatch.setattr(desktop, 'Surface', Surface)
        Surface('parent', lambda s: s._gui_prototype.draw(s, root, {}))
        frame()
        return frame

    start.windows = windows
    yield start
    for surface in windows.values():
        surface._gui_prototype.close()


@pytest.mark.parametrize('cached', [True, False])
def test_native_child_lifetime_and_edits(desktop_frames, cached):
    values = {'a': 10, 'b': 20}

    @gui
    def child(value, view_events=None):
        return 'plus' in view_events, value + int('plus' in view_events)

    @gui(use_cache=cached)
    def root():
        for key, value in values.items():
            _, values[key] = child(value, key=key, name=key, os_window=True)

    frame = desktop_frames(root)
    parent = frame()
    assert list(desktop_frames.windows) == ['parent', 'a', 'b']
    owner, a, b = desktop_frames.windows.values()
    assert not a.closed and not b.closed
    cache = frame('a')
    cache.send(cache.graph.nodes()[0], 'plus')
    frame('a')
    frame()
    assert values == {'a': 11, 'b': 20}
    frame()
    frame('a')
    assert cache.invocations[cache.graph.nodes()[0]][0] == 11
    cache.send(cache.graph.nodes()[0], 'plus')
    frame('a')
    frame()
    assert values == {'a': 12, 'b': 20}
    del values['a']
    parent.invalidate(root)
    frame()
    assert a.closed and not b.closed
    owner._gui_prototype.close()
    assert b.closed


@pytest.mark.parametrize('cached', [True, False])
@pytest.mark.parametrize('alternate_cached', [True, False])
def test_native_child_swap_renderer(desktop_frames, style_rules, cached, alternate_cached):
    from meltygui import style
    seen, values = {}, {'A': 2, 'B': 5}
    swapped = False
    edit = False

    @gui(use_cache=cached, state_id='preview')
    def original(value, label, draw_state=None):
        seen[label] = 'original', value, draw_state
        if edit:
            return True, value + 1

    @gui(use_cache=alternate_cached)
    def alternate(value, label, draw_state=None):
        seen[label] = 'alternate', value, draw_state
        if edit:
            return True, value + 10

    @gui
    def root():
        for key in ('BA' if swapped else 'AB'):
            with style(inside={original: style(view=alternate)} if swapped and key == 'A' else {}):
                _, values[key] = original(values[key], key, key=key, name=key, os_window=True)

    frame = desktop_frames(root)
    parent = frame()
    surfaces = desktop_frames.windows.copy()
    a = frame('A')
    frame('B')
    state = seen['A'][2]
    assert state is not seen['B'][2]
    swapped = True
    parent.invalidate(root)
    frame()
    assert desktop_frames.windows == surfaces and not surfaces['A'].closed
    assert surfaces['A'].requested
    assert seen['A'][0] == 'original'
    edit = True
    assert frame('A') is a
    assert seen['A'] == ('alternate', 2, state)
    edit = swapped = False
    frame()  # Accept the pending edit in the same declaration that restores the original.
    assert values == {'A': 12, 'B': 5}
    frame()
    frame('A')
    frame('B')
    assert seen['A'] == ('original', 12, state)
    assert seen['B'][:2] == ('original', 5)
    assert desktop_frames.windows == surfaces and not surfaces['A'].closed


def test_native_child_receives_name(desktop_frames):
    seen = []

    @gui
    def panel(value=0, name=''):
        seen.append(name)

    @gui
    def root():
        panel(name='inline')
        panel(name='Inspector', key=1, os_window=True)

    frame = desktop_frames(root)
    frame('Inspector')
    assert seen == ['inline', 'Inspector']


@pytest.mark.parametrize('cached', [True, False])
def test_native_child_close_wakes_caller(desktop_frames, cached):
    opened = True
    runs = []

    def dismiss(surface):
        nonlocal opened
        opened = False

    @gui
    def panel():
        pass

    @gui(use_cache=cached)
    def root():
        runs.append(opened)
        if opened:
            panel(os_window=True, on_close=dismiss)

    frame = desktop_frames(root)
    frame()
    child = desktop_frames.windows['panel']
    assert child.on_close(child) is None
    assert desktop_frames.windows['parent'].requested
    frame()
    assert runs[-1] is False and child.closed


def test_native_child_keeps_secondary_value(desktop_frames):
    seen = []

    @gui
    def field(label, value=0):
        seen.append((label, value))

    @gui
    def root():
        field('Amount', 42, os_window=True)

    frame = desktop_frames(root)
    frame('field')
    assert seen == [('Amount', 42)]


def test_native_child_returns_resolved_input(desktop_frames):
    seen = []

    @gui
    def counter(count: int = 8, view_events=None):
        if 'plus' in view_events:
            return True, count + 1

    @gui
    def root():
        seen.append(counter(os_window=True))

    frame = desktop_frames(root)
    cache = frame('counter')
    frame()
    assert seen == [(False, None), (False, 8)]
    cache.send(cache.graph.nodes()[0], 'plus')
    frame('counter')
    frame()
    frame()
    assert seen[-2:] == [(True, 9), (False, 9)]
    frame('counter')
    frame()
    assert len(seen) == 4


@pytest.mark.parametrize('in_window, cached', [(True, True), (True, False), (False, True)])
def test_native_child_edit_reaches_shared_readers(desktop_frames, in_window, cached):
    shared = {'n': 0}
    seen = []
    edit = False

    @gui
    def reader(label, data):
        seen.append((label, data['n']))

    @gui(use_cache=cached)
    def editor(model):
        nonlocal edit
        if edit:
            edit = False
            model['n'] += 1
            return True, model

    @gui
    def root():
        reader('inline', shared)
        reader('desktop', shared, os_window=True)
        editor(shared, os_window=in_window)

    frame = desktop_frames(root)
    frame('reader')
    owner = 'editor' if in_window else 'parent'
    cache = frame(owner)
    edit = True
    cache.invalidate(editor)
    frame(owner)
    for _ in range(2):
        frame()
        frame('reader')
    assert seen == [('inline', 0), ('desktop', 0), ('inline', 1), ('desktop', 1)]
    shared['n'] = 2
    cache.invalidate(shared)
    frame()
    frame('reader')
    assert seen[4:] == [('inline', 2), ('desktop', 2)]


def test_native_child_wakes_only_immediate_readers_of_the_edit(desktop_frames):
    shared, other = {}, {}

    @gui(use_cache=False)
    def reader(data, extra=None):
        pass

    @gui
    def root():
        reader(shared, name='primary', os_window=True)
        reader(None, extra=shared, name='secondary', os_window=True)
        reader(other, name='unrelated', os_window=True)

    frame = desktop_frames(root)
    parent = frame()
    for name in ('primary', 'secondary', 'unrelated'):
        frame(name)
    parent.invalidate(shared)
    assert [name for name, s in desktop_frames.windows.items() if s.requested] == ['primary', 'secondary']


@pytest.mark.parametrize('selector', [False, True])
def test_native_child_follows_caller_margin(desktop_frames, gl_context, style_rules, selector):
    from meltygui import imgui, style
    gaps = {}

    @gui
    def pair(label):
        imgui.dummy(20, 8)
        bottom = imgui.get_item_rect_max().y
        imgui.dummy(20, 8)
        gaps[label] = imgui.get_item_rect_min().y - bottom

    margin = 4

    @gui
    def root():
        look = style(margin=margin)
        with style(inside={pair: look}) if selector else look:
            pair('inline')
            pair('desktop', os_window=True)

    frame = desktop_frames(root, render=True)
    frame('pair')
    parent = frame()
    frame('pair')
    assert gaps == {'inline': 12, 'desktop': 12}
    margin = 0
    parent.invalidate(root)
    frame()
    frame('pair')
    assert gaps == {'inline': 4, 'desktop': 4}


@pytest.mark.parametrize('cached', [True, False])
def test_native_child_inherits_font(typeface, desktop_frames, style_rules, cached):
    from meltygui import imgui, style

    seen = {}
    offset = 6

    @gui(use_cache=cached, height=36)
    def label(where):
        seen[where] = imgui.get_font_size()
        imgui.text(where)

    @gui
    def root():
        with style(font_size=offset), style(margin=2):
            label('inline')
            label('desktop', os_window=True)
        seen['outside'] = imgui.get_font_size()

    atlas = typeface(lambda: None)
    frame = desktop_frames(root, render=True)
    frame('label')
    atlas.settle()
    parent = frame()
    frame('label')
    assert seen == {'inline': 24, 'desktop': 24, 'outside': 18}
    offset = 0
    parent.invalidate(root)
    frame()
    frame('label')
    assert seen == {'inline': 18, 'desktop': 18, 'outside': 18}


def test_root_space_starts_under_the_title_bar(monkeypatch):
    """A view at top=0 of the root sits below the window's 30 px title bar and one that takes the
    root's height ends at the surface's bottom, so no app adds the bar's height."""
    from meltygui.core.runtime.app import _root_body
    window, surface = host(monkeypatch)
    shown = []
    monkeypatch.setattr(window.cache, 'present', shown.append)

    @gui(listen=())
    def child(input_value: object):
        return None

    @gui(use_cache=False)
    def root(input_value: object, width=None, height=None):
        child(None, name='child', left=0., top=0., width=width, height=height)

    _root_body(root, 'native root', config={'view_kwargs': {}})(surface)
    (node,) = window.cache.root_ids
    assert shown == [(0., 30.)] and window.cache.geometry.inset == 30.
    assert tuple(window.cache.graph.rect(node)) == (0., 0., 400., 250.)
    window.close()


def test_root_is_never_under_one_pixel(monkeypatch):
    """A window the compositor made 40 by 10, lower than its 30 px title bar, still hands the root
    a size of at least 1 by 1 instead of a negative height (examples/gui_todo.py crashed)."""
    from meltygui.core.rendering.gui_native_collision import NativeCollision
    window, surface = host(monkeypatch)
    sizes = []

    @gui(use_cache=False)
    def root(input_value: object, width=None, height=None):
        sizes.append((width, height))

    window.draw(surface, root, {})
    native = window.cache.geometry.native = NativeCollision(window.cache.geometry)
    native.observe((((100., 140.), (100., 110.)), ((0., 1200.), (0., 900.)), 'feed', 1, ((), ())))
    window.draw(surface, root, {})
    window.draw(surface, root, {})
    assert sizes[0] == (400., 250.) and sizes[1:] == [(40., 1.), (40., 1.)]
    window.close()
