"""`meltygui.inspection_gui` (core/input/inspection.py, model/inputs_model.py): a right click on any
`@gui` view shows what its caller passes it, and an edit there is written to the code that
determines it and shows live.

The app is examples/inspect_inputs.py, copied to a folder of the test's own (its writes go to
that copy) with its `@os_window` root made a plain `@gui` root for the hidden test host. The
tests drive the real router frame by frame, and the surface's own menu call (`menus.show(cache, 0)`).
"""
import importlib.util
import sys
from pathlib import Path

import pytest

from editor_host import Host
from meltygui.core.input import context_menu as menus
from meltygui.core.input import inspection
from meltygui.core.rendering.gui_prototype import gui
from meltygui.model.inputs_model import Inputs
from meltygui.rust import draw_any
from meltygui.model.source_file_model import flush
from meltygui.view.common.context_menu_view import draw_context_menu

EXAMPLE = Path(__file__).resolve().parents[1] / 'examples' / 'inspect_inputs.py'
KEYS, LEAD, MONITOR = (60.0, 45.0), (60.0, 100.0), (60.0, 150.0)    # on each channel
BUTTON = (40.0, 200.0)                                              # on `Clear solo`
COUNT = [0]


class App:
    """The example in a folder of its own, under the test host."""

    def __init__(self, folder, text=None):
        COUNT[0] += 1
        self.path = folder / f'inspected_{COUNT[0]}.py'
        source = (text or EXAMPLE.read_text()).replace('@os_window(width=520, height=380)', '@gui')
        self.path.write_text(source)
        name = self.path.stem
        spec = importlib.util.spec_from_file_location(name, self.path)
        self.module = sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)
        self.host = None
        self.host = Host(self.root)
        self.host.frame()

    def root(self):
        self.module.mixer()
        if self.host is not None and self.host.cache.imgui_input.menu is not None:
            menus.show(self.host.cache, 0)          # what the surface does (gui_window_prototype.py)

    def nodes(self, view):
        body = view.__gui_definition__[0]
        return [node for node, record in self.host.cache.records.items() if record[2] is body]

    def inputs(self, view, at=0):
        return Inputs(self.host.cache, self.nodes(view)[at])

    def passed(self, view, at=0):
        """What the view was last called with: (value, arguments)."""
        return self.host.cache.invocations[self.nodes(view)[at]]

    def text(self):
        flush()
        return self.path.read_text()

    def right_click(self, at, drag=(0.0, 0.0)):
        host = self.host
        host.frame(at)
        host.io.mouse_down[1] = True
        host.frame(at)
        end = (at[0] + drag[0], at[1] + drag[1])
        host.frame(end)
        host.io.mouse_down[1] = False
        host.frame(end)
        host.frame(end)

    def menu(self):
        return self.host.cache.imgui_input.menu

    def labels(self):
        return [list(options) for _, options in self.menu().sections]


@pytest.fixture
def app(tmp_path):
    made = App(tmp_path)
    yield made
    made.host.close()
    inspection.inspection_gui(None)


def test_a_right_click_shows_the_options_and_the_inputs_beside_them(app):
    app.right_click(KEYS)
    menu = app.menu()
    assert menu is not None and menu.node == 0                       # the surface's, not the channel's
    assert app.labels() == [['Solo'], ['Listen to all'], ['channel', 'channels']]
    shown = app.nodes(draw_context_menu)
    pane = app.nodes(app.module.draw_inspection_popover_fintents)
    assert len(shown) == 1 and len(pane) == 1
    assert app.host.cache.graph.parent(shown[0]) == 0
    assert app.host.cache.graph.parent(pane[0]) == shown[0]          # the pane is the menu's popup
    inputs = app.passed(app.module.draw_inspection_popover_fintents)[0]
    assert dict(inputs) == {'input_value': 'Keys', 'level=Mix.gain': 36.0, 'accent=Mix.accent': (0.12, 0.66, 0.52)}
    # The pane stands right of the menu, at its top.
    left, top, width, _ = app.host.cache.graph.rect(shown[0])
    assert app.host.cache.graph.rect(pane[0])[:2] == (width, 0.0)


def test_a_field_is_written_to_its_class_and_every_view_that_reads_it_follows(app):
    mix = app.module.Mix
    keys = app.inputs(app.module.channel, 0)
    keys['level'] = 40.0
    assert mix.gain == 40.0 and mix.monitor == 36.0
    assert 'gain = 40.0' in app.text() and 'monitor = 36.0' in app.text()
    app.host.frame()
    app.host.frame()
    assert app.passed(app.module.channel, 0)[1]['level'] == 40.0
    assert app.passed(app.module.channel, 1)[1]['level'] == 64.0     # Lead: boost(40.0)
    assert app.passed(app.module.channel, 2)[1]['level'] == 36.0     # Monitor is its own field
    assert keys['level'] == 40.0 and keys['level=Mix.gain'] == 40.0


def test_a_derived_value_is_written_by_solving_for_its_field(app):
    mix = app.module.Mix
    lead = app.inputs(app.module.channel, 1)
    assert list(lead) == ['input_value', 'level=boost(Mix.gain)', 'level from', 'accent=Mix.accent']
    assert lead['level'] == 58.0
    sources = lead['level from']
    assert {key: sources[key] for key in sources} == {
        'Mix.gain': 36.0, 'boost 1.5': 1.5, 'boost 4.0': 4.0,
        'rates': {'Mix.gain': 1.5, 'boost 1.5': 36.0, 'boost 4.0': 1.0}}
    lead['level'] = 70.0
    assert mix.gain == 44.0 and lead['level'] == 70.0
    assert 'gain = 44.0' in app.text()
    app.host.frame()
    app.host.frame()
    assert app.passed(app.module.channel, 0)[1]['level'] == 44.0     # Keys shares the gain
    assert app.passed(app.module.channel, 2)[1]['level'] == 36.0


def test_a_helpers_constant_is_a_place_of_its_own(app):
    lead = app.inputs(app.module.channel, 1)
    lead['level from']['boost 1.5'] = 2.0
    assert 'return gain * 2.0 + 4.0' in app.text()
    assert app.module.boost(10.0) == 24.0                            # the running helper is the new code
    app.host.frame()
    app.host.frame()
    assert app.passed(app.module.channel, 1)[1]['level'] == 76.0
    assert lead['level'] == 76.0


def test_an_equal_value_elsewhere_stays_independent(app):
    mix = app.module.Mix
    monitor = app.inputs(app.module.channel, 2)
    assert list(monitor) == ['input_value', 'level=Mix.monitor', 'accent']
    monitor['level'] = 12.5
    assert (mix.gain, mix.monitor) == (36.0, 12.5)
    text = app.text()
    assert 'gain = 36.0' in text and 'monitor = 12.5' in text


def test_a_literal_of_the_call_is_written_where_it_stands_and_the_view_shows_it(app):
    monitor = app.inputs(app.module.channel, 2)
    monitor['accent'] = (0.25, 1.5, -0.125)                          # wide gamut and above white, kept
    monitor['input_value'] = 'Booth'
    text = app.text()
    assert 'channel("Booth", level=Mix.monitor, accent=(0.25, 1.5, -0.125))' in text
    assert 'channel("Keys", level=Mix.gain, accent=Mix.accent)' in text
    assert app.module.Mix.accent == (0.12, 0.66, 0.52)
    app.host.frame()
    app.host.frame()
    value, passed = app.passed(app.module.channel, 2)
    assert value == 'Booth' and passed['accent'] == (0.25, 1.5, -0.125)
    assert app.passed(app.module.channel, 0)[0] == 'Keys'
    # A second inspection reads the code as it is now.
    assert dict(app.inputs(app.module.channel, 2))['input_value'] == 'Booth'


def test_a_shared_tuple_is_written_to_its_field(app):
    keys = app.inputs(app.module.channel, 0)
    keys['accent'] = (0.9, 0.2, 0.1)
    assert app.module.Mix.accent == (0.9, 0.2, 0.1)
    assert 'accent = (0.9, 0.2, 0.1)' in app.text()
    app.host.frame()
    app.host.frame()
    assert app.passed(app.module.channel, 1)[1]['accent'] == (0.9, 0.2, 0.1)
    assert app.passed(app.module.channel, 2)[1]['accent'] == (0.96, 0.5, 0.22)


def test_a_view_without_a_menu_is_inspected_too(app):
    app.right_click(BUTTON)
    assert app.labels()[-1][0] == 'draw_button'
    assert [list(options) for _, options in app.menu().sections][0] == app.labels()[-1]       # nothing but inputs
    button = app.menu().sections[-1][1]['draw_button'].inputs
    assert dict(button) == {'input_value': 'Clear solo', 'width': 150, 'height': 34}
    button['width'] = 190
    assert 'draw_button("Clear solo", width=190, height=34)' in app.text()
    app.host.frame()
    app.host.frame()
    from meltygui.rust import draw_button
    assert app.host.cache.graph.rect(app.nodes(draw_button)[0])[2] == 190.0


def test_an_option_is_still_picked(app):
    app.right_click(LEAD)
    x, y = app.host.cache.position(app.nodes(draw_context_menu)[0])
    app.host.click(x + 10.0, y + 5.0)
    app.host.frame()
    assert app.module.Playback.solo == 'Lead'
    assert app.menu() is None and not app.nodes(app.module.draw_inspection_popover_fintents)


def test_no_view_runs_twice_to_open_pick_or_close(app):
    cache = app.host.cache
    cache.executor.end_frame()
    again = []

    def frame(*arguments, **named):
        app.host.frame(*arguments, **named)
        again.extend(cache.records[node][2].__name__ for node in (cache.executor.end_frame() or ()) if node in cache.records)

    frame(LEAD)
    app.host.io.mouse_down[1] = True
    frame(LEAD)
    app.host.io.mouse_down[1] = False
    frame(LEAD)
    frame(LEAD)
    x, y = cache.position(app.nodes(draw_context_menu)[0])
    frame((x + 10.0, y + 5.0), True)                                 # `Solo`: stock runs the channel twice here
    frame((x + 10.0, y + 5.0), False)
    frame()
    assert app.module.Playback.solo == 'Lead' and again == []


def test_a_right_drag_opens_nothing(app):
    app.right_click(KEYS, drag=(30.0, 0.0))
    assert app.menu() is None and not app.nodes(draw_context_menu)


def test_a_press_outside_closes_both_and_it_opens_again(app):
    app.right_click(KEYS)
    assert app.nodes(app.module.draw_inspection_popover_fintents)
    app.host.click(500.0, 500.0)
    app.host.frame()
    assert app.menu() is None
    assert not app.nodes(draw_context_menu) and not app.nodes(app.module.draw_inspection_popover_fintents)
    app.right_click(MONITOR)
    assert app.nodes(app.module.draw_inspection_popover_fintents)
    assert list(app.passed(app.module.draw_inspection_popover_fintents)[0]) == ['input_value', 'level=Mix.monitor', 'accent']


def test_escape_closes_the_pane_then_the_menu(app):
    import meltygui.core.windowing.window_constants as glfw
    app.right_click(KEYS)
    app.host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
    app.host.frame()
    assert not app.nodes(app.module.draw_inspection_popover_fintents) and app.nodes(draw_context_menu)
    app.host.frame(keys=[(glfw.KEY_ESCAPE, 0)])
    app.host.frame()
    assert app.menu() is None and not app.nodes(draw_context_menu)


def test_a_press_on_another_views_row_shows_that_views_inputs(app):
    app.right_click(KEYS)
    x, y = app.host.cache.position(app.nodes(draw_context_menu)[0])
    _, _, _, height = app.host.cache.graph.rect(app.nodes(draw_context_menu)[0])
    app.host.frame((x + 10.0, y + height - 5.0))                     # the last row: `channels`
    app.host.frame()
    # The pointer passing over the row changes nothing: the way to the pane may cross it.
    assert 'level=Mix.gain' in app.passed(app.module.draw_inspection_popover_fintents)[0]
    app.host.click(x + 10.0, y + height - 5.0)
    app.host.frame()
    assert dict(app.passed(app.module.draw_inspection_popover_fintents)[0]) == {'input_value': 'Channels'}
    # An option's row leaves the pane as it is.
    app.host.frame((x + 10.0, y + 5.0))
    app.host.frame()
    assert dict(app.passed(app.module.draw_inspection_popover_fintents)[0]) == {'input_value': 'Channels'}


def test_nothing_runs_when_idle(app):
    app.host.frame()
    since = app.host.cache.executor.runs
    for _ in range(5):
        app.host.frame()
    assert app.host.cache.executor.runs == since
    app.right_click(KEYS)
    app.host.frame()
    since = app.host.cache.executor.runs
    for _ in range(5):
        app.host.frame()
    assert app.host.cache.executor.runs == since                    # open, and still nothing runs


LOOPS = '''
import meltygui
from meltygui import gui, imgui, save
from meltygui.rust import draw_any

SPACE = 8.0
ROWS = {"a": "Alpha", "b": "Beta"}
RUNS = []


@save
class Playback:
    solo = ""


@gui(width=None, height=None)
def draw_inspection_popover_fintents(input_value: dict):
    return draw_any(input_value, expand=1, width=None, height=None)


meltygui.inspection_gui(draw_inspection_popover_fintents)


def pitch(scale=2.0):
    return SPACE * scale + 20.0


@gui
def row(input_value: str, items: dict = None, width=0.0, height=0.0):
    imgui.text(items[input_value])


@gui(height=200)
def rows(input_value: dict, width=0.0):
    step = pitch()
    for at, key in enumerate(input_value):
        row(key, key=key, items=input_value, left=0.0, top=at * step, width=width - SPACE, height=step)


@gui(width=120, height=30, listen=())
def still(input_value: str):
    RUNS.append(input_value)
    imgui.text(input_value)


@gui(width=80, height=24)
def chip(input_value: str):
    imgui.text(input_value)


@gui(width=160, height=60)
def card(input_value, event=None):
    event.left_mouse_down()                 # asked: a press inside is this popup's
    chip("Chip", left=10.0, top=10.0)


@gui(width=100, height=24)
def opener(input_value, event=None):
    card(None, name='card', popup=event.left_mouse_down(), left=0.0, top=30.0)


@os_window(width=520, height=380)
def mixer():
    rows(ROWS)
    still(Playback.solo, left=300.0, top=300.0)
    opener(None, left=500.0, top=300.0)
'''.replace('@os_window(width=520, height=380)', '@gui')


def test_a_loop_and_a_local_are_followed_as_far_as_the_code_says(tmp_path):
    made = App(tmp_path, LOOPS)
    try:
        module = made.module
        second = made.inputs(module.row, 1)
        assert list(second) == ['input_value=key', 'items=input_value', 'left', 'top=at * step', 'top from',
                                'width=width - SPACE', 'width from', 'height=step', 'height from']
        # The loop's variable is not read: the row shows what the view holds.
        assert second['input_value'] == 'b' and second['top'] == 36.0
        # The dict is the one the module holds, through the parameter of the view around it.
        assert second['items'] is module.ROWS
        # A local is followed to the module's constant, through the helper's default.
        assert dict(second['height from'])['SPACE'] == 8.0
        second['height'] = 40.0
        assert module.SPACE == 10.0 and 'SPACE = 10.0' in made.text()
        made.host.frame()
        made.host.frame()
        assert made.passed(module.row, 1)[1]['top'] == 40.0
        # Its places are editable, and what a unit of one does is not known before it is tried.
        second['top from']['SPACE'] = 8.0
        assert module.SPACE == 8.0 and second['top from']['rates'] == {'SPACE': None, 'pitch 20.0': None}
        made.host.frame()
        made.host.frame()
        # A value the code cannot be read for is written by what the app does: the first step is a
        # nudge, the frames after it measure and correct.
        second['top'] = 99.0
        assert module.SPACE == 8.08
        for _ in range(4):
            made.host.frame()
            second['top']                               # what the pane reads in each of its runs
        assert made.passed(module.row, 1)[1]['top'] == 99.0 and module.SPACE == 39.5
        assert second['top from']['rates'] == {'SPACE': 2.0, 'pitch 20.0': None}
        assert 'SPACE = 39.5' in made.text()
        second['top'] = 60.0                            # the rate is known now: one step
        made.host.frame()
        made.host.frame()
        assert made.passed(module.row, 1)[1]['top'] == 60.0 and module.SPACE == 20.0
    finally:
        made.host.close()
        inspection.inspection_gui(None)


def test_the_clicked_view_does_not_run_to_host_it_and_a_pickled_field_is_set_live(tmp_path):
    made = App(tmp_path, LOOPS)
    try:
        module = made.module
        ran = len(module.RUNS)
        made.right_click((330.0, 320.0))
        assert made.labels() == [['still']] and len(module.RUNS) == ran          # shown, and the view did not run
        inputs = made.passed(module.draw_inspection_popover_fintents)[0]
        assert list(inputs) == ['input_value=Playback.solo', 'left', 'top']
        inputs['input_value'] = 'Lead'
        assert module.Playback.solo == 'Lead'
        assert 'solo = ""' in made.text()               # a pickle's field: the code keeps its default
        made.host.frame()
        made.host.frame()
        assert module.RUNS[-1] == 'Lead'
    finally:
        made.host.close()
        inspection.inspection_gui(None)


def test_a_press_elsewhere_in_the_pane_after_an_edit_keeps_it_open(app):
    cache = app.host.cache
    app.right_click(LEAD)
    field = [node for node, record in cache.records.items() if record[2].__name__ == 'draw_float'][0]
    x, y = cache.position(field)
    app.host.frame((x + 30.0, y + 8.0), True)                        # a drag on the number: it has the keyboard
    app.host.frame((x + 40.0, y + 8.0), True)
    app.host.frame((x + 40.0, y + 8.0), False)
    app.host.frame()
    assert app.module.Mix.gain != 36.0
    chevron = [node for node, record in cache.records.items() if record[2].__name__ == 'branch'][0]
    x, y = cache.position(chevron)
    app.host.click(x + 4.0, y + 8.0)                                 # the chevron of `level from`: no field
    app.host.frame()
    assert app.nodes(app.module.draw_inspection_popover_fintents) and app.menu() is not None
    assert len([node for node, record in cache.records.items() if record[2].__name__ == 'draw_float']) == 4      # the branch opened


def test_a_view_in_a_popup_is_inspected_and_the_popup_stays_open(tmp_path):
    made = App(tmp_path, LOOPS)
    try:
        module = made.module
        made.host.click(520.0, 320.0)                   # the opener: its card is open
        made.host.frame()
        assert made.nodes(module.card)
        x, y = made.host.cache.position(made.nodes(module.chip)[0])
        made.right_click((x + 10.0, y + 10.0))
        assert made.labels() == [['chip', 'card', 'opener']]
        assert made.nodes(module.card) and made.nodes(module.draw_inspection_popover_fintents)
        # A press in the menu keeps the card too, and one outside both closes everything.
        mx, my = made.host.cache.position(made.nodes(draw_context_menu)[0])
        made.host.click(mx + 10.0, my + 5.0)
        made.host.frame()
        assert made.nodes(module.card) and made.menu() is not None
        made.host.click(100.0, 500.0)
        made.host.frame()
        assert not made.nodes(module.card) and made.menu() is None
    finally:
        made.host.close()
        inspection.inspection_gui(None)


def test_the_pane_never_grows_over_the_menu_in_a_small_window(app):
    cache, io = app.host.cache, app.host.io
    size, io.display_size = tuple(io.display_size), (520.0, 352.0)
    try:
        app.host.frame()
        app.right_click(LEAD)
        pane = app.module.draw_inspection_popover_fintents

        def apart():
            menu_x, menu_y = cache.position(app.nodes(draw_context_menu)[0])
            _, _, _, menu_tall = cache.graph.rect(app.nodes(draw_context_menu)[0])
            x, y = cache.position(app.nodes(pane)[0])
            _, _, wide, tall = cache.graph.rect(app.nodes(pane)[0])
            assert y >= menu_y + menu_tall and x >= 0.0 and x + wide <= 520.0, (x, y, wide, tall, menu_y, menu_tall)
            return y + tall

        assert apart() <= 352.0                                      # no room beside the menu: below it
        for name in ('level from', 'rates'):                         # every branch opened: more rows than fit below
            for _ in range(2):
                chevron = [node for node, record in cache.records.items() if record[2].__name__ == 'branch']
                closed = [node for node in chevron if not cache.invocations[node][0]]
                if closed:
                    x, y = cache.position(closed[0])
                    app.host.click(x + 4.0, y + 8.0)
                    app.host.frame()
                    app.host.frame()
        assert len([node for node, record in cache.records.items() if record[2].__name__ == 'branch']) == 2
        # Grown downwards, past the surface here (a real window grows with it), and not over the menu.
        assert apart() > 352.0 and app.menu() is not None
        # Declared again (an edit runs every view) while taller than its room: still below the menu,
        # where the surface used to move it up over the menu's rows.
        app.passed(pane)[0]['level'] = 61.0
        for _ in range(3):
            app.host.frame()
            apart()
        assert app.menu() is not None and app.module.Mix.gain == 38.0
    finally:
        io.display_size = size


def test_a_long_key_is_cut_to_the_panes_column_in_a_narrow_window(app):
    import meltygui_imgui as imgui
    from meltygui.view.common.dict_view import ARROW, SPLIT
    from meltygui.view.common.value_view import PAD
    cache, io = app.host.cache, app.host.io
    size, io.display_size = tuple(io.display_size), (300.0, 352.0)
    try:
        app.host.frame()
        app.right_click(LEAD)
        inputs = app.passed(app.module.draw_inspection_popover_fintents)[0]
        keys = list(inputs)
        assert keys[0] == 'input_value' and keys[1].startswith('level=boost(') and keys[1].endswith(inspection.CUT)
        room = 300.0 * SPLIT - ARROW - 2.0 * PAD
        assert all(imgui.core._box_text(key).x <= room for key in keys)
        assert inputs['level'] == 58.0 and inputs[keys[1]] == 58.0      # the name still reads it
        assert list(inputs['level from'])[:1] == ['Mix.gain']
        assert set(inputs['level from']['rates']) == set(inputs['level from']) - {'rates'}
        _, _, wide, _ = cache.graph.rect(app.nodes(app.module.draw_inspection_popover_fintents)[0])
        assert wide <= 300.0
    finally:
        io.display_size = size


SHARED = {'name': 'Lead', 'level': 58.0}


@gui(width=None, height=None)
def relay(input_value: dict):
    return draw_any(input_value, expand=1, width=None, height=None)     # the examples' popover: the child's result is its own


@gui
def two_relays(input_value=None):
    relay(SHARED, key='a', left=20.0, top=20.0, width=300.0)
    relay(SHARED, key='b', left=20.0, top=200.0, width=300.0)


def test_a_view_that_returns_its_childs_edit_runs_the_child_once_a_frame():
    """The pane's shape (`return draw_any(input_value)`), without inspection: a drag of a value ran
    `draw_collection` twice in every frame (the red mark). The other view of the dict still follows."""
    SHARED['level'] = 58.0
    host = Host(two_relays)
    try:
        cache = host.cache
        host.frame()
        host.frame()
        cache.executor.end_frame()
        first, second = [node for node, record in cache.records.items() if record[2].__name__ == 'draw_float']
        x, y = cache.position(first)
        host.frame((x + 30.0, y + 8.0))
        host.frame((x + 30.0, y + 8.0), True)
        cache.executor.end_frame()
        again = []
        for step in range(1, 5):
            host.frame((x + 30.0 + step * 6.0, y + 8.0), True)
            again.extend(cache.records[node][2].__name__ for node in (cache.executor.end_frame() or ()))
        host.frame((x + 54.0, y + 8.0), False)
        host.frame()
        host.frame()
        assert SHARED['level'] != 58.0 and again == []
        assert cache.invocations[second][0] == SHARED['level']         # the other pane's field was passed the edit
        runs = cache.executor.runs
        host.frame()
        host.frame()
        assert cache.executor.runs == runs                              # and it is at rest again
    finally:
        host.close()


def test_a_solved_value_reads_back_as_it_was_written(app):
    """The field that was dragged is passed the number it returned: a read that differs by the
    rounding of the solved place is another input for it, and ran it a second time in the frame."""
    lead = app.inputs(app.module.channel, 1)
    lead['level'] = 77.7167
    assert app.module.Mix.gain == 49.1444666667
    assert lead['level'] == 77.7167
    app.module.Mix.gain = 40.0                          # changed elsewhere: the code is what it says again
    assert lead['level'] == 64.0
