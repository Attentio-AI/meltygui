"""`inspection_gui` (core/input/inspection.py): a right click on any view shows the arguments of its
call in the context menu, and an edit there is written into the code that determines them.

The app is written to a temp folder and imported from there, so a write lands in a file of the
test's own. It is the shape of examples/inspect_inputs.py: three `channel`s in `channels` (both
with options), a `draw_button` with none, in a root with none. The tests drive the real router
through the GL test host, frame by frame.
"""
import importlib.util
import sys

import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.core.input import context_menu as menus
from meltygui.core.input import inspection
from meltygui.model.inputs_model import Inputs
from meltygui.model.source_file_model import flush, opened
from meltygui.view.common.context_menu_view import GAP, draw_context_menu
from meltygui.view.common.dict_view import draw_collection

APP = '''from meltygui import context_menu, gui, imgui
from meltygui.core.input import context_menu as menus
from meltygui.rust import draw_any, draw_button

PICKS = []
RUNS = []


class Mix:
    gain = 36.0
    monitor = 36.0
    accent = (0.12, 0.66, 0.52)


@gui(width=None, height=None)
def draw_inputs(input_value: dict):
    RUNS.append(('inputs', None))
    return draw_any(input_value, expand=1, width=None, height=None)


def boost(gain):
    return gain * 1.5 + 4.0


@context_menu({"Solo": lambda input_value: PICKS.append(input_value)})
@gui(height=50)
def channel(input_value: str, level: float = 0.0, accent: tuple = (), width=0.0):
    RUNS.append((input_value, level))


@context_menu({"Listen to all": lambda: PICKS.append('all')})
@gui(height=None)
def channels(input_value: str):
    imgui.get_text_line_height()
    channel("Keys", level=Mix.gain, accent=Mix.accent)
    channel("Lead", level=boost(Mix.gain), accent=Mix.accent)
    channel("Monitor", level=Mix.monitor, accent=(0.96, 0.5, 0.22))


@gui(width=160, height=40)
def asker(input_value, event=None):
    if event.right_mouse_clicked():
        PICKS.append('asker')


@gui(width=520, height=380)
def mixer(input_value=None):
    channels("solo")
    draw_button("Clear solo", width=150, height=34)
    asker(None, name='asker', left=300.0, top=300.0)


def root(cache):
    mixer()
    if cache.imgui_input.menu is not None:
        menus.show(cache, 0)            # what the surface does for a menu that is no view's popup
'''


@pytest.fixture
def app(tmp_path):
    path = tmp_path / 'inspected_app.py'
    path.write_text(APP)
    name = f'inspected_app_{id(path)}'
    spec = importlib.util.spec_from_file_location(name, path)
    module = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    yield module
    flush()
    del sys.modules[name]


@pytest.fixture
def host(app, monkeypatch):
    monkeypatch.setattr(menus, 'INSPECT', app.draw_inputs)
    monkeypatch.setattr(menus, 'WATCH', True)
    box = []
    host = Host(lambda: box and app.root(box[0].cache))
    box.append(host)
    host.app = app
    host.frame()
    app.RUNS.clear()
    yield host
    host.close()
    assert not inspection.WATCHED       # nothing is watched once the window is gone


def named(host, view):
    body = view.__gui_definition__[0]
    return [node for node, record in host.cache.records.items() if record[2] is body]


def at(host, node, x=30.0, y=20.0):
    left, top = host.cache.position(node)
    return left + x, top + y


def right_click(host, where, drag=(0.0, 0.0)):
    host.frame(where)
    host.io.mouse_down[1] = True
    host.frame(where)
    end = (where[0] + drag[0], where[1] + drag[1])
    host.frame(end)
    host.io.mouse_down[1] = False
    host.frame(end)
    host.frame(end)
    host.frame(end)


def menu(host):
    found = named(host, draw_context_menu)
    return found[0] if found else None


def inputs(host):
    return host.cache.imgui_input.menu.inspection.shown


def text(host):
    """The app's file once it holds the text as it is now: an edit is handed to the io thread, which
    `flush` waits for only from when it has it."""
    file = opened(host.app.__file__)
    for _ in range(10000):
        flush()
        with open(file.path) as disk:
            found = disk.read()
        if found == file.text:
            return found
    raise AssertionError('the file never took the text')


def test_a_right_click_shows_the_arguments_of_the_call_above_the_options(host):
    lead = named(host, host.app.channel)[1]
    right_click(host, at(host, lead))
    opened = host.cache.imgui_input.menu
    assert host.cache.graph.parent(menu(host)) == lead and opened.node == lead
    assert [list(options) for _, options in opened.sections] == [['Solo'], ['Listen to all']]
    shown = inputs(host)
    assert isinstance(shown, Inputs) and isinstance(shown, dict)
    assert list(shown) == ['input_value', 'level', 'boost(Mix.gain)', 'accent', 'channels()']
    assert (shown['input_value'], shown['level'], shown['accent']) == ('Lead', 58.0, (0.12, 0.66, 0.52))
    assert dict(shown['boost(Mix.gain)']) == {'Mix.gain': 36.0, 'boost *': 1.5, 'boost +': 4.0}
    assert dict(shown['channels()']) == {'input_value': 'solo'}
    # The registered view is the menu's child, drawing that dict; the menu is as high as it and the options.
    view = named(host, host.app.draw_inputs)[0]
    assert host.cache.graph.parent(view) == menu(host) and host.cache.invocations[view][0] is shown
    high = host.cache.graph.rect(view)[3]
    assert high > 0 and host.cache.graph.rect(menu(host))[3] == high + GAP + (opened.height - high - GAP)
    assert opened.height > high + GAP


def test_a_write_lands_in_the_code_and_every_use_follows(host):
    app = host.app
    right_click(host, at(host, named(host, app.channel)[1]))
    shown = inputs(host)
    app.RUNS.clear()
    shown['level'] = 61.0                                       # 61 = gain * 1.5 + 4: the shared field is solved for
    assert app.Mix.gain == 38.0 and app.Mix.monitor == 36.0
    assert '    gain = 38.0\n    monitor = 36.0\n' in text(host)
    host.frame()
    host.frame()
    assert ('Keys', 38.0) in app.RUNS and ('Lead', 61.0) in app.RUNS
    assert all(level == 36.0 for name, level in app.RUNS if name == 'Monitor')
    assert inputs(host) is shown and shown['level'] == 61.0 and shown['boost(Mix.gain)']['Mix.gain'] == 38.0
    # The other channel's own value is another origin: equal at the start, never the same.
    host.frame((-100.0, -100.0), True)
    host.frame((-100.0, -100.0), False)
    right_click(host, at(host, named(host, app.channel)[2]))
    assert inputs(host)['level'] == 36.0
    inputs(host)['level'] = 12.0
    assert (app.Mix.gain, app.Mix.monitor) == (38.0, 12.0)
    accent = inputs(host).origins['accent']
    assert accent.unit.fresh and accent.span.now() is not None
    inputs(host)['accent'] = (0.1, 0.2, 0.3)                    # a literal of the call
    assert 'channel("Monitor", level=Mix.monitor, accent=(0.1, 0.2, 0.3))' in text(host)
    app.RUNS.clear()
    host.frame()
    host.frame()
    assert host.cache.invocations[named(host, app.channel)[2]][1]['accent'] == (0.1, 0.2, 0.3)


def test_a_branch_of_the_inspection_opens_and_an_option_is_still_picked(host):
    app = host.app
    lead = named(host, app.channel)[1]
    right_click(host, at(host, lead))
    rows = named(host, draw_collection)[0]
    left, top = host.cache.position(rows)
    line = host.cache.graph.rect(named(host, app.draw_inputs)[0])[3] / 5
    host.frame((left + 40.0, top + 2.5 * line))                 # over the third row: `boost(Mix.gain)`
    host.click(left + 40.0, top + 2.5 * line)
    host.frame()
    host.frame()
    assert menu(host) is not None
    assert host.cache.graph.rect(named(host, app.draw_inputs)[0])[3] == pytest.approx(8 * line)
    opened = host.cache.imgui_input.menu
    assert host.cache.graph.rect(menu(host))[3] == pytest.approx(opened.height) and opened.height > 8 * line
    # The options are under it: the first one is picked with the clicked view's own argument.
    x, y = host.cache.position(menu(host))
    host.click(x + 10.0, y + 8 * line + GAP + 5.0)
    host.frame()
    assert app.PICKS == ['Lead'] and menu(host) is None and host.cache.imgui_input.menu is None
    assert not inspection.WATCHED


def test_a_view_with_no_options_around_it_has_a_menu_of_the_inspection_alone(host):
    app = host.app
    from meltygui.view.common.button_view import draw_button
    button = named(host, draw_button)[0]
    right_click(host, at(host, button, 20.0, 10.0))
    opened = host.cache.imgui_input.menu
    assert opened is not None and opened.node == 0 and opened.sections == []
    assert host.cache.graph.parent(menu(host)) == 0
    shown = inputs(host)
    assert dict(shown) == {'input_value': 'Clear solo', 'width': 150, 'height': 34}
    assert host.cache.graph.rect(menu(host))[3] == host.cache.graph.rect(named(host, app.draw_inputs)[0])[3]
    shown['width'] = 200                                        # a literal in the root's body: the function runs the new text
    assert 'draw_button("Clear solo", width=200, height=34)' in text(host)
    host.frame()
    host.frame()
    assert host.cache.graph.rect(button)[2] == 200.0
    assert inputs(host) is shown and shown['width'] == 200
    shown['input_value'] = 'Reset'
    host.frame()
    host.frame()
    assert host.cache.invocations[button][0] == 'Reset' and 'draw_button("Reset", width=200, height=34)' in text(host)


def test_a_drag_opens_nothing_and_a_press_outside_or_escape_closes(host):
    app = host.app
    lead = named(host, app.channel)[1]
    right_click(host, at(host, lead), drag=(30.0, 0.0))
    assert menu(host) is None and host.cache.imgui_input.menu is None and not inspection.WATCHED
    right_click(host, at(host, lead))
    assert menu(host) is not None and inspection.WATCHED
    host.click(500.0, 370.0)
    host.frame()
    assert menu(host) is None and host.cache.imgui_input.menu is None and not inspection.WATCHED
    right_click(host, at(host, lead))                           # and it opens again
    assert menu(host) is not None and list(inputs(host))[:2] == ['input_value', 'level']
    host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
    host.frame()
    assert menu(host) is None and host.cache.imgui_input.menu is None and not inspection.WATCHED


def test_nothing_is_watched_and_nothing_runs_while_no_menu_is_open(host):
    app = host.app
    assert not inspection.WATCHED and inspection._state['tool'] is None
    for _ in range(3):
        host.frame((40.0, 20.0))
    app.RUNS.clear()
    for _ in range(3):
        host.frame((40.0, 20.0))
    assert app.RUNS == []
    # A view that uses the right click itself keeps it, and the root, which nobody calls with arguments, shows nothing.
    right_click(host, at(host, named(host, app.asker)[0]))
    assert app.PICKS == ['asker'] and host.cache.imgui_input.menu is None
    right_click(host, (480.0, 250.0))
    assert host.cache.imgui_input.menu is None and menu(host) is None and not inspection.WATCHED


def test_revert_takes_back_what_was_written_through_the_menu(host):
    app = host.app
    start = text(host)
    right_click(host, at(host, named(host, app.channel)[2]))
    opened = host.cache.imgui_input.menu
    assert [list(options) for _, options in opened.sections] == [['Solo'], ['Listen to all']]
    shown = inputs(host)
    for step in (1, 2, 3):                                      # a drag: one place written many times
        shown['accent'] = (0.1 * step, 0.2, 0.3)
        shown['level'] = 36.0 + step
        host.frame()
        host.frame()
    assert app.Mix.monitor == 39.0 and 'accent=(0.3, 0.2, 0.3)' in text(host)
    # (What runs is the text: the literal as it was spelled, without the noise of the float that was written.)
    assert host.cache.invocations[named(host, app.channel)[2]][1]['accent'] == (0.3, 0.2, 0.3)
    # The menu has an option of its own now, under the views': the first value of each place is what it kept.
    assert [list(options) for _, options in opened.sections] == [['Solo'], ['Listen to all'], [inspection.REVERT]]
    assert [before for _, before in opened.inspection.edits] == [(0.96, 0.5, 0.22), 36.0]
    x, y = host.cache.position(menu(host))
    host.click(x + 10.0, y + host.cache.graph.rect(menu(host))[3] - 5.0)
    host.frame()
    host.frame()
    assert menu(host) is None and not inspection.WATCHED
    assert app.Mix.monitor == 36.0 and text(host) == start
    assert host.cache.invocations[named(host, app.channel)[2]][1]['accent'] == (0.96, 0.5, 0.22)


def test_the_menu_paints_its_box_before_it_declares_the_inspection(host, monkeypatch):
    """What a body paints and the views it calls are composed in the order of the body, in the
    shared pass and as per-view rasters alike: a box painted after the registered view was declared
    covers it (the section has its room and is black). With options around the view and with none."""
    from meltygui.view.common import context_menu_view
    from meltygui.view.common.button_view import draw_button
    app = host.app
    paint = context_menu_view.box

    def box(*arguments, **named):
        app.RUNS.append(('box', None))
        return paint(*arguments, **named)

    monkeypatch.setattr(context_menu_view, 'box', box)
    for view, options in ((named(host, app.channel)[1], True), (named(host, draw_button)[0], False)):
        app.RUNS.clear()
        right_click(host, at(host, view, 20.0, 10.0))
        assert bool(host.cache.imgui_input.menu.sections) == options
        marks = [name for name, _ in app.RUNS if name in ('box', 'inputs')]
        assert marks[:2] == ['box', 'inputs']                   # the first run of the menu's body, then never the other way
        assert all(marks[at - 1] == 'box' for at, name in enumerate(marks) if name == 'inputs')
        host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
        host.frame()
        assert menu(host) is None


def fits(host):
    """Whether the open menu is as high as the inspection and the options under it need."""
    from meltygui.view.common.context_menu_view import rows
    opened = host.cache.imgui_input.menu
    below = rows(opened.sections)[1]
    high = host.cache.graph.rect(named(host, host.app.draw_inputs)[0])[3]
    return host.cache.graph.rect(menu(host))[3] == pytest.approx(high + GAP * bool(opened.sections) + below)


def test_the_options_stay_under_the_inspection_when_it_grows_after_an_edit(host):
    """A branch opened by a later press in the menu: nothing else runs the view the menu is a popup of."""
    app = host.app
    right_click(host, at(host, named(host, app.channel)[1]))
    rows = named(host, draw_collection)[0]
    left, top = host.cache.position(rows)
    line = host.cache.graph.rect(named(host, app.draw_inputs)[0])[3] / 5
    host.click(left + 40.0, top + 0.5 * line)                   # a first press inside the menu, on a key
    host.frame()
    inputs(host)['level'] = 61.0                                # an edit: the menu gets its Revert option
    host.frame()
    host.frame()
    assert [list(options) for _, options in host.cache.imgui_input.menu.sections][-1] == [inspection.REVERT]
    assert fits(host)
    host.click(left + 40.0, top + 2.5 * line)                   # `boost(Mix.gain)` opens: three more rows
    host.frame()
    host.frame()
    assert host.cache.graph.rect(named(host, app.draw_inputs)[0])[3] == pytest.approx(8 * line)
    assert fits(host)
    host.click(left + 40.0, top + 2.5 * line)                   # and shut again
    host.frame()
    host.frame()
    assert host.cache.graph.rect(named(host, app.draw_inputs)[0])[3] == pytest.approx(5 * line) and fits(host)


def test_no_body_runs_twice_in_a_frame_while_a_value_is_dragged(host):
    from meltygui.view.common.value_view import draw_float
    app = host.app
    right_click(host, at(host, named(host, app.channel)[1]))
    doubles = host.cache.executor.end_frame
    doubles()
    field = named(host, draw_float)[0]                          # `level`: the one number among the rows
    x, y = host.cache.position(field)
    x, y = x + 20.0, y + 8.0
    twice = []

    def frame(*arguments):
        app.RUNS.clear()
        host.frame(*arguments)
        twice.extend((len(twice), host.cache.records[node][2].__name__, list(app.RUNS)) for node in doubles() or ()
                     if node in host.cache.records)

    frame((x, y))
    frame((x, y), True)
    for step in range(1, 9):
        frame((x + 4.0 * step, y), True)
    frame((x + 32.0, y), False)
    frame((x + 32.0, y))
    frame((x + 32.0, y))
    assert app.Mix.gain != 36.0 and inputs(host)['level'] != 58.0           # the drag wrote, through the helper
    assert twice == []


def test_a_view_that_returns_its_childs_edit_does_not_run_the_child_twice():
    """`return child(value)`: the edit a child made in place is handed on by its caller. Both draw
    the same value, and the child that made the edit is not run again for hearing of it."""
    from meltygui.core.rendering.gui_prototype import gui
    runs, edit = [], [False]

    @gui(width=200, height=40)
    def rows(input_value: dict):
        runs.append('rows')
        if edit[0]:
            edit[0] = False
            input_value['a'] += 1
            return True, input_value
        return False, input_value

    @gui(width=200, height=40)
    def outer(input_value: dict):
        runs.append('outer')
        return rows(input_value)

    data = {'a': 1}
    host = Host(lambda: outer(data, name='outer', left=0.0, top=0.0))
    try:
        host.frame()
        node = [node for node, record in host.cache.records.items() if record[2] is rows.__gui_definition__[0]][0]
        runs.clear()
        edit[0] = True
        host.cache.graph.invalidate_node(node)
        host.frame()
        assert runs == ['rows', 'outer'] and data == {'a': 2}
        runs.clear()
        host.frame()
        assert runs == ['rows']                                 # once more, in the frame after: it shows what its caller knows now
        runs.clear()
        host.frame()
        assert runs == []
    finally:
        host.close()
