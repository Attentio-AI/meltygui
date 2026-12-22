"""Links on ordinary apps nobody tailored the code to: each case is one app shape, written as an app would.

A curve's end is told by the rectangle it has to have, worked out from the views' own geometry (`App.end`):
`'gain'` a control of that name, `('values', 'voice', 'gain')` a row of a collection, `('code', 3, '0.5')` a
literal. An end that lies on none of them fails the case."""
import importlib.util
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from editor_host import Host
from meltygui import columns, rows
from meltygui.core.rendering import links
from meltygui.core.rendering.gui_any import draw_any
from meltygui.core.rendering.gui_prototype import gui
from meltygui.editor import syntax
from meltygui.model.comparison_model import Comparison
from meltygui.model.source_model import Source
from meltygui.view.common.dict_view import GAP
from meltygui.view.common.editor_view import draw_editor
from meltygui.view.common.value_view import draw_float

AWAY = -100., -100.
PATIENCE = 2.       # seconds a reading or a worker may take
SAMPLE = Path(__file__).parents[1] / 'examples' / 'gui_editor_sample.py'
RIG = '''class Rig:
    class Voice:
        gain = 0.4
    levels = [0.1, 0.2, 0.3]
    size = (3, 4)


'''


class App(Host):
    """An app's view on a hidden window, and the links its last frame presents."""
    def __init__(self, view, width=900., height=500., **arguments):
        self.curves, self.ribbons = [], []
        super().__init__(view, width=width, height=height, **arguments)

    def look(self, position=AWAY, **arguments):
        self.frame(position, **arguments)
        self.curves, self.ribbons = [], []
        links.present(self.cache, None, (0., 0.))
        return self

    def until(self, wanted):
        """Frames until `wanted(app)`, or PATIENCE ran out: the caller asserts."""
        end = time.monotonic() + PATIENCE
        while not wanted(self.look()) and time.monotonic() < end:
            pass
        return self.look()

    def node(self, name):
        return next(node for node, (_, arguments) in self.cache.invocations.items() if arguments.get('name') == name)

    def rect(self, name):
        node = self.node(name)
        (x, y), (_, _, w, h) = self.cache.graph.origin(node), self.cache.graph.rect(node)
        return x, y, x + w, y + h

    def places(self):
        """Every control and every value in sight, by name and keys -> its rectangle."""
        cache, graph, found = self.cache, self.cache.graph, {}
        for node, (_, arguments) in cache.invocations.items():
            x, y, right, bottom = graph.clip_rect(node)
            parent, name = graph.parent(node), arguments.get('name')
            if right <= x or bottom <= y or name == 'end' or cache.records[node][2].__name__ == 'branch':
                continue
            tree = cache.states[parent].get('tree', None) if parent else None
            if tree is not None:
                (left, top), (_, _, _, h) = graph.origin(parent), graph.rect(node)
                row = (graph.origin(node)[1] - top + cache.states[parent].scroll_offset[1]) // (h + 2. * GAP)
                _, at, index = tree.rows.window(int(row), 1)[0]
                found[cache.invocations[parent][1].get('name'), *at.path, at.keys[index]] = left, y, right, bottom
            elif name and self.editor(node) is None and not (parent and self.editor(parent)):
                found[name] = x, y, right, bottom
        return found

    def drag(self, name, by):
        """Press the control `name`, move `by` to the right and let go."""
        x, y, right, bottom = self.places()[name]
        x, y = (x + right) / 2., (y + bottom) / 2.
        for at, down in (x, False), (x, True), (x + by, True), (x + by, False):
            self.frame((at, y), down)
        self.look()

    def editor(self, node):
        return getattr(self.cache.states[node].get('state', None), 'editor', None)

    def end(self, rect):
        """What the end `rect` of a curve lies on: see the top of this file."""
        for name, place in self.places().items():
            if place == pytest.approx(rect, abs=.01):
                return name
        for node, (_, arguments) in self.cache.invocations.items():
            ed = self.editor(node)
            x, y, right, bottom = self.cache.graph.clip_rect(node)
            if ed is not None and x <= rect[0] < rect[2] <= right and y <= rect[1] < rect[3] <= bottom:
                (line, low), (_, high) = (ed.spot(edge - x, (rect[1] + rect[3]) / 2. - y, ed.pane.scroll_offset[1])
                                          for edge in (rect[0] + .25 * ed.cw, rect[2] - .25 * ed.cw))
                top = y + ed.rows.row(line) * ed.lh - ed.pane.scroll_offset[1]
                assert rect == pytest.approx((x + ed.x(line, low) - ed.scroll_x, max(top, y), x + ed.x(line, high) - ed.scroll_x, top + ed.lh), abs=.01)
                return arguments.get('name'), line, ed.doc.line(line)[low:high]
        raise AssertionError(f'{rect} lies on no control, row or literal')

    def joined(self, color=links.FIELD):
        """[(what, what)] of the curves in `color`, each as it is drawn: from the first to the second."""
        return sorted(((self.end(a), self.end(b)) for a, b, ink in self.curves if ink == color), key=repr)

    def bands(self, *changes):
        """The ribbons of (kind, editor, first, stop, editor, first, stop), in lines."""
        found = []
        for kind, *sides in changes:
            pair = []
            for name, first, stop in (sides[:3], sides[3:]):
                (x, y, right, _), lh = self.rect(name), self.editor(self.node(name)).lh
                pair.append(pytest.approx((x, y + first * lh, right, y + stop * lh), abs=.01))
            found.append((*pair, links.CHANGE[kind]))
        return found


@pytest.fixture
def show(monkeypatch):
    syntax.tools()
    apps = []
    monkeypatch.setattr(links, 'curve', lambda dl, a, b, hot, color=links.FIELD: apps[-1].curves.append((a, b, color)))
    monkeypatch.setattr(links, 'ribbon', lambda dl, a, b, color, hot: apps[-1].ribbons.append((a, b, color)))

    def make(view, **arguments):
        apps.append(App(view, **arguments))
        return apps[-1].look()
    yield make
    for app in apps:
        app.close()


def pairs(*joined):
    return sorted(joined, key=repr)


def side_by_side(*draws):
    """An app of columns, one for each function."""
    @gui
    def app(width=0., height=0.):
        with columns(tuple(str(at) for at in range(len(draws)))) as panes:
            for at, draw in enumerate(draws):
                with panes.cell(str(at)):
                    draw()
    return app


def test_file_on_disk_beside_its_values(show, tmp_path):
    path = tmp_path / 'sample.py'
    path.write_text(RIG + SAMPLE.read_text())
    source, lines = Source(path), path.read_text().split('\n')
    wanted = [('        gain = 0.4', '0.4', 'Rig', 'Voice', 'gain'),
              *(('    levels = [0.1, 0.2, 0.3]', text, 'Rig', 'levels', at) for at, text in enumerate(('0.1', '0.2', '0.3'))),
              ('    size = (3, 4)', '3', 'Rig', 'size', 0), ('    size = (3, 4)', '4', 'Rig', 'size', 1),
              ('SCALE = 1.5', '1.5', 'SCALE'), ('STEPS = 12', '12', 'STEPS'), ('ENABLED = True', 'True', 'ENABLED'),
              ('ACCENT = (0.2, 0.55, 0.9)', '(0.2, 0.55, 0.9)', 'ACCENT'), ("WARM = '#e0703a'", "'#e0703a'", 'WARM'),
              ('    tint = (0.9, 0.45, 0.15)', '(0.9, 0.45, 0.15)', 'Palette', 'tint'),
              ("    name: str = 'sunset'", "'sunset'", 'Palette', 'name'), ('    size: int = 4', '4', 'Palette', 'size'),
              ('def mix(low, high, amount=0.25):', '0.25', 'mix', 'parameters', 'amount'),
              ('def demo(count=4):', '4', 'demo', 'parameters', 'count'),
              ('    mean = total / len(shades)', 'total / len(shades)', 'demo', 'locals', 'mean'),
              ('    ready = mean > 0.5', 'mean > 0.5', 'demo', 'locals', 'ready'),
              ('def table(rows=3, columns=4):', '3', 'table', 'parameters', 'rows'),
              ('def table(rows=3, columns=4):', '4', 'table', 'parameters', 'columns'),
              ("def join(parts, separator=', '):", "', '", 'join', 'parameters', 'separator'),
              # As it is today: a parameter without a default is marked on the character after its name.
              ('def styled(tint):', ')', 'styled', 'parameters', 'tint'),
              ('def mix(low, high, amount=0.25):', ',', 'mix', 'parameters', 'low'),
              ('def mix(low, high, amount=0.25):', ',', 'mix', 'parameters', 'high'),
              ('def area(radius):', ')', 'area', 'parameters', 'radius'),
              ("def join(parts, separator=', '):", ',', 'join', 'parameters', 'parts'),
              ('def broken(path):', ')', 'broken', 'parameters', 'path')]
    host = show(side_by_side(lambda: draw_editor(source, name='code'), lambda: draw_any(source, name='values', expand=3)), height=1700.)
    host.until(lambda host: len(host.curves) >= len(wanted))
    assert host.joined() == pairs(*((('code', lines.index(line), text), ('values', *keys)) for line, text, *keys in wanted))


@pytest.fixture
def knobs(tmp_path):
    path = tmp_path / 'knobs.py'
    path.write_text('MASTER = 0.5\n\n\nclass Knobs:\n    gain = 0.5\n    tint = (0.2, 0.5, 0.9)\n    steps = [1, 2]\n\n'
                    '    class Voice:\n        gain = 0.5\n')
    spec = importlib.util.spec_from_file_location('unseen_knobs', path)
    module = sys.modules['unseen_knobs'] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    yield module.Knobs
    del sys.modules['unseen_knobs']


def test_class_beside_the_editor_of_its_file(show, knobs):
    source = Source(knobs)
    host = show(side_by_side(lambda: draw_editor(source, name='code'), lambda: draw_any(source, name='values', expand=3)))
    host.until(lambda host: len(host.curves) > 4)
    assert host.joined() == pairs((('code', 4, '0.5'), ('values', 'gain')), (('code', 5, '(0.2, 0.5, 0.9)'), ('values', 'tint')),
                                  (('code', 6, '1'), ('values', 'steps', 0)), (('code', 6, '2'), ('values', 'steps', 1)),
                                  (('code', 9, '0.5'), ('values', 'Voice', 'gain')))


CODE = "GAIN = 0.5\nON = True\nNAME = 'melty'\n"


@pytest.mark.parametrize('layout', [columns, rows])
def test_collection_left_of_or_below_its_editor(show, layout):
    source = Source(CODE, 'name.py')

    @gui
    def app(width=0., height=0.):
        with layout(('first', 'second')) as panes:
            with panes.cell('first'):
                draw_any(source, name='values') if layout is columns else draw_editor(source, name='code')
            with panes.cell('second'):
                draw_editor(source, name='code') if layout is columns else draw_any(source, name='values')
    host = show(app).until(lambda host: len(host.curves) > 2)
    # In rows a curve leaves the right edge of the collection's row and runs back to the literal.
    assert host.joined() == pairs((('values', 'GAIN'), ('code', 0, '0.5')), (('values', 'ON'), ('code', 1, 'True')),
                                  (('values', 'NAME'), ('code', 2, "'melty'")))


def test_two_editors_of_one_source_and_its_values(show):
    source = Source('GAIN = 0.5\n', 'name.py')
    host = show(side_by_side(lambda: draw_editor(source, name='one'), lambda: draw_editor(source, name='two'),
                             lambda: draw_any(source, name='values')))
    host.until(lambda host: len(host.curves) > 1)
    assert host.joined() == pairs((('one', 0, '0.5'), ('two', 0, '0.5')), (('two', 0, '0.5'), ('values', 'GAIN')))


def test_three_views_of_one_dict(show):
    mix = {'gain': .5, 'pan': .5, 'voice': {'gain': .5}}
    host = show(side_by_side(*(lambda name=name: draw_any(mix, name=name, expand=2) for name in 'abc')))
    assert host.joined() == pairs(*(((a, *keys), (b, *keys)) for a, b in ('ab', 'bc') for keys in (('gain',), ('pan',), ('voice', 'gain'))))


@dataclass
class Band:
    low: float = 80.
    notes: list = field(default_factory=lambda: [1, 2])


def twins(show, data, *leaves):
    """Two views of `data`: each leaf is joined with itself and nothing else."""
    host = show(side_by_side(lambda: draw_any(data, name='left', expand=9), lambda: draw_any(data, name='right', expand=9)))
    assert host.joined() == pairs(*((('left', *keys), ('right', *keys)) for keys in leaves))


def test_every_container_in_two_views(show):
    twins(show, {'list': [1., 1.], 'pair': (8, 8), 'band': Band(), 'a': {'b': {'c': {'d': 1.}}}},
          ('list', 0), ('list', 1), ('pair', 0), ('pair', 1), ('band', 'low'), ('band', 'notes', 0), ('band', 'notes', 1), ('a', 'b', 'c', 'd'))


@pytest.mark.xfail(strict=True, reason='limit: Python shares one constant tuple, so two keys holding it are one container to `address`')
def test_equal_tuples_under_two_keys(show):
    # Python keeps one object for two equal literals of a function, here for both margins.
    twins(show, {'margin': (8, 4), 'padding': (8, 4)}, *((key, at) for key in ('margin', 'padding') for at in (0, 1)))


def test_keys_that_look_alike(show):
    table = {1: .5, '1': .5, (1, 2): .5, '(1, 2)': .5}

    @gui
    def panel(input_value: dict):
        draw_float(input_value[1], name='int')
        draw_float(input_value['1'], name='str')
        draw_float(input_value[1, 2], name='tuple')
        draw_float(input_value['(1, 2)'], name='text')
    host = show(side_by_side(lambda: panel(table), lambda: draw_any(table, name='values')))
    assert host.joined() == pairs(('int', ('values', 1)), ('str', ('values', '1')), ('tuple', ('values', (1, 2))), ('text', ('values', '(1, 2)')))

    source = Source("TABLE = {1: 0.5, '1': 0.25}\n", 'name.py')
    host = show(side_by_side(lambda: draw_editor(source, name='code'), lambda: draw_any(source, name='values', expand=2)))
    host.until(lambda host: len(host.curves) > 1)
    assert host.joined() == pairs((('code', 0, '0.5'), ('values', 'TABLE', 1)), (('code', 0, '0.25'), ('values', 'TABLE', '1')))


@dataclass
class Knobs:
    gain: float = .5
    pan: float = .5
    levels: list = field(default_factory=lambda: [.5, .5, .5])


@gui
def knobs_panel(input_value: Knobs):
    knobs, levels = input_value, input_value.levels
    moved, knobs.gain = draw_float(knobs.gain, name='gain')
    for at in range(len(levels)):
        edited, levels[at] = draw_float(levels[at], name=f'level {at}')
        moved = moved or edited
    return moved, knobs


def test_attributes_and_items_by_index(show):
    knobs = Knobs()
    host = show(side_by_side(lambda: knobs_panel(knobs), lambda: draw_any(knobs, name='values', expand=2)))
    wanted = pairs(('gain', ('values', 'gain')), *((f'level {at}', ('values', 'levels', at)) for at in range(3)))
    assert host.joined() == wanted
    for name in 'gain', 'level 1':
        host.drag(name, 40.)
    assert knobs.gain != .5 != knobs.levels[1] and knobs.levels[::2] == [.5, .5]
    assert host.joined() == wanted


def knob(label, value):
    return draw_any(value, name=label)


def strip(title, value):
    return knob(title, value)


def test_through_two_helpers_and_draw_any(show):
    mix = {'left': .5, 'right': .5}

    @gui
    def controls(input_value: dict):
        a, input_value['left'] = strip('left', input_value['left'])
        b, input_value['right'] = strip(title='right', value=input_value['right'])
        return a or b, input_value
    host = show(side_by_side(lambda: controls(mix), lambda: draw_any(mix, name='values')))
    assert host.joined() == pairs(('left', ('values', 'left')), ('right', ('values', 'right')))


@gui
def sums(input_value: dict, inputs=False):
    if inputs:
        draw_float(input_value['a'], name='a')
        draw_float(input_value['b'], name='b')
    draw_float(input_value['a'] * input_value['b'], name='product')
    draw_float(input_value['a'] + input_value['b'], name='sum')


def test_computed_values(show):
    data = {'a': 2., 'b': 3.}
    host = show(side_by_side(lambda: sums(data), lambda: draw_any(data, name='values')))
    assert host.joined() == []
    assert host.joined(links.COMPUTED) == pairs(*((name, ('values', key)) for name in ('product', 'sum') for key in 'ab'))


def test_computed_values_below_their_inputs(show):
    # (Whether a computed control joins the control of its input or the row is left open.)
    data = {'a': 2., 'b': 3.}
    host = show(side_by_side(lambda: sums(data, inputs=True), lambda: draw_any(data, name='values')))
    assert host.joined() == pairs(('a', ('values', 'a')), ('b', ('values', 'b')))
    assert not {('product', 'sum'), ('sum', 'product')} & set(host.joined(links.COMPUTED))


def test_view_in_a_child_window(show):
    mix = {'gain': .5}

    @gui
    def inspector(input_value: dict):
        draw_float(input_value['gain'], name='gain')

    @gui
    def app(width=0., height=0.):
        draw_any(mix, name='values', width=300, height=200)
        inspector(mix, name='inspector', melty_window=True, initial=dict(left=500, top=100), width=200, height=100)
    host = show(app).look()
    assert host.joined() == [(('values', 'gain'), 'gain')]
    x, y, right, bottom = host.rect('inspector')
    assert x >= 500. and y >= 100. and x <= host.curves[0][1][0] < host.curves[0][1][2] <= right and y <= host.curves[0][1][1] < bottom


def test_view_that_goes_and_comes_back(show):
    mix = {'gain': .5}

    @gui
    def app(extra: bool, width=0., height=0.):
        with columns(('values', 'copy')) as panes:
            with panes.cell('values'):
                draw_any(mix, name='values')
            with panes.cell('copy'):
                if extra:
                    draw_float(mix['gain'], name='gain')
    host = show(app, extra=True)
    assert host.joined() == [(('values', 'gain'), 'gain')]
    assert host.look(extra=False).look().curves == []
    mix['gain'] = .75
    assert host.look(extra=True).look().joined() == [(('values', 'gain'), 'gain')]


def test_compared_sources_swap_sides(show):
    old, new = Source('a = 1\nb = 2\nc = 3\n', 'old.py'), Source('a = 1\nb = 20\nc = 3\nd = 4\n', 'new.py')
    changes = Comparison(old, new)

    @gui
    def app(swap: bool, width=0., height=0.):
        left, right = (new, old) if swap else (old, new)
        with columns(('left', 'right')) as panes:
            with panes.cell('left'):
                draw_editor(left, name='left')
            with panes.cell('right'):
                draw_editor(right, name='right')
    host = show(app, swap=False).until(lambda host: len(host.ribbons) == 2)
    assert host.ribbons == host.bands(('replace', 'left', 1, 2, 'right', 1, 2), ('insert', 'left', 3, 3, 'right', 3, 4))
    host.look(swap=True).until(lambda host: len(host.ribbons) == 2)
    assert host.ribbons == host.bands(('replace', 'left', 1, 2, 'right', 1, 2), ('insert', 'left', 3, 4, 'right', 3, 3))
    assert changes.changes and host.curves == []


def test_compared_source_in_two_editors(show):
    # As it is today: the ribbon to the last pane runs over the pane between.
    old, new = Source('a = 1\nb = 2\n', 'old.py'), Source('a = 1\nb = 20\n', 'new.py')
    changes = Comparison(old, new)
    host = show(side_by_side(*(lambda name=name, source=source: draw_editor(source, name=name)
                               for name, source in (('old', old), ('new', new), ('again', new)))))
    host.until(lambda host: len(host.ribbons) > 1)
    assert changes.changes and host.ribbons == host.bands(('replace', 'old', 1, 2, 'new', 1, 2), ('replace', 'old', 1, 2, 'again', 1, 2))


@pytest.mark.xfail(strict=True, reason='limit: a call with the same value object is not read again, though its expression now leads elsewhere')
def test_inspector_of_the_selected_item(show):
    tracks = [{'gain': .5}, {'gain': .5}]

    @gui
    def app(selected: int, width=0., height=0.):
        with columns(('inspector', 'tracks')) as panes:
            with panes.cell('inspector'):
                _, tracks[selected]['gain'] = draw_float(tracks[selected]['gain'], name='gain')
            with panes.cell('tracks'):
                draw_any(tracks, name='tracks', expand=2)
    host = show(app, selected=0)
    assert host.joined() == [('gain', ('tracks', 0, 'gain'))]
    assert host.look(selected=1).look().joined() == [('gain', ('tracks', 1, 'gain'))]


@pytest.mark.xfail(strict=True, reason='limit: a call with the same value object is not read again, so the field keeps the old dict')
def test_dict_replaced_by_an_edited_copy(show):
    first = {'gain': .5, 'pan': .25}

    @gui
    def app(mix: dict, width=0., height=0.):
        with columns(('control', 'values')) as panes:
            with panes.cell('control'):
                draw_float(mix['pan'], name='pan')
            with panes.cell('values'):
                draw_any(mix, name='values')
    host = show(app, mix=first)
    assert host.joined() == [('pan', ('values', 'pan'))]
    assert host.look(mix={**first, 'gain': .75}).look().joined() == [('pan', ('values', 'pan'))]


@pytest.mark.xfail(strict=True, reason='limit: only scalars are read at the call; a tuple passed to a view has no place')
def test_control_of_a_colour(show):
    theme = {'accent': (.2, .5, .9), 'warm': (.2, .5, .9)}
    host = show(side_by_side(lambda: draw_any(theme['accent'], name='accent'), lambda: draw_any(theme, name='values')))
    assert host.joined() == [('accent', ('values', 'accent'))]


@pytest.mark.parametrize('key, line, text', [('ON', 1, 'True'), pytest.param('GAIN', 0, '0.5', marks=pytest.mark.xfail(
    strict=True, reason='limit: a Source returns a new float on every read, so the identity check cannot confirm it'))])
def test_control_of_a_value_in_code(show, key, line, text):
    source = Source(CODE, 'name.py')
    source.settle()
    host = show(side_by_side(lambda: draw_editor(source, name='code'), lambda: draw_any(source[key], name='control')))
    assert host.look().joined() == [(('code', line, text), 'control')]


def test_ways_to_read_an_item_that_are_not_followed(show):
    # As it is today: none of these controls has a link, though each shows an item of `mix`.
    mix = {'left gain': .5, 'levels': [.25, .75]}

    @gui
    def controls(input_value: dict):
        side, levels = 'left', input_value['levels']
        for name, value in input_value.items():
            if name != 'levels':
                draw_float(value, name='items')
        for at, value in enumerate(levels):
            draw_float(value, name=f'enumerate {at}')
        draw_float(levels[-1], name='negative')
        draw_float(input_value[f'{side} gain'], name='f-string')
        draw_float(input_value.get('left gain'), name='get')
    host = show(side_by_side(lambda: controls(mix), lambda: draw_any(mix, name='values', expand=2)))
    assert {'items', 'enumerate 0', 'enumerate 1', 'negative', 'f-string', 'get'} < set(host.places()) and host.curves == []
