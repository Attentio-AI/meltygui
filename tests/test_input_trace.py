"""`input_trace` (core/styling/input_trace.py): where the arguments of a call come from, and a write
back into the code that determines them. No window: the app is a module written to a temp folder,
`body` stands for a view's body and captures its own stack, and the tape runs in a headless frame."""
import importlib.util
import sys

import pytest

import meltygui_imgui as imgui
from conftest import begin_frame, end_frame
from meltygui.core.styling import input_trace as trace
from meltygui.model.source_file_model import flush, opened

APP = '''import sys


class Mix:
    gain = 36.0
    monitor = 36.0
    accent = (0.12, 0.66, 0.52)
    metrics = {'row': {'space': 8.0}}
    label = "héllo"


LIMIT = 3.0
SEEN = []


def boost(gain):
    return gain * 1.5 + 4.0


def shared():
    return Mix.gain


def scaled(value):
    factor = 2.0
    if value > 100:
        return value
    return value * factor + LIMIT


def body(input_value, level=0.0, accent=None, width=7.5, **rest):
    SEEN.append(sys._getframe())


def row(label, level):
    body(label, level=level)


def direct():
    body("Keys", level=Mix.gain, accent=Mix.accent)


def helper():
    body("Lead", level=boost(Mix.gain), accent=Mix.accent)


def independent():
    sys.intern("a call on an imported module compiles differently inside its module")
    body("Monitor", level=Mix.monitor, accent=(0.96, 0.5, 0.22))


def local():
    gap = shared() * LIMIT
    body("Gap", level=gap)


def handed():
    body("Shared", level=shared())


def nested():
    row("Row", Mix.gain * 2)


def item():
    body(Mix.label, level=Mix.metrics['row']['space'])


def whole():
    body(Mix.metrics, level=Mix.gain)


def deep():
    body("Deep", level=scaled(Mix.gain) - 1.0)


def text():
    body(f"{Mix.label} {LIMIT:.0f}", level=round(Mix.gain))


def spread():
    options = {'level': 5.0}
    body("Spread", **options)
'''


@pytest.fixture
def app(tmp_path):
    path = tmp_path / 'traced_app.py'
    path.write_text(APP)
    name = f'traced_app_{id(path)}'
    spec = importlib.util.spec_from_file_location(name, path)
    module = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    begin_frame()
    imgui.begin('tape')
    yield module
    imgui.end()
    end_frame()
    flush()
    del sys.modules[name]


def call(app, name):
    """The innermost call of the app function `name`: runs it, and reads the stack `body` kept."""
    app.SEEN.clear()
    getattr(app, name)()
    return trace.calls(trace.capture(app.SEEN[-1]))


def text_of(app):
    """The app's file once it holds the text as it is now: an edit is handed to the io thread, which
    `flush` waits for only from when it has it."""
    file = opened(app.__file__)
    for _ in range(10000):
        flush()
        with open(file.path) as disk:
            found = disk.read()
        if found == file.text:
            return found
    raise AssertionError('the file never took the text')


def test_a_field_is_the_class_that_holds_it_and_a_write_is_in_the_code(app):
    found = call(app, 'direct')[0]
    assert found.title == 'body' and list(found.origins) == ['input_value', 'level', 'accent']
    level = found.origins['level']
    assert isinstance(level, trace.Field) and (level.holder, level.key, level.label) == (app.Mix, 'gain', 'Mix.gain')
    assert level.read() == 36.0 and level.code and level.writable()
    assert level.write(40.5)
    assert app.Mix.gain == 40.5 and app.Mix.monitor == 36.0
    assert '    gain = 40.5\n    monitor = 36.0\n' in text_of(app)
    assert found.origins['accent'].read() == (0.12, 0.66, 0.52)
    assert found.origins['accent'].write((0.5, 0.25, 1.0)) and app.Mix.accent == (0.5, 0.25, 1.0)


def test_a_literal_is_written_where_it_stands_and_the_function_runs_the_new_text(app):
    found = call(app, 'independent')[0]
    label, accent = found.origins['input_value'], found.origins['accent']
    assert isinstance(label, trace.Literal) and label.read() == 'Monitor'
    assert isinstance(accent, trace.Literal) and accent.read() == (0.96, 0.5, 0.22)
    assert accent.write((0.1, 0.2, 0.3))
    assert 'body("Monitor", level=Mix.monitor, accent=(0.1, 0.2, 0.3))' in text_of(app)
    again = call(app, 'independent')[0]                         # the swapped code, read from the text as it is
    assert app.SEEN[-1].f_locals['accent'] == (0.1, 0.2, 0.3)
    assert again.origins['accent'].read() == (0.1, 0.2, 0.3)
    assert again.origins['input_value'].write('Booth')
    call(app, 'independent')
    assert app.SEEN[-1].f_locals['input_value'] == 'Booth' and app.SEEN[-1].f_locals['accent'] == (0.1, 0.2, 0.3)
    # A function further down the file still reads its own text after the lines above it changed length.
    assert call(app, 'direct')[0].origins['input_value'].read() == 'Keys'
    assert call(app, 'item')[0].origins['level'].read() == 8.0


def test_a_helper_is_followed_to_its_inputs_and_a_written_result_solves_for_one(app):
    level = call(app, 'helper')[0].origins['level']
    assert isinstance(level, trace.Derived) and level.label == 'boost(Mix.gain)' and level.read() == 58.0
    inputs = level.inputs()
    assert list(inputs) == ['Mix.gain', 'boost *', 'boost +']
    assert inputs['Mix.gain'].holder is app.Mix and isinstance(inputs['boost *'], trace.Literal)
    assert level.rate('Mix.gain') == pytest.approx(1.5) and level.rate('boost +') == pytest.approx(1.0)
    assert level.rate('boost *') == pytest.approx(36.0)
    assert level.lead() == 'Mix.gain'
    assert level.write(61.0)                                    # 61 = gain * 1.5 + 4
    assert app.Mix.gain == pytest.approx(38.0) and app.Mix.monitor == 36.0
    assert '    gain = 38.0\n' in text_of(app)
    # A literal of the helper is an input like any other: written, the helper runs the new text.
    again = call(app, 'helper')[0].origins['level']
    assert again.inputs()['boost +'].write(10.0)
    assert 'return gain * 1.5 + 10.0' in text_of(app) and app.boost(2.0) == 13.0


def test_an_equal_value_elsewhere_is_another_origin(app):
    monitor = call(app, 'independent')[0].origins['level']
    gain = call(app, 'direct')[0].origins['level']
    assert monitor.read() == gain.read() == 36.0 and (monitor.holder, monitor.key) != (gain.holder, gain.key)
    assert monitor.write(12.0) and (app.Mix.gain, app.Mix.monitor) == (36.0, 12.0)


def test_a_local_a_handed_on_value_and_a_caller_argument_are_followed(app):
    gap = call(app, 'local')[0].origins['level']
    assert isinstance(gap, trace.Derived) and gap.read() == 108.0
    assert list(gap.inputs()) == ['Mix.gain', 'LIMIT'] and gap.rate('Mix.gain') == pytest.approx(3.0)
    handed = call(app, 'handed')[0].origins['level']
    assert isinstance(handed, trace.Field) and (handed.holder, handed.key) == (app.Mix, 'gain')
    found = call(app, 'nested')
    assert [item.title for item in found[:2]] == ['body', 'row']
    level = found[0].origins['level']                           # `level=level` in `row`: what `nested` passed
    assert isinstance(level, trace.Derived) and level.label == 'Mix.gain * 2' and level.read() == 72.0
    assert list(level.inputs()) == ['Mix.gain', '*'] and level.write(80.0) and app.Mix.gain == 40.0
    assert found[1].origins['level'].label == 'Mix.gain * 2'


def test_an_item_of_a_dict_in_a_class_is_written_in_that_literal(app):
    found = call(app, 'item')[0]
    space = found.origins['level']
    assert isinstance(space, trace.Field) and space.item and space.read() == 8.0 and space.code
    assert space.write(9.5)
    assert "metrics = {'row': {'space': 9.5}}" in text_of(app) and app.Mix.metrics['row']['space'] == 9.5
    assert found.origins['input_value'].write('wörld') and app.Mix.label == 'wörld'
    assert '    label = "wörld"\n' in text_of(app)


def test_a_dict_an_argument_holds_is_an_inputs_of_its_items(app):
    from meltygui.model import inputs_model
    app.SEEN.clear()
    app.whole()
    shown = inputs_model.of(trace.calls(trace.capture(app.SEEN[-1])))
    assert list(shown)[:2] == ['input_value', 'level']          # (then the calls around it: here the test runner's)
    assert isinstance(shown['input_value'], inputs_model.Inputs) and dict(shown['input_value']['row']) == {'space': 8.0}
    shown['input_value']['row']['space'] = 12.0                 # written where the class spells it, and live
    assert app.Mix.metrics == {'row': {'space': 12.0}} and "metrics = {'row': {'space': 12.0}}" in text_of(app)
    assert shown.where('level') == (app.__file__, 5) and shown['input_value'].where('row')[1] == 8


def test_a_helper_with_a_branch_and_a_local_is_followed_on_the_tape(app):
    level = call(app, 'deep')[0].origins['level']
    assert level.read() == 74.0                                 # 36 * 2 + 3 - 1
    inputs = level.inputs()
    assert set(inputs) == {'Mix.gain', 'scaled factor', 'LIMIT', '-'}
    assert level.rate('Mix.gain') == pytest.approx(2.0) and level.rate('scaled factor') == pytest.approx(36.0)
    assert level.write(84.0) and app.Mix.gain == pytest.approx(41.0)


def test_what_is_not_a_number_lists_what_it_is_written_from(app):
    found = call(app, 'text')[0]
    label, level = found.origins['input_value'], found.origins['level']
    assert label.read() == 'héllo 3' and not label.writable()
    assert list(label.inputs()) == ['Mix.label', 'LIMIT']
    assert level.read() == 36 and list(level.inputs()) == ['Mix.gain'] and not level.writable()      # round() loses the slope
    spread = call(app, 'spread')[0].origins
    assert list(spread) == ['input_value']                      # a mapping passed whole names no parameter
