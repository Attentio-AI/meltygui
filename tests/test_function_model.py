"""A live function as its code (model/function_model.py): what `Source(function)` reads, written in
memory. The function's own code and defaults change; its file, its identity and its cells do not."""
import importlib.util
import sys

import pytest

from meltygui.model.function_model import live
from meltygui.model.source_file_model import flush
from meltygui.model.source_model import Source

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
