"""A live function as its code (model/function_model.py): what `Source(function)` reads, written in
memory. The function's own code and defaults change; its file, its identity and its cells do not."""
import importlib.util
import sys

import pytest

from meltygui.model.function_model import live
from meltygui.model.source_file_model import flush
from meltygui.model.source_model import Source
from meltygui.model.tree_model import Code, EMPTY

TEXT = '''BASE = 4
RAN = []


def counted(function):
    RAN.append(function.__name__)
    return function


class Presets:
    class Glass:
        test = 1

        @staticmethod
        @counted
        def background(parent, delta, gain=1.0, sizes=[1, 2]):
            offset = 0.5
            other = 0.5
            return (parent + delta + offset) * gain + other + BASE + sizes[1]


class Rules:
    margin = lambda parent, delta: 0
    size = lambda parent, gain=2: parent * gain
    first, second = lambda: 4, lambda: 8
    small, large = lambda x=3: x, lambda x=6: x
    low, high = lambda a=1: 0, lambda b=2: 0
    soft, hard = lambda x=1: 0, lambda x=2: 0


def shifted(step):
    return lambda x, *, gain=3: (x + step) * gain


def make(step):
    @counted
    def made(x, scale=2):
        bump = 10
        return x * scale + step + bump
    return made
'''


@pytest.fixture
def code(tmp_path, request):
    """A module imported from a temp folder, with its file as `code.path`."""
    path = tmp_path / 'presets.py'
    path.write_text(TEXT)
    name = f'live_presets_{request.node.name}'
    spec = importlib.util.spec_from_file_location(name, path)
    module = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.path = path
    yield module
    del sys.modules[name]


def test_a_live_function_reads_like_its_source(code):
    background = code.Presets.Glass.background
    rows = live(background)
    assert rows.plain() == Source(background).tree.plain()
    assert list(rows['parameters']) == ['parent', 'delta', 'gain', 'sizes']
    assert (rows['parameters']['gain'], rows['locals']['offset'], rows['locals']['other']) == (1.0, 0.5, 0.5)
    assert live(len) is None and code.RAN == ['background']    # looking ran nothing


def test_lambda_rules_have_their_own_parameters_and_expression(code):
    rules = code.Rules
    margin = rules.margin
    rows = live(margin)
    assert list(rows) == ['parameters', 'expression']
    assert rows['parameters'].plain() == {'parent': EMPTY, 'delta': EMPTY}
    assert rows['expression'] == 0
    rows['expression'] = -5
    assert rules.margin is margin and margin(1, 2) == -5
    assert live(margin)['expression'] == -5 and rules.size(4) == 8
    live(rules.size)['parameters']['gain'] = 7
    assert rules.size(4) == 28 and margin(1, 2) == -5
    assert code.path.read_text() == TEXT and code.RAN == ['background']


def test_lambdas_on_one_line_edit_independently(code):
    first, second = code.Rules.first, code.Rules.second
    assert live(first)['expression'] == 4 and live(second)['expression'] == 8
    live(first)['expression'] = 9
    assert (first(), second()) == (9, 8)
    assert live(code.Rules.large)['parameters']['x'] == 6
    assert live(code.Rules.high)['parameters'].plain() == {'b': 2}
    assert live(code.Rules.hard)['parameters'].plain() == {'x': 2}


def test_lambda_expression_preserves_closure_and_last_working_code(code):
    f, other = code.shifted(2), code.shifted(10)
    cells = f.__closure__
    rows = live(f)
    assert isinstance(rows['expression'], Code)
    rows['parameters']['gain'] = 2
    rows['expression'] = Code('x +')
    assert f(1) == 6
    rows['expression'] = Code('')
    rows.source.settle()
    assert rows['expression'] == '' and f(1) == 6
    rows['expression'] = Code('x + step + gain')
    assert f(1) == 5 and f.__closure__ is cells and other(1) == 33
    assert code.path.read_text() == TEXT


def test_a_local_is_written_into_the_live_function_alone(code):
    glass = code.Presets.Glass
    background, held = glass.background, vars(glass)['background']
    assert background(1, 2) == 10.0
    live(background)['locals']['offset'] = 1.5
    assert background(1, 2) == 11.0                             # `other`, an equal constant, is as it was
    assert glass.background is background and vars(glass)['background'] is held
    assert code.RAN == ['background']                           # no decorator ran again, nor the module
    flush()
    assert code.path.read_text() == TEXT and Source(background).tree['locals']['offset'] == 0.5


def test_a_closure_keeps_its_cells(code):
    made = code.make(3)
    cells, ran = made.__closure__, list(code.RAN)
    live(made)['locals']['bump'] = 20
    assert made(1) == 1 * 2 + 3 + 20 and made.__closure__ is cells and code.RAN == ran


def test_a_default_is_written_into_the_live_function_in_place(code):
    background = code.Presets.Glass.background
    sizes, body = background.__defaults__[1], background.__code__
    rows = live(background)['parameters']
    rows['gain'] = 2.0
    rows['sizes'][1] = 5
    assert background.__defaults__ == (2.0, [1, 5]) and background.__defaults__[1] is sizes
    assert background.__code__ is body and background(1, 2) == 3.5 * 2.0 + 0.5 + 4 + 5
    flush()
    assert code.path.read_text() == TEXT


def test_two_closures_from_the_same_definition_edit_independently(code):
    first, second = code.make(3), code.make(4)
    rows = live(second)
    live(first)['locals']['bump'] = 19
    assert first(1) == 24 and second(1) == 16
    assert rows['locals']['bump'] == 10
    assert live(code.make(5))['locals']['bump'] == 10


def test_a_file_edit_does_not_reset_the_running_function(code):
    background = code.Presets.Glass.background
    live(background)['locals']['offset'] = 1.5
    Source(code).tree['BASE'] = 5
    live(background).tree.source.settle()
    assert live(background)['locals']['offset'] == 1.5
    assert background(1, 2) == 11.0


def test_a_function_with_a_dispatcher_keeps_it(code):
    from meltygui import style
    from meltygui.core.runtime import dispatch

    made = code.make(3)
    with style(inside={made: style()}):
        assert made(1) == 15
    record = dispatch.recorded(made)
    assert record is not None
    live(made)['locals']['bump'] = 21
    assert dispatch.recorded(made) is record and made(1) == 26
