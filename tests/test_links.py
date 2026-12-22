"""Links (core/styling/links.py): what differs, what a value is a part of, where a part is in the
text (`Tree.find`, `Tree.span`) and what a style says. The tests at the end that take `show` drive
views through a hidden window (reserved desktop), the others need no display."""
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from meltygui import Source, links, style
from meltygui.core.styling import links as engine, relative_style
from meltygui.core.styling.links import AFTER, INSIDE, key_hunks, linked, text_hunks

SAMPLE = Path(__file__).resolve().parents[1] / 'examples' / 'gui_editor_sample.py'


# --- What differs ---------------------------------------------------------------------------------------

@pytest.mark.parametrize('old, new, found', [
    ('abc', 'abc', []),
    ('', '', []),
    ('', 'ab', [('insert', 0, 0, 0, 2)]),
    ('ab', '', [('delete', 0, 2, 0, 0)]),
    ('abc', 'axc', [('replace', 1, 2, 1, 2)]),
    ('abc', 'abxyc', [('insert', 2, 2, 2, 4)]),
    ('abxyc', 'abc', [('delete', 2, 4, 2, 2)]),
    ('abc', 'xby', [('replace', 0, 1, 0, 1), ('replace', 2, 3, 2, 3)]),
    ('bc', 'abcd', [('insert', 0, 0, 0, 1), ('insert', 2, 2, 3, 4)]),
    ('aa', 'a', [('delete', 1, 2, 1, 1)]),         # the common start and end never share a line
])
def test_text_hunks(old, new, found):
    assert text_hunks(list(old), list(new)) == found


def test_text_hunks_rebuild_the_new_text():
    old = SAMPLE.read_text().split('\n')
    new = [line.replace('1.0', '2.0') for line in old if 'elif' not in line] + ['tail']
    made, at = [], 0
    for _, a0, a1, b0, b1 in text_hunks(old, new):
        made += old[at:a0] + new[b0:b1]
        at = a1
    assert made + old[at:] == new


@dataclass
class Knob:
    gain: float = 0.5
    label: str = 'knob'
    steps: list = field(default_factory=list)


@pytest.mark.parametrize('old, new, found', [
    ({'a': 1}, {'a': 1}, []),
    ({}, {}, []),
    ({'a': 1, 'b': {'c': 2, 'd': 3}}, {'a': 1, 'b': {'c': 5, 'd': 3}}, [('replace', ('b', 'c'), ('b', 'c'))]),
    ({'a': 1, 'c': 3}, {'a': 1, 'b': 2, 'c': 3}, [('insert', (AFTER, 'a'), ('b',))]),
    ({'a': 1, 'b': 2, 'c': 3}, {'a': 1, 'c': 3}, [('delete', ('b',), (AFTER, 'a'))]),
    ({'a': 1}, {'b': 2, 'a': 1}, [('insert', (INSIDE,), ('b',))]),
    ({'b': 2, 'a': 1}, {'a': 1}, [('delete', ('b',), (INSIDE,))]),
    ({'k': {}}, {'k': {'x': 1}}, [('insert', (INSIDE, 'k'), ('k', 'x'))]),
    ({'k': {'x': 1, 'y': 2}}, {'k': {'x': 1}}, [('delete', ('k', 'y'), (AFTER, 'k', 'x'))]),
    ({'l': [1, 2, 3]}, {'l': [1, 9, 3]}, [('replace', ('l', 1), ('l', 1))]),
    ({'l': [1]}, {'l': [1, 2]}, [('insert', (AFTER, 'l', 0), ('l', 1))]),
    ({'a': {'x': 1}}, {'a': 3}, [('replace', ('a',), ('a',))]),
    (Knob(), Knob(gain=0.75), [('replace', ('gain',), ('gain',))]),
    ({'k': Knob(steps=[1])}, {'k': Knob(steps=[1, 2])}, [('insert', (AFTER, 'k', 'steps', 0), ('k', 'steps', 1))]),
])
def test_key_hunks(old, new, found):
    assert key_hunks(old, new) == found


def test_key_hunks_of_values_that_hold_themselves_end():
    old, new = {'gain': 1}, {'gain': 2}
    old['self'], new['self'] = old, new
    assert ('replace', ('gain',), ('gain',)) in key_hunks(old, new)


# --- What a value is a part of --------------------------------------------------------------------------

@pytest.fixture
def sample(tmp_path):
    """A Source on a disposable copy of the sample, read."""
    path = tmp_path / 'sample.py'
    shutil.copyfile(SAMPLE, path)
    source = Source(path)
    source.tree
    source.file.settle()
    yield source
    source.file.close()


@pytest.mark.parametrize('value', [1, 0.5, 'text', True, None, (1, 2), b'x', frozenset(), range(3), engine.ABSENT])
def test_a_value_without_identity_is_a_part_of_nothing(value):
    assert links.rooted(value) is None


def test_a_class_is_its_own_root():
    # (What `Knob.gain` at a call is a part of: the class, or its scope once a Source was made of it.)
    assert links.rooted(Knob) == (Knob, ())


def test_changed_characters_of_a_line():
    from meltygui.core.styling.links import changed
    assert changed('SCALE = 1.5', 'SCALE = 2.0') == (8, 11, 11)
    assert changed('abc', 'abXYc') == (2, 2, 4)
    assert changed('same', 'same') == (4, 4, 4)


def test_the_call_says_which_item_it_passes(tmp_path):
    import importlib.util
    path = tmp_path / 'site_sample.py'
    path.write_text('''import sys
from meltygui.core.styling.links import passed
class Knobs:
    gain = 1
def view(value):
    frame = sys._getframe(1)
    return passed(frame.f_code, frame.f_lasti)
def caller(input_value, key):
    return [view(input_value["height"]),
            view(input_value['lens']
                 ['focal']),
            view(Knobs.gain),
            view(input_value),
            view(len(input_value)),
            view(input_value[key]),
            view(input_value["héight"]), view(input_value["height"])]
''')
    spec = importlib.util.spec_from_file_location('site_sample', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    value = {'height': 1, 'héight': 2, 'lens': {'focal': 3}}
    assert module.caller(value, 'height') == [
        ('input_value', ('height',)), ('input_value', ('lens', 'focal')), ('Knobs', ('gain',)), ('input_value', ()),
        None, None, ('input_value', ('héight',)), ('input_value', ('height',))]


def test_a_mutable_value_is_its_own_root():
    for value in ({'a': 1}, [1], Knob()):
        root, path = links.rooted(value)
        assert root is value and path == ()


def test_a_scope_and_a_branch_are_parts_of_their_source(sample):
    file = sample.file
    assert links.rooted(sample) == (file, ())
    assert links.rooted(sample.tree) == (file, ())
    assert links.rooted(sample.tree['mix']['parameters']) == (file, ('mix', 'parameters'))
    assert links.rooted(Source(Knob)) == (Source(Knob).file, ('Knob',))
    text = Source('class A:\n    b = 1\n')
    try:
        assert links.rooted(text) == (text, ()) and links.rooted(text.tree['A']) == (text, ('A',))
    finally:
        text.close()


def test_linked_as_registers_a_type_and_what_derives_from_it(monkeypatch):
    from meltygui.core.styling import links as engine
    monkeypatch.setattr(engine, 'ROOTS', dict(engine.ROOTS))
    monkeypatch.setattr(engine, 'FOUND', {})

    class Part:
        def __init__(self, whole, key):
            self.whole, self.key = whole, key

    class Piece(Part):
        pass

    whole = {'a': 1}
    piece = Piece(whole, 'a')
    assert links.rooted(piece) == (piece, ())
    links.linked_as(Part, root=lambda part: (part.whole, (part.key,)))      # (what was found before is asked again)
    root, path = links.rooted(piece)
    assert root is whole and path == ('a',)


# --- Where a part is in the text ------------------------------------------------------------------------

def offset(source, line, part=''):
    """The offset of `part` in the one place `line` stands in the text."""
    text = source.text
    assert text.count(line) == 1, line
    return text.index(line) + line.index(part)


@pytest.mark.parametrize('line, part, path', [
    ('SCALE = 1.5', '1.5', ('SCALE',)),
    ('SCALE = 1.5', '.5', ('SCALE',)),
    ('high, amount=0.25', '0.25', ('mix', 'parameters', 'amount')),
    ('def mix(', 'mix', ('mix',)),
    ('class Palette:', 'Palette', ('Palette',)),
    ('size: int = 4', '4', ('Palette', 'size')),
    ('base=0.4', '0.4', ('Palette', 'shades', 'parameters', 'base')),
    ('result = []', '[]', ('Palette', 'shades', 'locals', 'result')),
    ('SCALE = 1.5', 'SCALE', None),                 # a name is no value
    ('\n\n\n# A comment', '\n\n#', None),           # a blank line
    ('# A comment run', 'comment', None),
])
def test_find_the_part_at_an_offset(sample, line, part, path):
    assert sample.file.grown.find(offset(sample, line, part)) == path


def spelled(source, path):
    """The text `span` gives for the entry at `path`."""
    tree = source.file.grown
    span = tree.span(tree.top.down(path[:-1]), path[-1])
    return None if span is None else source.text[slice(*span)]


def test_span_is_the_way_back(sample):
    assert spelled(sample, ('SCALE',)) == '1.5'
    assert spelled(sample, ('mix', 'parameters', 'amount')) == '0.25'
    assert spelled(sample, ('Palette',)) == 'class Palette'
    assert spelled(sample, ('Palette', 'name')) == "'sunset'"
    assert spelled(sample, ('nothing',)) is None


def test_the_same_literal_in_other_fields_is_another_path():
    source = Source('a = 0.5\nb = 0.5\n\nclass K:\n    a = 0.5\n    c = [0.5, 0.5]\n')
    try:
        source.tree
        source.settle()
        found = [source.grown.find(at.start()) for at in re.finditer('0.5', source.text)]
        assert found == [('a',), ('b',), ('K', 'a'), ('K', 'c', 0), ('K', 'c', 1)]
    finally:
        source.close()


def test_find_and_span_follow_an_edit(sample):
    file, tree = sample.file, sample.file.grown
    file.splice(0, 0, 'FIRST = 1.5\n')
    for read in (False, True):                      # the frames before the new text is read, and after
        if read:
            file.settle()
        assert spelled(sample, ('SCALE',)) == '1.5' and spelled(sample, ('mix', 'parameters', 'amount')) == '0.25'
        assert tree.find(offset(sample, '\nSCALE = 1.5', '1.5')) == ('SCALE',)
    assert tree.find(offset(sample, 'FIRST = 1.5', '1.5')) == ('FIRST',)
    at = offset(sample, '\nSCALE = 1.5', '1.5')
    file.splice(at, at + 3, '12.75')
    file.settle()
    assert spelled(sample, ('SCALE',)) == '12.75' and spelled(sample, ('STEPS',)) == '12'


# --- What a style says ----------------------------------------------------------------------------------

def test_style_takes_a_link():
    assert style(link=links.diff).link is links.diff
    assert style(link=True).link is links.same and style(link=False).link is links.none
    assert style(link='diff').link is links.diff and style(link='none').link is links.none
    assert style(link='always').link is links.same(show='always')
    assert style(radius=2).link is None

    class Look:
        link = 'diff'
    assert style(Look).link is links.diff
    assert style(Look, link=False).link is links.none


@pytest.mark.parametrize('value', [3, 'nearby', (1, 2), links])
def test_a_link_that_is_none_of_them_raises(value):
    with pytest.raises(TypeError):
        linked(value)
    with pytest.raises(TypeError):
        style(link=value)


def test_a_variant_is_one_object_for_the_same_values():
    always = links.same(show='always')
    assert always is links.same(show='always') and always is not links.same and always() is always
    assert always.kind == 'same' and always.show == 'always' and links.same() is links.same
    tinted = links.diff(color=(1, 0.5, 0))
    assert tinted is links.diff(color=(1.0, 0.5, 0.0)) and tinted.color == (1.0, 0.5, 0.0)
    for wrong in ({'show': 'never'}, {'width': 2}):
        with pytest.raises(TypeError):
            links.same(**wrong)


def test_the_nearest_link_is_in_force():
    now = relative_style.NOW
    assert relative_style.ROOT.link is None and now[0] is relative_style.ROOT
    with style(link=links.diff):
        assert now[0].link is links.diff
        with style(radius=2):
            assert now[0].link is links.diff
            with style(link=False):
                assert now[0].link is links.none
            assert now[0].link is links.diff
    assert now[0] is relative_style.ROOT


# --- On a surface ---------------------------------------------------------------------------------------

@pytest.fixture
def show():
    """`show(app)`: a host whose `draw()` is a frame of `app` and the links over it."""
    from editor_host import Host
    hosts = []

    class Shown(Host):
        def draw(self, *pointer):
            self.frame(*pointer)
            with self.cache.capture_frame():
                self.cache.present((0., 0.))
            return self.cache.links

    def make(app):
        hosts.append(Shown(app))
        hosts[-1].draw()
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


from meltygui import gui                                                    # noqa: E402


@gui(listen=())
def badge(input_value: dict, width=0., height=0.):
    """A view that tells nothing of its parts."""


@gui
def sizes(input_value: dict):
    """An outside caller's form: numbers passed as items of its value, in an order of its own."""
    from meltygui.view.common.value_view import draw_int
    a, input_value["height"] = draw_int(input_value["height"], height=22)
    b, input_value["width"] = draw_int(input_value["width"], height=22)
    c, input_value["frames"] = draw_int(input_value["frames"], height=22)
    return a or b or c, input_value


def pair(first, second, looks=(None, None)):
    """Two collections side by side, each under its own `link`."""
    from contextlib import nullcontext

    from meltygui.view.common.dict_view import draw_collection

    def app():
        for at, (value, look) in enumerate(zip((first, second), looks)):
            with nullcontext() if look is None else style(link=look):
                draw_collection(value, name=f'view{at}', left=at * 400., top=0., width=300., height=300.)
    return app


def test_two_views_of_one_dict_are_peers(show):
    value = {'gain': 0.5, 'deep': {'on': True}}
    host = show(pair(value, value))
    found, records = host.cache.links, host.cache.records
    indexed = [node for node, prefix in found.views()[id(value)] if node in found.places]
    assert len(indexed) == 2 and all(records[node][2].__name__ == 'draw_collection' for node in indexed)
    left, right = sorted(indexed, key=host.cache.graph.origin)
    assert found.peers(value, ('gain',), left) == [(right, ('gain',))]
    assert found.peers(value, ('deep', 'on'), right) == [(left, ('deep', 'on'))]


def test_the_pointer_joins_what_it_is_on(show):
    value = {'gain': 0.5, 'deep': {'on': True}}
    host = show(pair(value, value))
    assert host.draw().drawn == 0
    assert host.draw((50., 8.)).hot[:2] == (value, ('gain',)) and host.cache.links.drawn == 1
    assert host.draw((50., 280.)).drawn == 0         # below the last row
    assert host.draw((-100., -100.)).hot is None and host.cache.links.drawn == 0


def test_equal_dicts_are_not_one_thing(show):
    first, second = {'gain': 0.5}, {'gain': 0.5}
    host = show(pair(first, second))
    assert host.draw((50., 8.)).hot[0] is first and host.cache.links.drawn == 0


def test_a_view_under_link_false_is_no_peer(show):
    value = {'gain': 0.5}
    host = show(pair(value, value, looks=(None, False)))
    left, = (node for node in host.cache.links.places if host.cache.graph.origin(node)[0] == 0.)
    assert host.cache.links.peers(value, ('gain',), left) == []
    assert host.draw((50., 8.)).drawn == 0


def test_whole_views_are_joined_only_where_a_style_says(show):
    assert engine.DEFAULT.whole is False and links.same.whole is True and links.same(whole=False) is engine.DEFAULT
    value = {'gain': 0.5}

    def app(look):
        from contextlib import nullcontext

        from meltygui.view.common.dict_view import draw_collection
        with nullcontext() if look is None else style(link=look):
            draw_collection(value, name='rows', left=0., top=0., width=300., height=300.)
            badge(value, left=400., top=0., width=200., height=100.)

    quiet = show(lambda: app(None))
    assert quiet.draw((450., 50.)).hot is None and quiet.cache.links.drawn == 0
    joined = show(lambda: app(links.same))
    found = joined.draw((450., 50.))
    assert found.hot[:2] == (value, ()) and found.drawn == 1


def test_the_call_site_joins_a_number_to_its_item(show):
    from meltygui.view.common.dict_view import draw_collection
    value = {'width': 12, 'height': 12, 'frames': 48}

    def app():
        draw_collection(value, name='rows', left=0., top=0., width=300., height=300.)
        sizes(value, left=400., top=0., width=200., height=300.)

    host = show(app)
    found, cache = host.cache.links, host.cache
    fields = sorted((node for node, record in cache.records.items() if record[2].__name__ == 'draw_int'
                     and cache.graph.parent(node) != next(iter(found.places))), key=cache.graph.origin)
    assert len(fields) == 3
    for node, key in zip(fields, ('height', 'width', 'frames')):       # as `sizes` calls them: not the dict's order
        x, y = cache.graph.origin(node)
        found = host.draw((x + 4., y + 4.))
        assert found.hot[:2] == (value, (key,)) and found.drawn == 1
    rows = next(iter(found.places))
    assert found.peers(value, ('width',), rows) == [(fields[1], ())]


def test_a_middle_click_follows_then_pins(show):
    value = {'gain': 0.5, 'deep': {'on': True}}
    host = show(pair(value, value))
    found = host.cache.links
    left, right = sorted(found.places, key=host.cache.graph.origin)
    assert found.places[right].where(('deep', 'on'))[4] is False        # hidden in the closed branch
    found.follow(value, ('deep', 'on'), left, (0., 0.))
    host.draw()
    assert found.places[right].where(('deep', 'on'))[4] is True and found.pins == []
    found.follow(value, ('gain',), left, (0., 0.))                      # every end in sight: pinned
    assert found.pins == [(host.cache.uniques[left], ('gain',))] and host.draw().drawn == 1
    found.follow(value, ('gain',), left, (0., 0.))
    assert found.pins == [] and host.draw().drawn == 0


def test_a_wire_compares_two_views_without_a_style(show):
    first, second = {'a': 1, 'b': 2}, {'a': 1, 'b': 3, 'c': 4}
    host = show(pair(first, second))
    found = host.cache.links
    assert host.draw().drawn == 0
    left, right = sorted(found.places, key=host.cache.graph.origin)
    found.wires.append(tuple(sorted((host.cache.uniques[left], host.cache.uniques[right]))))
    assert host.draw().drawn == 2                   # `b` changed, `c` added
    found.wires.clear()
    assert host.draw().drawn == 0


def test_always_joins_every_row_in_sight(show):
    value = {'a': 1, 'b': 2, 'c': 3}
    host = show(pair(value, value, looks=('always', 'always')))
    assert host.draw().drawn == 3


def test_diff_joins_what_differs_and_follows_an_edit(show):
    from meltygui.view.common.dict_view import draw_collection
    first, second = {'a': 1, 'b': 2}, {'a': 1, 'b': 3}
    shared = links.diff
    host = show(pair(first, second, looks=(shared, shared)))
    assert host.draw().drawn == 1
    second.update(a=5, c=6)                         # edited in place, as a drag in a row does
    host.cache.invalidate(draw_collection)
    assert host.draw().drawn == 3                   # `a` and `b` changed, `c` added


def test_a_row_of_the_tree_is_joined_to_its_literal(show):
    from meltygui.core.rendering.gui_any import draw_any
    from meltygui.editor import syntax
    from meltygui.state.editor_state import EditorState
    from meltygui.view.common.editor_view import draw_editor
    syntax.tools()
    source, state = Source('GAIN = 0.5\nSIZE = 0.5\n'), EditorState()

    def app():
        draw_editor(source, name='code', state=state, left=0., top=0., width=400., height=300.)
        draw_any(source, name='tree', left=400., top=0., width=300., height=300.)

    try:
        host = show(app)
        source.settle()
        host.draw()
        found = host.draw((450., 30.))              # the second row
        root, path, tree = found.hot
        assert root is source and path == ('SIZE',) and found.drawn == 1
        (editor, below), = found.peers(root, path, tree)
        x0, y0, x1, y1, exact = found.places[editor].where(below)
        assert exact and x1 > x0 and y1 > y0
        assert found.places[editor].at((x0 + x1) / 2, (y0 + y1) / 2) == ('SIZE',)
    finally:
        source.close()
