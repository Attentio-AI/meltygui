"""A view moved to a desktop window with `os_window=True` is used as it was inline: the styles
around its call, an in-place edit of a shared model, the value it resolved and its arguments.

    .venv/bin/pytest tests/test_gui_child_window.py
"""
from types import SimpleNamespace

import pytest

from meltygui import gui, style
from meltygui.core.rendering.gui_window_prototype import _GuiWindow
from meltygui.core.styling import relative_style


@pytest.fixture
def desk(monkeypatch):
    """`desk(root)` hosts `root` without graphics; each `os_window=True` call under it opens a
    surface kept in `desk.opened`. `desk.frame()` is one frame of the root, `desk.show(surface)`
    one of a window, `desk.press(surface)` sends its root view the event 'plus'."""
    from meltygui.core.melty import Melty
    from meltygui.core.windowing import surface as desktop
    monkeypatch.setattr(Melty, 'root_fill', (400., 250., 30.), raising=False)
    windows = []

    def hosted():
        window = _GuiWindow(graphics=False)
        monkeypatch.setattr(window.cache, 'process_host_input', lambda **kwargs: None)
        monkeypatch.setattr(window.cache, 'present', lambda origin: None)
        windows.append(window)
        return window

    class Surface:
        session = None
        closed = False

        def __init__(self, name, body, on_close=None, **kwargs):
            self.title, self.body, self.on_close = name, body, on_close
            self._gui_prototype, self.asked, self.served = hosted(), 0, 0
            desk.opened.append(self)

        def request_frame(self):
            self.asked += 1

    monkeypatch.setattr(desktop, 'Surface', Surface)

    def desk(root):
        desk.window, desk.root = hosted(), root
        desk.parent = SimpleNamespace(_gui_prototype=desk.window, request_frame=lambda: None)
        return desk

    def frame():
        desk.window.cache._take_later()
        result = desk.window.draw(desk.parent, desk.root, {})
        desk.window.sync_children()
        return result

    def show(surface):
        surface._gui_prototype.cache._take_later()
        surface.body(surface)

    def press(surface):
        cache = surface._gui_prototype.cache
        cache.send(cache.graph.nodes()[0], 'plus')
        show(surface)

    def pump():
        """As the frame loop: only the windows that asked for a frame draw one. Their titles."""
        due = [surface for surface in desk.opened if surface.asked > surface.served]
        for surface in due:
            surface.served = surface.asked
            show(surface)
        return [surface.title for surface in due]

    desk.opened, desk.frame, desk.show, desk.press, desk.pump = [], frame, show, press, pump
    yield desk
    for window in windows:
        window.close()


@pytest.fixture(autouse=True)
def rules(style_rules):
    yield style_rules
    relative_style.RUNNING.clear()
    relative_style.switch(relative_style.ROOT)


@pytest.fixture
def drawn(monkeypatch):
    """`drawn(root)` is a graphics host of `root` (editor_host.Host); a window opened under it is
    drawn by `drawn.show()`, through the frame of a surface."""
    from editor_host import Host
    from meltygui.core.melty import Melty
    from meltygui.core.windowing import surface as desktop
    hosts, opened = [], []

    class Surface:
        session = settings = None
        closed = False

        def __init__(self, name, body, **kwargs):
            self.body, self._gui_prototype = body, _GuiWindow()
            self.impl = SimpleNamespace(drag_mouse_pos=None, gui_character_callback=None)
            opened.append(self)

        def request_frame(self):
            pass

    monkeypatch.setattr(desktop, 'Surface', Surface)
    monkeypatch.setattr(Melty, 'root_fill', (400., 250., 0.), raising=False)

    def drawn(root):
        hosts.append(Host(root))
        hosts[-1].window.sync_children()
        return hosts[-1]

    def show():
        for surface in opened:
            window = surface._gui_prototype
            monkeypatch.setattr(window.cache, 'present', lambda origin: None)
            monkeypatch.setattr(window.cache, 'register_host_pointer', lambda *pointer: None)
            with window.cache.capture_frame():
                surface.body(surface)

    drawn.show = show
    yield drawn
    for surface in opened:
        surface._gui_prototype.close()
    for host in hosts:
        host.close()


def test_the_styles_around_the_call_hold_in_the_window(drawn):
    """Two items of a view called under `with style(margin=4)` are as far apart in its window as inline."""
    from meltygui import imgui
    gaps = {}

    @gui(width=120, height=80)
    def panel(value=0, tag=''):
        imgui.dummy(40, 20)
        above = imgui.get_item_rect_max()[1]
        imgui.dummy(40, 20)
        gaps[tag] = imgui.get_item_rect_min()[1] - above

    def root():
        panel(0, 'bare', left=0, top=100)
        with style(margin=4):
            panel(0, 'inline', left=0, top=0)
            panel(0, 'window', os_window=True)

    host = drawn(root)
    for _ in range(3):
        host.frame()
        host.window.sync_children()
        drawn.show()
    assert gaps['inline'] == gaps['bare'] + 8 and gaps['window'] == gaps['inline'], gaps
    assert relative_style.NOW[0] is relative_style.ROOT        # and ends with the window's frame


def test_a_row_that_names_the_view_is_applied_once_in_the_window(drawn):
    """`inside={panel: style(margin=4)}` gives the same gap inline and in the window."""
    from meltygui import imgui
    gaps = {}

    @gui(width=120, height=80)
    def panel(value=0, tag=''):
        imgui.dummy(40, 20)
        above = imgui.get_item_rect_max()[1]
        imgui.dummy(40, 20)
        gaps[tag] = imgui.get_item_rect_min()[1] - above

    def root():
        panel(0, 'bare', left=0, top=100)
        with style(inside={panel: style(margin=4)}):
            panel(0, 'inline', left=0, top=0)
            panel(0, 'window', os_window=True)

    host = drawn(root)
    for _ in range(3):
        host.frame()
        host.window.sync_children()
        drawn.show()
    assert gaps['inline'] == gaps['bare'] + 8 and gaps['window'] == gaps['inline'], gaps

def test_an_edit_in_place_reaches_the_other_readers(desk):
    """One window edits a shared dict in place: the inline view of it and the other window run again."""
    model = {'count': 0}
    shown = {}

    @gui
    def editor(value: dict, view_events=None):
        if 'plus' in view_events:
            value['count'] += 1
            return True, value

    @gui
    def reader(value: dict, tag=''):
        shown[tag] = value['count']

    @gui
    def root():
        editor(model, name='editor', os_window=True)
        reader(model, 'inline')
        reader(model, 'second', os_window=True)

    desk(root).frame()
    desk.frame()
    first, second = desk.opened
    desk.show(first), desk.show(second)
    assert shown == {'inline': 0, 'second': 0}
    asked = second.asked
    desk.press(first)
    assert model == {'count': 1} and second.asked > asked      # the other window draws a frame
    desk.frame()
    desk.show(second)
    assert shown == {'inline': 1, 'second': 1}
    asked = second.asked
    desk.frame(), desk.show(first), desk.show(second), desk.frame()
    assert second.asked == asked                               # and nothing runs once it is shown


@pytest.mark.parametrize('cached', [True, False])
def test_a_window_asks_for_its_frame_after_an_edit_in_place_elsewhere(desk, cached):
    """The reading window, cached or immediate, is drawn because it asked, and only then."""
    model = {'count': 0}
    shown = []

    @gui
    def editor(value: dict, view_events=None):
        if 'plus' in view_events:
            value['count'] += 1
            return True, value

    @gui(use_cache=cached)
    def reader(value: dict):
        shown.append(value['count'])

    @gui
    def root():
        editor(model, name='editor', os_window=True)
        reader(model, name='reader', os_window=True)

    desk(root).frame()
    desk.frame()
    desk.pump(), desk.frame()
    assert desk.pump() == [] and shown[-1] == 0                # at rest: no window asks
    ran = len(shown)
    desk.press(desk.opened[0])
    desk.frame()
    assert 'reader' in desk.pump() and shown[ran:] == [1]      # (the editor asks for its own confirmation)
    desk.frame()
    assert 'reader' not in desk.pump() and len(shown) == ran + 1

@pytest.mark.parametrize('cached', [True, False])
def test_an_edit_in_place_made_inline_reaches_the_window(desk, cached):
    """The other way round, and from a window whose root is immediate."""
    model = {'count': 0}
    shown = {}

    @gui
    def inline(value: dict, view_events=None):
        if 'plus' in view_events:
            value['count'] += 1
            return True, value
        shown['inline'] = value['count']

    @gui(use_cache=cached)
    def window(value: dict, press=False):
        shown['window'] = value['count']
        if press:
            value['count'] += 1
            return True, value

    @gui
    def root():
        inline(model)
        window(model, os_window=True, press=model.get('press', False))

    desk(root).frame()
    desk.frame()
    opened, = desk.opened
    desk.show(opened)
    cache = desk.window.cache
    cache.send(next(node for node in cache.graph.nodes() if cache.graph.parent(node)), 'plus')
    desk.frame()
    desk.show(opened)
    assert shown['window'] == 1
    if not cached:                                             # an immediate root has no view to run `_propagate`
        model['press'] = True
        cache.invalidate(root)
        desk.frame()
        desk.show(opened)
        model['press'] = False
        desk.frame()
        assert model['count'] == 2 and shown['inline'] == 2


def test_closing_the_window_runs_its_caller_again(desk):
    """`on_close` drops the call: the caller runs again without being woken by hand."""
    shown = {'open': True}
    ran = []

    @gui
    def panel(value=0):
        pass

    @gui
    def root():
        ran.append(shown['open'])
        if shown['open']:
            panel(os_window=True, on_close=lambda surface: shown.update(open=False))

    desk(root).frame()
    desk.frame()
    window, = desk.opened
    assert window.on_close(window) is None and ran == [True]
    desk.frame()
    assert ran == [True, False]
    desk.frame()
    assert window.closed and ran == [True, False]


def test_the_name_of_the_call_reaches_the_view(desk):
    seen = []

    @gui
    def panel(value=0, name=''):
        seen.append(name)

    @gui
    def root():
        panel(name='inline')
        panel(name='window', os_window=True)

    desk(root).frame()
    desk.frame()
    desk.show(desk.opened[0])
    assert seen == ['inline', 'window'] and desk.opened[0].title == 'window'


def test_passed_nothing_the_caller_reads_the_resolved_value(desk):
    """`counter()` inline returns (False, 8), then (True, 9) and (False, 9): so does its window."""
    results = []

    @gui
    def counter(count: int = 8, view_events=None):
        return 'plus' in view_events, count + int('plus' in view_events)

    @gui
    def root():
        results.append(counter(os_window=True))

    desk(root).frame()
    desk.frame()
    assert results[-1] == (False, None)                        # no window has drawn yet
    window, = desk.opened
    desk.show(window)
    desk.frame()
    assert results[-1] == (False, 8)
    desk.press(window)
    desk.frame()
    assert results[-1] == (True, 9)
    desk.frame()
    assert results[-1] == (False, 9)
    ran = len(results)
    desk.show(window), desk.frame(), desk.frame()
    assert len(results) == ran                                 # idle: the caller is not run again


@pytest.mark.parametrize('call', [
    lambda field: field('Amount', 42, os_window=True),
    lambda field: field('Amount', value=42, os_window=True),
    lambda field: field(label='Amount', value=42, os_window=True)])
def test_a_parameter_named_value_keeps_what_the_call_gave_it(desk, call):
    seen = []

    @gui
    def field(label, value=0):
        seen.append((label, value))

    @gui
    def root():
        call(field)

    desk(root).frame()
    desk.frame()
    desk.show(desk.opened[0])
    assert seen == [('Amount', 42)]
