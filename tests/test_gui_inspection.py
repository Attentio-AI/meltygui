"""`meltygui.inspection_gui` (core/input/inspection.py, core/styling/input_trace.py): a right click on a
view shows its inputs in the registered popover, and a write to that dict is a write to the code.

The hidden host supplies the window for a private copy of examples/inspect_inputs.py. Every write
lands in that copy. The tests drive the real router through the GL test host, frame by frame, and write to the
dict the popover is handed, as its `draw_any` does (`Keyed.put`: `inputs[key] = value`).
"""
import importlib.util
import itertools
from pathlib import Path

import pytest

from editor_host import Host
from meltygui.core.styling import input_trace
from meltygui.model.source_file_model import flush
from meltygui.view.common.context_menu_view import draw_context_menu
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.inspection_view import inspection_popup

EXAMPLE = Path(__file__).resolve().parent.parent / 'examples' / 'inspect_inputs_pristine' / 'inspect_inputs.py'
COUNT = itertools.count()


@pytest.fixture
def app(tmp_path):
    path = tmp_path / f'mixer_{next(COUNT)}.py'
    path.write_text(EXAMPLE.read_text().replace('@os_window(width=520, height=380)', '@gui'))
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    import sys
    sys.modules[path.stem] = module
    spec.loader.exec_module(module)
    module.path = path
    module.host = Host(module.mixer, width=520, height=380)
    module.host.frame()
    yield module
    module.host.close()
    input_trace.ACTIVE = None
    from meltygui.core.input import context_menu
    context_menu.INSPECT.clear()
    sys.modules.pop(path.stem, None)


def named(app, view):
    body = view.__gui_definition__[0]
    return [node for node, record in app.host.cache.records.items() if record[2] is body]


def popovers(app):
    """The nodes of the registered view (drawn through the framework's copy of it, which returns nothing)."""
    from meltygui.core.input import context_menu
    body = app.draw_inspection_popover_fintents.__gui_definition__[0]
    return [node for node, record in app.host.cache.records.items() if getattr(record[2], '__wrapped__', None) is body]


def channel(app, label):
    cache = app.host.cache
    return next(node for node in named(app, app.channel) if cache.invocations[node][0] == label)


def inside(app, node, dx=40.0, dy=20.0):
    x, y = app.host.cache.position(node)
    return x + dx, y + dy


def right_click(app, at, drag=(0.0, 0.0)):
    host = app.host
    host.frame(at)
    host.io.mouse_down[1] = True
    host.frame(at)
    end = (at[0] + drag[0], at[1] + drag[1])
    host.frame(end)
    host.io.mouse_down[1] = False
    host.frame(end)
    host.frame(end)


def inspected(app):
    menu = app.host.cache.imgui_input.menu
    return None if menu is None else menu.inspect


def inputs(app):
    return inspected(app).inputs


def settle(app, frames=3):
    for _ in range(frames):
        app.host.frame()


def text(app):
    flush()
    return app.path.read_text()


def level(app, label):
    return app.host.cache.invocations[channel(app, label)][1]['level']


def test_a_helper_argument_shows_the_field_and_the_literals_it_is_computed_from(app):
    right_click(app, inside(app, channel(app, 'Lead')))
    found = inputs(app)
    assert dict(found) == {'input_value': 'Lead', 'level': 58.0, 'Mix.gain': 36.0, 'boost #1': 1.5,
                           'boost #2': 4.0, 'accent = Mix.accent': (0.12, 0.66, 0.52)}
    assert all(type(value) in (str, float, tuple) for value in found.values())
    rates = {origin.label: rate for origin, rate in found.rows['level'].grad.items()}
    assert rates == {'Mix.gain': 1.5, 'boost #1': 36.0, 'boost #2': 1.0}
    # The popover is the clicked view's popup, the menu of the click the popover's.
    cache = app.host.cache
    popup, = named(app, inspection_popup)
    popover, = popovers(app)
    menu, = named(app, draw_context_menu)
    parent = cache.graph.parent
    assert parent(popup) == channel(app, 'Lead') and parent(popover) == popup and parent(menu) == popup
    assert [list(options) for _, options in cache.imgui_input.menu.sections] == [['Solo'], ['Listen to all']]


def test_a_shared_field_is_written_to_its_class_and_both_uses_follow(app):
    right_click(app, inside(app, channel(app, 'Keys')))
    found = inputs(app)
    assert dict(found) == {'input_value': 'Keys', 'level = Mix.gain': 36.0, 'accent = Mix.accent': (0.12, 0.66, 0.52)}
    found['level = Mix.gain'] = 40.0
    assert app.Mix.gain == 40.0 and app.Mix.monitor == 36.0
    source = text(app)
    assert '    gain = 40.0\n    monitor = 36.0\n' in source
    settle(app)
    assert (level(app, 'Keys'), level(app, 'Lead'), level(app, 'Monitor')) == (40.0, 64.0, 36.0)
    assert inputs(app) is found and found['level = Mix.gain'] == 40.0


def test_an_equal_value_of_another_field_is_its_own(app):
    right_click(app, inside(app, channel(app, 'Monitor')))
    found = inputs(app)
    assert dict(found) == {'input_value': 'Monitor', 'level = Mix.monitor': 36.0, 'accent': (0.96, 0.5, 0.22)}
    found['level = Mix.monitor'] = 20.0
    settle(app)
    assert (app.Mix.gain, app.Mix.monitor) == (36.0, 20.0)
    assert (level(app, 'Keys'), level(app, 'Lead'), level(app, 'Monitor')) == (36.0, 58.0, 20.0)
    assert '    gain = 36.0\n    monitor = 20.0\n' in text(app)


def test_a_literal_at_the_call_is_spliced_and_the_caller_runs_the_new_code(app):
    right_click(app, inside(app, channel(app, 'Monitor')))
    found = inputs(app)
    found['accent'] = (0.1, 0.2, 0.3)
    settle(app)
    monitor = channel(app, 'Monitor')
    assert app.host.cache.invocations[monitor][1]['accent'] == (0.1, 0.2, 0.3)
    assert 'channel("Monitor", level=Mix.monitor, accent=(0.1, 0.2, 0.3))' in text(app)
    inputs(app)['input_value'] = 'Mon'
    settle(app)
    assert app.host.cache.invocations[monitor][0] == 'Mon'
    assert 'channel("Mon", level=Mix.monitor, accent=(0.1, 0.2, 0.3))' in text(app)
    assert dict(inputs(app)) == {'input_value': 'Mon', 'level = Mix.monitor': 36.0, 'accent': (0.1, 0.2, 0.3)}
    # The other calls of the same body are as they were.
    assert 'channel("Keys", level=Mix.gain, accent=Mix.accent)' in text(app)


def test_a_derived_value_is_solved_for_its_field(app):
    right_click(app, inside(app, channel(app, 'Lead')))
    inputs(app)['level'] = 70.0
    assert app.Mix.gain == 44.0
    settle(app)
    assert inputs(app)['level'] == 70.0 and inputs(app)['Mix.gain'] == 44.0
    assert (level(app, 'Keys'), level(app, 'Lead')) == (44.0, 70.0)
    # A literal of the helper is a place too: the helper's code is swapped.
    inputs(app)['boost #2'] = 10.0
    settle(app)
    assert level(app, 'Lead') == 76.0 and app.boost(2.0) == 13.0
    assert '    return gain * 1.5 + 10.0\n' in text(app)


def test_a_view_without_a_menu_shows_its_direct_arguments(app):
    cache = app.host.cache
    button, = named(app, draw_button)
    right_click(app, inside(app, button, 20.0, 10.0))
    assert cache.imgui_input.menu.sections == [] and not named(app, draw_context_menu)
    found = inputs(app)
    assert dict(found) == {'input_value': 'Clear solo', 'width': 150, 'height': 34}
    found['width'] = 180
    settle(app)
    assert cache.graph.rect(button)[2] == 180.0
    assert 'draw_button("Clear solo", width=180, height=34)' in text(app)


def test_a_pick_in_the_menu_runs_the_option_and_closes_both(app):
    cache = app.host.cache
    right_click(app, inside(app, channel(app, 'Lead')))
    menu, = named(app, draw_context_menu)
    x, y = cache.position(menu)
    app.host.click(x + 10.0, y + 6.0)
    settle(app)
    assert app.Playback.solo == 'Lead'
    assert cache.imgui_input.menu is None and input_trace.ACTIVE is None
    assert not named(app, draw_context_menu) and not popovers(app)
    app.Playback.solo = ''


def test_a_right_drag_opens_nothing(app):
    right_click(app, inside(app, channel(app, 'Lead')), drag=(30.0, 0.0))
    assert app.host.cache.imgui_input.menu is None and input_trace.ACTIVE is None


class Trap:
    """In place of the recording: a traced body that runs asks it for its cache, and fails."""

    def __getattr__(self, name):
        raise AssertionError('a traced body ran after its inspection closed')


def test_a_press_outside_closes_it_and_every_view_runs_its_own_body_again(app, monkeypatch):
    cache = app.host.cache
    right_click(app, inside(app, channel(app, 'Lead')))
    assert inspected(app).bodies
    app.host.click(500.0, 370.0)
    settle(app)
    assert cache.imgui_input.menu is None and input_trace.ACTIVE is None
    assert not popovers(app)

    monkeypatch.setattr(input_trace, 'ACTIVE', Trap())
    for node in list(cache.records):
        cache.invalidate_id(node)
    settle(app)
    monkeypatch.undo()
    # Open again, on another view: the dict is that view's.
    right_click(app, inside(app, channel(app, 'Keys')))
    assert list(inputs(app)) == ['input_value', 'level = Mix.gain', 'accent = Mix.accent']


def test_an_open_inspection_runs_nothing_when_idle(app):
    cache = app.host.cache
    right_click(app, inside(app, channel(app, 'Lead')))
    settle(app)
    at = inside(app, channel(app, 'Lead'))
    app.host.frame(at)
    before = cache.executor.runs
    for _ in range(5):
        app.host.frame(at)
    assert cache.executor.runs == before


def test_a_press_in_the_popover_closes_the_menu_and_keeps_the_inputs(app):
    cache = app.host.cache
    right_click(app, inside(app, channel(app, 'Lead')))
    popup, = named(app, inspection_popup)
    x, y = cache.position(popup)
    _, _, width, height = cache.graph.rect(popup)
    app.host.click(x + width - 6.0, y + height - 4.0)
    settle(app)
    assert not named(app, draw_context_menu)
    assert named(app, inspection_popup) == [popup] and popovers(app)
    assert inspected(app) is not None and list(inputs(app))[0] == 'input_value'


def test_a_drag_in_the_popover_writes_each_frame_and_runs_no_view_twice(app):
    """The real gesture: the pointer drags the number of the shared field in the popover."""
    cache = app.host.cache
    right_click(app, inside(app, channel(app, 'Lead')))
    field = next(node for node, (value, _) in cache.invocations.items()
                 if value == 36.0 and cache.records[node][2].__name__ == 'draw_float')
    x, y = cache.position(field)
    x, y = x + 30.0, y + 8.0
    app.host.frame((x, y))
    app.host.frame((x, y), True)
    cache.executor.end_frame()         # (the test host ends no frame itself: the executor's frame is a view's "once")
    doubled = []
    for step in range(1, 7):
        app.host.frame((x + step * 6.0, y), True)
        doubled += [cache.records[node][2].__name__ for node in cache.executor.end_frame() or ()]
        assert level(app, 'Lead') == app.Mix.gain * 1.5 + 4.0 and level(app, 'Keys') == app.Mix.gain
    app.host.frame((x + 36.0, y), False)
    settle(app)
    assert doubled == []
    assert app.Mix.gain > 36.0 and app.Mix.monitor == 36.0
    assert inputs(app)['Mix.gain'] == app.Mix.gain and inputs(app)['level'] == level(app, 'Lead')
    assert f'    gain = {app.Mix.gain!r}\n' in text(app)


NESTED = '''
import meltygui
from meltygui import gui, os_window, save
from meltygui.rust import draw_any


@save(to_code=True)
class Look:
    size = 3.0
    metrics = {'row': {'space': 8.0}}


SCALE = 2.0


@gui(width=None, height=None)
def popover(input_value: dict):
    return draw_any(input_value, expand=1, width=None, height=None)


meltygui.inspection_gui(popover)


def area(size):
    return size * size + 1.0


@gui(width=200, height=30)
def leaf(input_value: float, gap=0.0, pad=5):
    pass


@gui(height=None)
def strip(input_value: float, gap=0.0):
    leaf(input_value, gap=gap, name='a')
    draw_any(gap, name='shown', width=120)


@gui(height=None)
def panel(input_value=None):
    strip(area(Look.size), gap=Look.metrics['row']['space'] * SCALE)


@gui
def window():
    panel()
'''


@pytest.fixture
def nested(tmp_path):
    import sys
    path = tmp_path / f'nested_{next(COUNT)}.py'
    path.write_text(NESTED)
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = sys.modules[path.stem] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.path = path
    module.host = Host(module.window, width=400, height=300)
    module.host.frame()
    yield module
    module.host.close()
    input_trace.ACTIVE = None
    from meltygui.core.input import context_menu
    context_menu.INSPECT.clear()
    sys.modules.pop(path.stem, None)


SPACE = "Look.metrics['row']['space']"


def test_a_nested_view_is_traced_through_the_views_around_it(nested):
    app = nested
    cache = app.host.cache
    leaf, = named(app, app.leaf)
    right_click(app, inside(app, leaf, 20.0, 10.0))
    found = inputs(app)
    assert dict(found) == {'input_value': 10.0, 'Look.size': 3.0, 'area #1': 1.0,
                           'gap': 16.0, SPACE: 8.0, 'SCALE': 2.0, 'name': 'a', 'pad': 5}
    assert {origin.label: rate for origin, rate in found.rows['input_value'].grad.items()} == {'Look.size': 6.0, 'area #1': 1.0}
    # An item of a dict of the class, a name of the module, a parameter only the view's state holds.
    found[SPACE] = 10.0
    settle(app)
    assert app.Look.metrics['row']['space'] == 10.0 and cache.invocations[leaf][1]['gap'] == 20.0
    inputs(app)['SCALE'] = 3.0
    settle(app)
    assert app.SCALE == 3.0 and cache.invocations[leaf][1]['gap'] == 30.0
    inputs(app)['pad'] = 9
    settle(app)
    assert cache.states[leaf].pad == 9 and inputs(app)['pad'] == 9
    source = text(app)
    assert "metrics = {'row': {'space': 10.0}}" in source and '\nSCALE = 3.0\n' in source
    assert '    size = 3.0\n' in source and 'pad=5' in source


def test_a_derived_value_of_a_curve_is_pursued_until_it_holds(nested):
    app = nested
    leaf, = named(app, app.leaf)
    right_click(app, inside(app, leaf, 20.0, 10.0))
    inputs(app)['input_value'] = 26.0           # size * size + 1: size 5
    assert app.Look.size != 5.0                 # one step of the rate at 3 overshoots
    settle(app, 12)
    assert abs(app.Look.size - 5.0) < 1e-6 and abs(inputs(app)['input_value'] - 26.0) < 1e-6
    assert not inspected(app).goals


def test_a_view_drawn_by_draw_any_is_traced_through_it(nested):
    app = nested
    cache = app.host.cache
    strip, = named(app, app.strip)
    shown = next(node for node, record in cache.records.items()
                 if record[2].__name__ == 'draw_float' and cache.graph.parent(node) == strip)
    right_click(app, inside(app, shown, 20.0, 6.0))
    found = inputs(app)
    assert list(found)[:3] == ['input_value', SPACE, 'SCALE'] and found['input_value'] == 16.0
    assert found.rows['name'].origin is not None            # the name written at the call: a literal of `strip`
    found[SPACE] = 9.0
    settle(app)
    assert app.Look.metrics['row']['space'] == 9.0 and inputs(app)['input_value'] == 18.0


def test_a_press_on_a_control_without_keys_after_a_field_keeps_the_popover(app):
    """A number is dragged (its field takes the keyboard), then the colour is pressed (it takes none)."""
    cache = app.host.cache
    right_click(app, inside(app, channel(app, 'Monitor')))
    rows = {cache.records[node][2].__name__: node for node in cache.records
            if cache.records[node][2].__name__ in ('draw_float', 'draw_color')}
    x, y = cache.position(rows['draw_float'])
    app.host.frame((x + 30.0, y + 8.0), True)
    app.host.frame((x + 42.0, y + 8.0), True)
    app.host.frame((x + 42.0, y + 8.0), False)
    assert app.Mix.monitor != 36.0 and app.Mix.gain == 36.0
    x, y = cache.position(rows['draw_color'])
    app.host.click(x + 30.0, y + 8.0)
    settle(app)
    assert named(app, inspection_popup) and inspected(app) is not None


def boxes(app):
    """(menu, inputs) rectangles on the surface, as (left, top, right, bottom); the menu's None when there is none."""
    cache = app.host.cache

    def box(node):
        x, y = cache.position(node)
        _, _, width, height = cache.graph.rect(node)
        return x, y, x + width, y + height
    found = named(app, draw_context_menu)
    return (box(found[0]) if found else None), box(named(app, inspection_popup)[0])


@pytest.mark.parametrize('size, label, at', [
    ((520.0, 434.0), 'Lead', (82.0, 114.0)),        # the reported case: the menu covered two keys
    ((520.0, 380.0), 'Lead', (300.0, 112.0)),       # the inputs do not fit right of the click
    ((520.0, 380.0), 'Monitor', (510.0, 165.0)),    # the menu does not fit right of the click either
    ((520.0, 250.0), 'Monitor', (82.0, 150.0)),     # too near the bottom: the column moves up
    ((700.0, 170.0), 'Lead', (40.0, 100.0)),        # too low for a column: side by side
    ((330.0, 504.0), 'Lead', (82.0, 114.0)),        # narrower than the inputs ask for: they take the width there is
])
def test_the_menu_and_the_inputs_never_cover_each_other(app, size, label, at):
    cache = app.host.cache
    app.host.io.display_size = size
    try:
        settle(app)
        x, y = cache.position(channel(app, label))
        right_click(app, (at[0], y + 20.0))
        settle(app)
        menu, popover = boxes(app)
        assert len(inputs(app)) == (6 if label == 'Lead' else 3)
        for left, top, right, bottom in (menu, popover):
            assert left >= 0.0 and top >= 0.0 and right <= size[0] + 0.5 and bottom <= size[1] + 0.5
        apart = menu[2] <= popover[0] or popover[2] <= menu[0] or menu[3] <= popover[1] or popover[3] <= menu[1]
        assert apart, (menu, popover)
    finally:
        app.host.io.display_size = (800.0, 600.0)


def test_place_keeps_the_menu_at_the_click_while_there_is_room():
    from meltygui.core.input.inspection import GAP, place
    assert place((82.0, 114.0), (120.0, 52.0), (460.0, 156.0), (520.0, 434.0)) == ((82.0, 114.0), (60.0, 114.0 + 52.0 + GAP))
    assert place((82.0, 300.0), (120.0, 52.0), (460.0, 156.0), (520.0, 434.0)) == ((82.0, 222.0), (60.0, 222.0 + 52.0 + GAP))
    assert place((40.0, 100.0), (120.0, 52.0), (460.0, 156.0), (700.0, 170.0)) == ((40.0, 100.0), (40.0 + 120.0 + GAP, 14.0))
    assert place((30.0, 40.0), (0.0, 0.0), (300.0, 78.0), (520.0, 380.0)) == ((30.0, 40.0), (30.0, 40.0))
