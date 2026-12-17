"""gui_module: a standalone ImGui app's source split into load, draw and terminate."""
import threading

import pytest

from meltygui.core.rendering.gui_module import App, SplitError, gui_module, split
from test_gui_window_prototype import host
from test_gui_imgui_widgets import cache  # noqa: F401 (real ImGui in the shared host context)

# The loop in a thread's target, cleanup in a finally, the main thread joining.
THREADED = '''
import atexit, signal, threading
import glfw, imgui

input_value = "hello"
log = []

def draw():
    global input_value
    log.append(input_value)
    if input_value == "edit":
        input_value = "edited"

def render_loop():
    window = glfw.create_window(1, 1, "x", None, None)
    frames = 0
    try:
        while not glfw.window_should_close(window):
            glfw.poll_events()
            imgui.new_frame()
            frames += 1
            draw()
            glfw.swap_buffers(window)
    finally:
        log.append(("cleanup", frames))

atexit.register(lambda: log.append("atexit"))
thread = threading.Thread(target=render_loop)
thread.start()
signal.signal(signal.SIGINT, lambda *_: None)
thread.join()
log.append("joined")
'''

TOP_LEVEL = '''
import glfw
count = 0
window = glfw.create_window(1, 1, "x", None, None)
while not glfw.window_should_close(window):
    glfw.poll_events()
    count += 1
    if count == 3:
        break
done = count
'''

METHOD = '''
import glfw

class Game:
    ticks = 0
    def run(self):
        while True:
            glfw.poll_events()
            self.ticks += 1

def main():
    global game
    game = Game()
    game.run()

if __name__ == "__main__":
    main()
'''


def started(source, **args):
    """Loaded and run to its first event wait: the next step is its first frame."""
    app = App(split(source))
    app.start(args)
    assert app.error is None and app.loaded
    app.step()
    assert app.error is None
    return app


def test_threaded_app_splits_into_load_draw_and_terminate():
    program = split(THREADED)
    assert program.parameters == ('input_value', 'log', 'thread') and program.first == 'input_value'
    app = started(THREADED, input_value='passed')
    log = app.namespace['log']
    assert log == []                        # load and setup ran, not a frame
    app.step()
    app.namespace['input_value'] = 'again'
    app.step()
    assert log == ['passed', 'again']
    app.close()
    assert log[2:] == [('cleanup', 2), 'joined', 'atexit']
    assert app.namespace is None and not app.frames and not app.loaded


def test_top_level_loop_keeps_module_globals_and_can_end_itself():
    app = started(TOP_LEVEL)
    for _ in range(5):
        app.step()
    assert not app.frames and app.namespace['done'] == 3      # the code after the loop ran


def test_loop_in_a_method_behind_the_main_guard():
    app = started(METHOD)
    app.step()
    app.step()
    assert app.namespace['game'].ticks == 2


def test_values_route_to_module_globals_by_name_and_position(monkeypatch, tmp_path):
    from meltygui.core.runtime.app import _root_body
    path = tmp_path / 'named.py'
    path.write_text('''
import glfw, imgui
label = "a"
size = 1
seen = []
while True:
    glfw.poll_events()
    imgui.new_frame()
    seen.append((label, size))
    if size == 5:
        label = "five"
''')
    window, surface = host(monkeypatch)
    view = gui_module(path, background=False)

    def call(**kwargs):
        return _root_body(view, 'named root', config={'view_kwargs': kwargs})(surface)

    call(size=3)
    call(value='b', size=4)             # the positional value is the first global, label
    assert call(size=5) == (True, 'five')
    app = next(iter(window.cache.bindings.values())).state.app
    assert app.namespace['seen'] == [('a', 3), ('b', 4), ('b', 5)]
    window.close()


def test_hosted_required_state_belongs_to_each_window():
    from meltygui.core.rendering.gui_module import window_frame

    class Cursor:
        index = 0

    def root(cursor: Cursor, history: list, disabled: list = None):
        cursor.index += 1
        history.append(cursor.index)
        return tuple(history), disabled

    first, second = window_frame(root), window_frame(root)
    assert first(None, None, {}) == ((1,), None)
    assert first(None, None, {}) == ((1, 2), None)
    assert second(None, None, {}) == ((1,), None)

def test_meltygui_app_window_function_is_the_frame(monkeypatch, tmp_path):
    from meltygui.core.runtime.app import _root_body
    path = tmp_path / 'melty_app.py'
    path.write_text('''
import meltygui
from meltygui import os_window
text = "own"
seen = []
closed = []

@os_window(name="Demo", app_id="demo", width=900, height=700, on_close=lambda: closed.append(True))
def app(width=None, height=None):
    global text
    seen.append((text, width, height))
    if text == "edit":
        text = "edited"

meltygui.run()
''')
    window, surface = host(monkeypatch)
    view = gui_module(path, background=False)

    def call(value=None):
        result = _root_body(view, 'melty root', config={'view_kwargs': {'value': value}})(surface)
        return result, next(iter(window.cache.bindings.values())).state.app

    _, app = call()
    seen, closed = app.namespace['seen'], app.namespace['closed']
    assert seen == [('own', 400, 250)]              # the window function fills the view
    result, _ = call('edit')
    assert result == (True, 'edited') and seen[-1][0] == 'edit'
    window.close()
    assert closed == [True]


def test_style_colors_set_during_setup_are_not_popped_before_they_were_pushed():
    app = App(split('''
import glfw, imgui
def main():
    imgui.get_style().colors[imgui.COLOR_TEXT] = (1, 1, 1, 1)
    while True:
        glfw.poll_events()
        imgui.new_frame()
main()
'''))
    app.start({})
    app.draw(None, None)        # setup sets a colour, then the first frame: nothing was pushed yet
    assert app.error is None and len(app.colors) == 1


def test_a_hosted_app_is_told_its_colours_are_taken_as_extended_srgb():
    """An app with an HDR scheme of its own (entry-points' key colours) must not encode when hosted: the
    host's imgui says so with WIDE, which the binding itself does not have, and packs what it is handed."""
    import meltygui_imgui

    from meltygui import hdr_color
    app = App(split('''
import glfw, imgui
wide = getattr(imgui, 'WIDE', False)
packed = imgui.get_color_u32_rgba(2.0, -0.2, 0.5, 1.0)
while True:
    glfw.poll_events()
    imgui.new_frame()
'''))
    app.start({})
    app.draw(None, None)
    assert app.error is None and app.namespace['wide'] is True
    assert app.namespace['packed'] == hdr_color.pack_color(2.0, -0.2, 0.5, 1.0)
    assert not hasattr(meltygui_imgui, 'WIDE')


def test_windowing_calls_that_do_nothing_are_compiled_away():
    import dis
    program = split('''
import glfw, imgui
import OpenGL.GL as gl
frames = 0
def main():
    global frames
    window = glfw.create_window(1, 1, "x", None, None)
    glfw.make_context_current(window)
    while not glfw.window_should_close(window):
        glfw.poll_events()
        imgui.new_frame()
        frames += 1
        gl.glClear(gl.GL_COLOR_BUFFER_BIT)
        imgui.render()
        glfw.swap_buffers(window)
    glfw.terminate()
main()
''')
    main = next(const for const in program.code.co_consts if getattr(const, 'co_name', '') == 'main')
    called = {instruction.argval for instruction in dis.get_instructions(main) if instruction.opname == 'LOAD_ATTR'}
    assert called == {'create_window', 'closing'}       # the one call whose answer the app keeps
    app = App(program)
    app.start({})
    assert app.draw(None, None) == 0 and app.draw(None, None) == 0
    assert app.namespace['frames'] == 2 and app.error is None
    namespace = app.namespace
    app.close()
    assert app.namespace is None


def test_a_wait_reached_through_another_name_goes_through_its_shim():
    app = App(split('''
import glfw, imgui
backend = glfw
count = 0
while not backend.window_should_close(None):
    backend.wait_events_timeout(0.25)
    imgui.new_frame()
    count += 1
'''))
    app.start({})
    assert app.draw(None, None) == 0.25 and app.draw(None, None) == 0.25
    assert app.namespace['count'] == 2 and app.wait is None


def test_instances_do_not_share_globals():
    first, second = started(TOP_LEVEL), started(TOP_LEVEL)
    first.step()
    assert (first.namespace['count'], second.namespace['count']) == (1, 0)


def test_other_threads_are_real_threads():
    app = started('''
import threading, glfw
seen = []
worker = threading.Thread(target=lambda: seen.append(threading.current_thread().name), name="worker")
worker.start()
worker.join()
while True:
    glfw.poll_events()
''')
    assert app.namespace['seen'] == ['worker']


def test_render_error_in_module_floats(tmp_path):
    from editor_host import Host

    path = tmp_path / 'broken.py'
    path.write_text('import glfw\nwhile True:\n    glfw.poll_events()\n    1 / 0\n')
    hosted = Host(gui_module(path, background=False), width=240, height=120)
    try:
        error, = hosted.cache.graph.windows()
        message = hosted.cache.invocations[error][0]
        assert 'broken.py' in message and 'ZeroDivisionError' in message
        # Room beside the hosted view keeps the next control underneath it accessible.
        assert hosted.cache.graph.rect(error)[0] >= 240
    finally:
        hosted.close()


def test_errors_are_kept_for_the_view():
    app = App(split('import glfw\nwhile True:\n    glfw.poll_events()\n    1 / 0\n'))
    app.start({})
    app.step()
    app.step()
    assert 'ZeroDivisionError' in app.error and not app.frames


def test_no_event_wait_is_an_error():
    app = App(split('x = 1'))
    app.start({})
    assert 'nothing to draw' in app.error
    with pytest.raises(SplitError, match='plain function or at module level'):
        split('import glfw\npump = lambda: glfw.poll_events()\n')


def test_event_driven_loop_draws_on_refresh_and_asks_for_its_timed_wait():
    app = App(split('''
import glfw, imgui
wake = 1
drawn = []
def woke(*_):
    global wake
    wake = 2
glfw.set_window_refresh_callback(None, woke)
while not glfw.window_should_close(None):
    if wake > 0:
        glfw.poll_events()
    else:
        glfw.wait_events_timeout(0.5)
    if wake <= 0:
        continue
    wake -= 1
    imgui.new_frame()
    drawn.append(wake)
closed = True
'''))
    assert app.program.blocks
    app.start({})
    drawn = app.namespace['drawn']
    assert app.draw(None, None) == 0    # setup drew nothing: refreshed, then a frame; it polls next
    assert drawn == [1]
    assert app.draw(None, None) == 0.5  # its own next frame; then it waits
    assert drawn == [1, 0]
    assert app.draw(None, None) == 0    # idle: nothing to draw, so it is refreshed and draws
    assert drawn == [1, 0, 1]
    namespace = app.namespace
    app.close()
    assert not app.frames and app.namespace is None


def test_view_overrides_returns_and_terminates(monkeypatch, tmp_path):
    from meltygui.core.runtime.app import _root_body
    path = tmp_path / 'threaded.py'
    path.write_text(THREADED)
    window, surface = host(monkeypatch)
    view = gui_module(path, background=False)
    logs = []

    def call(value=None):
        config = {'view_kwargs': {'value': value}}
        result = _root_body(view, 'module root', config=config)(surface)
        app = next(iter(window.cache.bindings.values())).state.app
        logs.append(app.namespace['log'])
        return result

    assert call('passed') in (None, (False, 'passed'))
    assert call('edit') == (True, 'edited')
    assert logs[-1] == ['passed', 'edit']
    window.close()
    assert logs[-1][2:] == [('cleanup', 2), 'joined', 'atexit']


def test_foreground_drawing_is_the_views_top_layer(monkeypatch, tmp_path):
    """An app's foreground draw list is drawn in its view, after its child windows, not on the host's."""
    import meltygui_imgui as imgui
    from types import SimpleNamespace
    from meltygui.core.runtime.app import _root_body
    path = tmp_path / 'foreground.py'
    path.write_text('''
import glfw, imgui
same = []
while True:
    glfw.poll_events()
    imgui.new_frame()
    imgui.begin_child("list", 50, 50)
    imgui.end_child()
    top = imgui.get_foreground_draw_list()
    top.add_rect_filled(10, 20, 30, 40, 0xffffffff)
    same.append(top is imgui.get_overlay_draw_list())
''')
    log = []

    class Draw:
        def __getattr__(self, name):
            return lambda *args, **kwargs: log.append((name, *args))

    fakes = {'begin_child': lambda label, *rest: log.append(('begin', label, *rest[:2])),
             'end_child': lambda: log.append(('end',)), 'get_window_draw_list': Draw,
             'get_window_position': lambda: (0, 0), 'get_window_size': lambda: (1, 1),
             'get_io': lambda: SimpleNamespace(fonts=SimpleNamespace(texture_id=0)),
             'get_cursor_pos': lambda: (7, 9), 'set_cursor_pos': lambda at: log.append(('cursor', *at)),
             'get_foreground_draw_list': lambda: pytest.fail('the host window\'s foreground list')}
    for name, fake in fakes.items():
        monkeypatch.setattr(imgui, name, fake)
    window, surface = host(monkeypatch)
    view = gui_module(path, background=False)
    _root_body(view, 'foreground root')(surface)
    app = next(iter(window.cache.bindings.values())).state.app
    assert app.error is None and app.namespace['same'] == [True] and not app.top.calls
    drawn = [entry for entry in log if entry[0] not in ('push_clip_rect', 'push_texture_id')]
    width, height = app.extent()
    assert drawn == [('begin', 'list', 50, 50), ('end',), ('cursor', 0, 0), ('begin', '##foreground', width, height),
                     ('add_rect_filled', 10, 20, 30, 40, 0xffffffff), ('end',), ('cursor', 7, 9)]
    window.close()


def test_an_idle_wake_of_the_app_runs_its_loop_and_not_the_view(monkeypatch, tmp_path):
    """The app's timed wait running out is probed outside the view: only a frame it begins runs the view."""
    from meltygui.core.runtime.app import _root_body
    path = tmp_path / 'idle.py'
    path.write_text('''
import glfw, imgui
wake, work, ticks, drawn = 0, [], [], []
glfw.set_window_refresh_callback(None, lambda *_: globals().update(wake=1))
while not glfw.window_should_close(None):
    if wake > 0:
        glfw.poll_events()
    else:
        glfw.wait_events_timeout(60)
    ticks.append(len(drawn))
    if work:
        wake = work.pop()
    if wake <= 0:
        continue
    wake -= 1
    imgui.new_frame()
    drawn.append(len(ticks))
ticks.append('left')
''')
    assert split(path.read_text()).probes
    assert not split('import glfw, imgui\ndef frame():\n    imgui.new_frame()\nwhile True:\n    glfw.poll_events()\n    frame()\n').probes
    window, surface = host(monkeypatch)
    view = gui_module(path, background=False)
    body = _root_body(view, 'idle root')
    body(surface)
    cache = window.cache
    app = next(iter(cache.bindings.values())).state.app
    names = app.namespace
    assert names['drawn'] == [1] and app.timer is not None      # the host asked for a frame: refreshed, drawn, waiting
    runs = cache.executor.runs

    app.wake()                              # its wait ran out, nothing to do
    body(surface)
    assert names['ticks'] == [0, 1] and names['drawn'] == [1] and cache.executor.runs == runs
    assert not app.held and app.timer is not None

    names['work'].append(1)                 # it ran out again, and now the app draws
    app.wake()
    body(surface)
    assert names['drawn'] == [1, 3] and cache.executor.runs == runs + 1 and not app.held

    names['work'].append(1)                 # held where it begins a frame when the view closes: it leaves its loop
    ticks = names['ticks']
    assert app.probe() and app.held
    window.close()
    assert ticks[-1] == 'left'


def test_popups_and_tooltips_keep_the_views_pointer_and_run_the_view_on(monkeypatch, tmp_path):
    """The capture floats a popup onto the host: the app opens and fills it with the view's own pointer,
    and while one shows the view runs in the next frame."""
    import meltygui_imgui as imgui
    from types import SimpleNamespace
    from meltygui.core.runtime.app import _root_body
    path = tmp_path / 'menu.py'
    path.write_text('''
import glfw, imgui
seen = []
while True:
    glfw.wait_events()
    imgui.new_frame()
    seen.append(('item', tuple(imgui.get_io().mouse_pos)))
    if imgui.begin_popup_context_item('menu'):
        seen.append(('menu', tuple(imgui.get_io().mouse_pos)))
        imgui.end_popup()
    seen.append(('after', tuple(imgui.get_io().mouse_pos)))
    imgui.set_tooltip('tip')
''')
    io, log, dragged = SimpleNamespace(mouse_pos=(5., 7.)), [], [(0., 0.)]
    fakes = {'get_io': lambda: io, 'is_mouse_released': lambda button: True, 'is_item_hovered': lambda flags=0: True,
             'get_mouse_drag_delta': lambda button, threshold: dragged[0],
             'open_popup': lambda label: log.append(('open', label, io.mouse_pos)),
             'begin_popup': lambda label: log.append(('begin', label, io.mouse_pos)) or True,
             'end_popup': lambda: log.append(('end', io.mouse_pos)),
             'set_tooltip': lambda text: log.append(('tip', text, io.mouse_pos))}
    for name, fake in fakes.items():
        monkeypatch.setattr(imgui, name, fake)
    # The shim keeps a real function on its class once looked up: this fake is put there, and taken away after.
    from meltygui.core.rendering.gui_module import Imgui
    monkeypatch.setattr(Imgui, 'end_popup', staticmethod(fakes['end_popup']), raising=False)
    window, surface = host(monkeypatch)
    view = gui_module(path, background=False)
    body = _root_body(view, 'menu root')
    body(surface)
    cache = window.cache
    app = next(iter(cache.bindings.values())).state.app
    runs, seen = cache.executor.runs, app.namespace['seen']
    app.origin = lambda: (60., 100.)
    del log[:], seen[:]
    (node,) = cache.later                   # a popup showed: the view asked to run in the next frame
    cache.wake(node)                        # (this host has no input pass to hand `later` over)
    body(surface)
    assert app.error is None and cache.executor.runs == runs + 1
    assert seen == [('item', (5., 7.)), ('menu', (5., 7.)), ('after', (5., 7.))]
    assert log == [('open', 'menu', (5., 7.)), ('begin', 'menu', (5., 7.)), ('end', (5., 7.)), ('tip', 'tip', (5., 7.))]
    assert io.mouse_pos == (5., 7.)
    # A right release that ended a drag (the host's window resize) is not a click: nothing opens.
    dragged[0] = (50., 30.)
    del log[:]
    cache.wake(node)
    body(surface)
    assert app.error is None and ('open', 'menu', (5., 7.)) not in log
    window.close()


def test_a_hosted_popup_opens_at_the_pointer_and_picks_the_row_under_it(cache, tmp_path):
    """The capture floats a popup a view opens onto the host (meltygui-imgui retained_capture.h, `floats`):
    the app opens and fills it with the view's own pointer, so a view away from the surface's corner
    opens it at the press, and a click picks the row under the pointer."""
    import sys
    import types
    from test_gui_imgui_widgets import click, frame, owned
    sink = sys.modules['gui_module_popup_sink'] = types.SimpleNamespace(picked=[])
    path = tmp_path / 'rows.py'
    path.write_text('''
import glfw, imgui
import gui_module_popup_sink as sink
while True:
    glfw.wait_events()
    imgui.new_frame()
    if imgui.button("open"):
        imgui.open_popup("rows")
    if imgui.begin_popup("rows"):
        for at in range(6):
            if imgui.selectable(f"row {at}")[0]:
                sink.picked.append(at)
        imgui.end_popup()
''')
    func, options = gui_module(path, background=False).__gui_definition__
    hosted = cache.gui(func, **{name: value for name, value in options.items() if name not in ('use_cache', 'live')})

    @cache.gui(width=500, height=300)
    def root():
        hosted(name='rows', left=120, top=90, width=300, height=70)

    try:
        root()
        press = (130, 100)
        click(cache, press)
        frame(cache, press)
        (left, top, right, bottom), = owned()
        assert abs(left - press[0]) < 16 and abs(top - press[1]) < 16     # at the press, not the view's offset away
        last = (left + 10, bottom - 6)
        click(cache, last)
        frame(cache, last)
        assert sink.picked == [5] and owned() == []
    finally:
        del sys.modules['gui_module_popup_sink']


@pytest.mark.parametrize('height', [200, None])
def test_a_hosted_apps_window_is_a_region_where_and_as_large_as_it_asked(cache, tmp_path, height):
    """`imgui.begin` is a region of the view at the place and size the app set for it, not the view's
    capture (which may grow to 8192 px): a list filling the rest of the window ends at the window's
    bottom and scrolls, and a second window sits where the app put it. A window that stays behind
    (WINDOW_NO_BRING_TO_FRONT_ON_FOCUS) is under one the app began before it."""
    import sys
    import types
    from test_gui_imgui_widgets import frame
    sink = sys.modules['gui_module_window_sink'] = types.SimpleNamespace(rows=[], panel=[], tall=[], front=[])
    path = tmp_path / 'windows.py'
    path.write_text('''
import glfw, imgui
import gui_module_window_sink as sink
while True:
    glfw.wait_events()
    imgui.new_frame()
    width, height = imgui.get_io().display_size
    imgui.set_next_window_position(200, 120)
    imgui.set_next_window_size(60, 40)
    imgui.begin("front", False, imgui.WINDOW_NO_DECORATION)
    sink.front.append(imgui.is_window_hovered())
    imgui.end()
    imgui.set_next_window_position(0, 0)
    imgui.set_next_window_size(width, height)
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    imgui.begin("main", False, imgui.WINDOW_NO_DECORATION | imgui.WINDOW_NO_BRING_TO_FRONT_ON_FOCUS)
    imgui.pop_style_var()
    corner = imgui.get_window_position()
    imgui.text("head")
    imgui.begin_child("rows", 0, 0)
    for at in range(100):
        imgui.text(f"row {at}")
    sink.rows.append((imgui.get_window_height(), imgui.get_scroll_max_y(), imgui.get_scroll_y()))
    imgui.end_child()
    imgui.end()
    imgui.set_next_window_position(40, 30)
    imgui.set_next_window_size(100, 50)
    imgui.begin("panel", False, imgui.WINDOW_NO_DECORATION)
    at, size = imgui.get_window_position(), imgui.get_window_size()
    sink.panel.append((at.x - corner.x, at.y - corner.y, size.x, size.y))
    imgui.end()
    imgui.set_next_window_position(150, 100, imgui.ALWAYS, 1, 1)
    imgui.set_next_window_size(60, 0)
    imgui.begin("tall", False, imgui.WINDOW_NO_DECORATION)
    imgui.dummy(10, 33)
    at, size = imgui.get_window_position(), imgui.get_window_size()
    sink.tall.append((at.x - corner.x + size.x, at.y - corner.y + size.y, size.x, size.y))
    imgui.end()
''')
    func, options = gui_module(path, background=False).__gui_definition__
    hosted = cache.gui(func, **{name: value for name, value in options.items() if name not in ('use_cache', 'live')})

    @cache.gui(width=500, height=300)
    def root():
        hosted(name='windows', left=20, top=10, width=300, height=height)

    try:
        root()
        frame(cache, (60, 150))
        tall, reach, at = sink.rows[-1]
        room = height or 290        # a view that wraps has what its parent has below it
        assert room - 30 < tall < room and reach > 1000 and at == 0      # the list ends with the window, and has a range
        frame(cache, (60, 150), wheel=-2)
        frame(cache, (60, 150))
        assert sink.rows[-1][2] > 0                                # the wheel over it scrolls it
        assert sink.panel[-1] == (40, 30, 100, 50)
        right, bottom, wide, tall = sink.tall[-1]
        assert (right, bottom, wide) == (150, 100, 60) and 33 < tall < 60      # pivoted on its corner, as tall as its content
        frame(cache, (240, 150))
        frame(cache, (240, 150))
        assert sink.front[-1]                                      # begun before the window behind it, and over it
    finally:
        del sys.modules['gui_module_window_sink']


def test_a_hosted_renderer_has_the_shader_it_would_have_standalone(cache, tmp_path):
    """An app's renderer may go on from the base class's setup with GL calls of its own (entry-points
    checks the link and reads attribute locations): its program is real, compiled from its own shaders,
    though the host draws the frame."""
    import sys
    import types
    sink = sys.modules['gui_module_shader_sink'] = types.SimpleNamespace(seen=[])
    path = tmp_path / 'shader.py'
    path.write_text('''
import glfw, imgui
from imgui.integrations.glfw import GlfwRenderer
from OpenGL import GL
import gui_module_shader_sink as sink

class Renderer(GlfwRenderer):
    VERTEX_SHADER_SRC = GlfwRenderer.VERTEX_SHADER_SRC.replace('void main()', 'uniform float Mine;\\nvoid main()')

    def __init__(self, window):
        super().__init__(window)
        sink.seen.append((bool(GL.glGetProgramiv(self._shader_handle, GL.GL_LINK_STATUS)),
                          GL.glGetAttribLocation(self._shader_handle, 'Position') >= 0, self._vao_handle > 0,
                          'Mine' in self.VERTEX_SHADER_SRC, self.undefined_hook()))

window = glfw.create_window(1, 1, "x", None, None)
renderer = Renderer(window)
while True:
    glfw.wait_events()
    imgui.new_frame()
    renderer.render(imgui.get_draw_data())
''')
    func, options = gui_module(path, background=False).__gui_definition__
    hosted = cache.gui(func, **{name: value for name, value in options.items() if name not in ('use_cache', 'live')})

    @cache.gui(width=200, height=100)
    def root():
        hosted(name='shader', left=0, top=0, width=100, height=50)

    try:
        root()
        assert sink.seen == [(True, True, True, True, None)]
    finally:
        del sys.modules['gui_module_shader_sink']


def test_a_hosted_apps_modules_are_plain_modules():
    """`imgui.text` in a draw loop must cost what it costs unhosted: only a module of the plain type takes the
    interpreter's fast attribute path (5 ns a read against 44 for a module class with a __getattr__)."""
    import types

    import meltygui_imgui
    app = App(split('''
import glfw, imgui
import meltygui_imgui as binding
from OpenGL import GL
import OpenGL.GL as also
kinds = type(imgui), type(glfw), type(GL), type(also), type(binding)
same = imgui is binding, GL is also
seen = imgui.WIDE, imgui.begin('x'), imgui.COLOR_TEXT, imgui.text, glfw.init(), GL.glClear(0), GL.GL_TEXTURE_2D
kept = 'text' in vars(imgui), 'GL_TEXTURE_2D' in vars(GL)
while True:
    glfw.poll_events()
    imgui.new_frame()
'''))
    app.start({})
    app.draw(None, None)
    space = app.namespace
    assert app.error is None
    assert space['kinds'] == (types.ModuleType,) * 5 and space['same'] == (True, True)
    import OpenGL.GL
    assert space['seen'] == (True, (True, True), meltygui_imgui.COLOR_TEXT, meltygui_imgui.text, True, None,
                             OpenGL.GL.GL_TEXTURE_2D)
    assert space['kept'] == (True, True)        # a name is asked of the shim once, then read from the module's dict


def test_a_hosted_apps_fonts_are_baked_by_the_host_and_its_first_is_its_default(monkeypatch):
    """The app's own atlas is not built: each font it adds is one the host bakes (FontManager.file) and
    `push_font` pushes, and its first font draws what it draws without a push, as ImGui's default does."""
    import meltygui_imgui

    from meltygui.core.melty import Melty

    class Manager:
        def __init__(self):
            self.files, self.asked = [], []

        def file(self, path, size, ranges=None, merges=()):
            self.files.append((path, size, ranges, merges))
            return path, size

        def handle(self, font):
            self.asked.append(font)
            return None if font[0] == 'late.ttf' else f'handle of {font[0]}'

    manager, pushed = Manager(), []
    monkeypatch.setattr(Melty, 'font_mgr', manager)
    monkeypatch.setattr(meltygui_imgui, 'push_font', lambda font: pushed.append(font), raising=False)
    monkeypatch.setattr(meltygui_imgui, 'pop_font', lambda: pushed.append('pop'), raising=False)
    app = App(split('''
import glfw, imgui
fonts = imgui.get_io().fonts
fonts.clear()
latin = imgui.core.GlyphRanges([0x20, 0xFF, 0])
text = fonts.add_font_from_file_ttf('text.ttf', 20, imgui.core.FontConfig(oversample_h=3), latin)
fonts.add_font_from_file_ttf('icons.ttf', 16, imgui.core.FontConfig(merge_mode=True), imgui.core.GlyphRanges([0xF000, 0xF2E0, 0]))
mono = fonts.add_font_from_file_ttf('mono.ttf', 14)
late = fonts.add_font_from_file_ttf('late.ttf', 30)
plain = fonts.add_font_default()
while True:
    glfw.poll_events()
    imgui.new_frame()
    imgui.push_font(mono)
    imgui.pop_font()
    imgui.push_font(late)       # not baked yet: drawn with the font around it
    imgui.pop_font()
    imgui.push_font(plain)
    imgui.pop_font()
'''))
    app.start({})
    app.draw(None, None)        # setup: the fonts are added
    del pushed[:]
    app.draw(None, None)
    assert app.error is None
    assert pushed == ['handle of text.ttf', 'handle of mono.ttf', 'pop', 'pop']
    assert manager.files[0] == ('text.ttf', 20, (0x20, 0xFF, 0), (('icons.ttf', 16, (0xF000, 0xF2E0, 0)),))
    assert ('mono.ttf', 14, None, ()) in manager.files


def test_a_host_object_is_asked_for_once_a_run():
    """`io.mouse_pos` on a hosted app's io: the host's io is fetched once for the run, not at every read."""
    import meltygui.core.rendering.gui_module as hosting
    calls = []

    class Real:
        value = 3

    def real():
        calls.append(1)
        return Real

    guest = hosting.Guest(real)
    assert (guest.value, guest.value, len(calls)) == (3, 3, 1)
    guest.fresh()
    assert (guest.value, len(calls)) == (3, 2)


def test_shared_shim_does_not_bind_cython_functions():
    """Cython 3 functions bind like Python ones without being FunctionType: the second lookup,
    from the class, must give the function and not a method of the shim."""
    import functools
    import types

    from meltygui.core.rendering.gui_module import Shared

    class Binding:      # what a Cython 3 module function looks like to the shim
        def __call__(self, *args):
            return args

        def __get__(self, instance, owner):
            return self if instance is None else functools.partial(self, instance)

    Shim = type('Shim', (Shared,), {})
    shim = Shim(types.SimpleNamespace(__name__='real', place=Binding(), FLAG=3))
    assert shim.place(1) == (1,)
    assert shim.place(1) == (1,)
    assert shim.FLAG == 3 and shim.FLAG == 3


def test_a_hosted_app_imports_from_its_projects_environment(monkeypatch, tmp_path):
    """A package the host lacks is found in the .venv of the app's project, on the first import."""
    import sys
    from meltygui.core.rendering import gui_module as hosting
    site = tmp_path / hosting.SITES[0]
    site.mkdir(parents=True)
    (site / 'only_in_project.py').write_text('value = 7\n')
    elsewhere = tmp_path / 'elsewhere'
    elsewhere.mkdir()
    (elsewhere / 'through_pth.py').write_text('value = 9\n')
    (site / 'editable.pth').write_text(f'{elsewhere}\n')
    monkeypatch.setattr(sys, 'path', list(sys.path))
    app = tmp_path / 'project' / 'app.py'
    app.parent.mkdir()
    (app.parent / 'package_beside').mkdir()
    (app.parent / 'package_beside' / '__init__.py').write_text('value = 11\n')
    (app.parent / 'file_beside.py').write_text('class Named: pass\n')
    scope = {hosting.APP: type('Hosted', (), {'modules': {}, 'program': type('P', (), {
        'beside': {}, 'code': compile('', str(app), 'exec')})()})()}
    try:
        assert hosting.load('only_in_project', scope).value == 7
        assert hosting.load('through_pth', scope).value == 9
        assert hosting.load('package_beside', scope).value == 11
        # A file beside the app is the instance's own, and found by the name its classes carry.
        beside = hosting.load('file_beside', scope)
        assert sys.modules[beside.Named.__module__] is beside
        with pytest.raises(ModuleNotFoundError):
            hosting.load('in_no_environment', scope)
    finally:
        for name in ('only_in_project', 'through_pth', 'package_beside', 'file_beside'):
            sys.modules.pop(name, None)


def loaded(tmp_path, source, name='hosted.py'):
    """An App of `source` run to the end of its module code (it has no frame loop: `error` says so)."""
    from meltygui.core.rendering import gui_module as hosting
    path = tmp_path / name
    path.write_text(source)
    app = App(hosting.program(str(path)))
    app.start({})
    return app


def test_the_main_file_is_a_module_of_its_own_that_reads_as_main(tmp_path):
    import inspect
    import sys
    app = loaded(tmp_path, 'class Setting: pass\nran = __name__ == "__main__"\n')
    namespace = app.namespace
    assert namespace['ran'] is True
    # Its classes are found by their module, with the file they are in: not the host's __main__.
    setting = namespace['Setting']
    assert sys.modules[setting.__module__].__dict__ is namespace
    assert inspect.getsourcefile(setting) == str(tmp_path / 'hosted.py')
    name = setting.__module__
    app.loaded = True
    app.close()
    assert name not in sys.modules


def test_argparse_reads_the_apps_command_line_not_the_hosts(monkeypatch, tmp_path):
    import sys
    monkeypatch.setattr(sys, 'argv', ['host.py', '--host-only', 'file'])
    app = loaded(tmp_path, 'import argparse\nparser = argparse.ArgumentParser()\n'
                           'parser.add_argument("--size", default=3)\nfound = parser.parse_args()\n')
    assert app.namespace['found'].size == 3 and app.namespace['parser'].prog == 'hosted.py'


def test_another_copy_of_the_framework_is_refused(tmp_path):
    app = loaded(tmp_path, 'import melty\n')
    assert 'another copy of the framework' in app.error


def test_style_colours_and_display_size_read_back_as_imgui_vectors():
    from meltygui.core.rendering import gui_module as hosting
    colours = hosting.Colors(lambda: None)
    colours[3] = (0.1, 0.2, 0.3, 0.4)
    assert colours[3].w == 0.4 and tuple(colours[3]) == (0.1, 0.2, 0.3, 0.4)
    io = hosting.Io(lambda: None, _app=type('Sized', (), {'extent': lambda self: (640, 480)})())
    assert io.display_size.x == 640 and io.display_size.y == 480


def test_each_instance_of_a_legacy_root_has_an_identity_of_its_own(monkeypatch):
    """The root's legacy identity is under the hosting view's, so two instances share no draw state."""
    from types import SimpleNamespace
    from meltygui.core.rendering import gui_module as hosting
    monkeypatch.setattr(hosting, '_legacy', {})

    def root(input_value, draw_state):
        pass
    names = []
    for node, unique in (('left', 11), ('right', 12)):
        app = object()
        frame = hosting.legacy_frame(root, app, {'name': 'Editor', 'width': 900})
        frame(None, SimpleNamespace(stack=[node], current=node, uniques={node: unique}), {'width': 400, 'height': 300})
        names.append(hosting._legacy[app][2]['unique_name'])
    assert names == ['Editor 11', 'Editor 12']
