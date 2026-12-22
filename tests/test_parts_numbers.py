"""examples/parts_numbers.py: two inputs, -2.0 and 2.0, whose results are both 4.0. A result named by
its value is both of them or none, one named by its place is itself, and probing the function says
which input moves it. No window and no GL (`Stage`, tests/test_gui_parts.py)."""
import importlib.util
from pathlib import Path

import meltygui_imgui as imgui
import pytest

from meltygui import part, where
from meltygui.core.rendering.gui_prototype import gui
from test_gui_parts import Stage

spec = importlib.util.spec_from_file_location('parts_numbers', Path(__file__).parents[1] / 'examples/parts_numbers.py')
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)

ROW = 26.0                                              # an input's row in `inputs`
INPUTS = [(10.0, 10.0), (10.0, 10.0 + ROW)]             # on each input
RESULTS = [(400.0, 169.0), (600.0, 169.0)]              # on each ball while its result is 4.0


@pytest.fixture
def stage():
    """A stage in an ImGui frame of its own: `part` measures what `plot` adds to a draw list."""
    stage = Stage()
    imgui.new_frame()
    imgui.begin('draw list', flags=imgui.WINDOW_NO_SAVED_SETTINGS)
    yield stage
    imgui.end()
    imgui.end_frame()
    stage.window.close()


@gui(listen=())
def inputs(input_value: list):
    """Marks its rows as the stock `draw_any(a_list)` does. (That one needs a window's style.)"""
    for at in range(len(input_value)):
        part((input_value, at), 0.0, at * ROW, 300.0, ROW)


@pytest.fixture
def app(stage, monkeypatch):
    """`look(position, down)`: the ties drawn by a frame, as (input, result, slope), None where `ties` did not run."""
    drawn, xs = [], [-2.0, 2.0]
    monkeypatch.setattr(demo, 'tie', lambda draw, a, b, text: drawn.append((a.value[1], b.value[1], text)))

    @gui
    def body(input_value: list):
        inputs(input_value, left=0.0, top=0.0, width=300.0, height=300.0)
        ys = demo.square(input_value)
        demo.plot(ys, left=300.0, top=0.0, width=400.0, height=300.0)
        demo.ties(input_value, results=ys, function=demo.square, left=0.0, top=0.0, width=700.0, height=300.0)

    def look(position=None, down=None):
        drawn.clear()
        runs = stage.cache.executor.runs
        stage.step(position, down)
        return list(drawn) if stage.cache.executor.runs != runs else None

    stage.root = lambda: body(xs, left=0.0, top=0.0, width=700.0, height=300.0)
    stage.step()
    stage.step()
    look.xs, look.edit = xs, lambda at, value: (xs.__setitem__(at, value), stage.cache.invalidate(xs))
    return look


def test_a_result_named_by_its_value_is_both_results_or_none_and_by_its_place_itself(stage):
    xs, found = [-2.0, 2.0], {}

    @gui(listen=())
    def number(input_value: float):
        pass

    @gui
    def results(input_value: list):
        for at, y in enumerate(input_value):
            number(y, key=at, left=at * 100.0, top=0.0, width=50.0, height=20.0)
            part(y, at * 100.0, 20.0, 50.0, 20.0)
            part((input_value, at), at * 100.0, 40.0, 50.0, 20.0)

    @gui
    def reader(input_value: list):
        def lefts(value, within=None):
            return [spot.x for spot in where(value, within)]
        found.update(call=lefts(4.0, number), value=lefts(4.0), places=[lefts((input_value, at)) for at in (0, 1)])

    @gui
    def body(input_value: list):
        ys = demo.square(input_value)
        results(ys, left=0.0, top=0.0, width=300.0, height=100.0)
        reader(ys, left=0.0, top=0.0, width=300.0, height=100.0)

    def show(*values):
        xs[:] = values
        stage.cache.invalidate(xs)
        stage.step()
        stage.step()
        return found['call'], found['value'], found['places']

    stage.root = lambda: body(xs, left=0.0, top=0.0, width=300.0, height=100.0)
    places = [[0.0], [100.0]]
    # A view call given a number is not found by it, a part marked with it is every one of that value.
    assert show(-2.0, 2.0) == ([], [0.0, 100.0], places)        # which of the two is the result of -2?
    assert show(-3.0, 2.0) == ([], [100.0], places)             # the first was edited: 4.0 is the other one now
    assert show(-3.0, 3.0) == ([], [], places)


def test_probe_finds_what_each_input_moves_and_how_fast():
    probe, square = demo.probe, demo.square
    assert probe(square, [-2.0, 2.0]) == {(0, 0): -4.0, (1, 1): 4.0}
    assert probe(square, [2.0, 2.0]) == {(0, 0): 4.0, (1, 1): 4.0}      # equal inputs keep their own results
    assert probe(square, [0.0, 2.0]) == {(0, 0): 0.0, (1, 1): 4.0}      # level at 0, tied all the same
    assert probe(lambda xs: [sum(xs), xs[1]], [-2.0, 2.0]) == {(0, 0): 1.0, (1, 0): 1.0, (1, 1): 1.0}
    assert probe(lambda xs: [7.0], [-2.0, 2.0]) == probe(square, []) == {}
    xs = [-2.0, 2.0]
    probe(lambda values: values.reverse() or values, xs)
    assert xs == [-2.0, 2.0]                                            # a function that edits its list gets a copy


def test_before_any_edit_each_equal_result_names_its_input_and_each_input_its_result(app):
    ties = [[(0, 0, '-4.00')], [(1, 1, '+4.00')]]
    assert [app(position) for position in RESULTS] == ties
    assert [app(position) for position in INPUTS] == ties
    assert app((20.0, 12.0 + ROW)) is None                              # within the same row: nothing runs
    assert app((900.0, 900.0)) == []
    assert app() is None                                                # idle


def test_equal_inputs_keep_their_own_results(app):
    app.edit(0, 2.0)
    app()
    assert [app(position) for position in RESULTS] == [[(0, 0, '+4.00')], [(1, 1, '+4.00')]]


def test_a_drag_through_zero_keeps_its_tie_while_the_result_moves(app):
    assert app(INPUTS[0]) == [(0, 0, '-4.00')]
    app(down=(True,))
    seen = []
    for at, value in enumerate((-1.0, 0.0, 1.0)):
        app.edit(0, value)
        seen += app((300.0 + 150.0 * at, 169.0), (True,))               # over the other view, onto the other ball
    assert seen == [(0, 0, '-2.00'), (0, 0, '+0.00'), (0, 0, '+2.00')]
    assert app(down=()) == [(1, 1, '+4.00')]                            # let go: what is under the pointer
