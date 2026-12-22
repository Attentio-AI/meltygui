"""Links (core/rendering/gui_links.py): what a part is, how two things are compared and where a part
of the code stands. Only the last test draws, through the hidden window of editor_host.py."""
import dataclasses
import difflib
import os
import random
import sys

import pytest

from meltygui.core.rendering import gui_links
from meltygui.core.rendering.gui_links import ELSEWHERE, KeyDiff, Part, Run, Shown, changed_runs, part_at, relate, route, sites
from meltygui.model.source_model import Source, TextDiff, respan
from meltygui.view.common.editor_view import under

CODE = '''import os
GAIN = 7

class Knobs:
    level = 7
    other = 7
    names = ['a', 'b']

    def scale(self, x, factor=2.5):
        y = x * 3
        return y
'''


@pytest.fixture(autouse=True)
def related():
    """The relations made in a test are gone after it."""
    kept = gui_links.RELATED[:]
    gui_links.RELATED.clear()
    yield gui_links.RELATED
    gui_links.RELATED[:] = kept


@pytest.fixture
def source():
    """`source(text, path)`: a Source whose reading thread ends with the test."""
    made = []

    def make(text, path=None):
        made.append(Source(text, path))
        return made[-1]
    yield make
    for one in made:
        one.close()


# --- changed_runs -------------------------------------------------------------
@pytest.mark.parametrize('old, new, want', [
    ('', '', []),
    ('abc', 'abc', []),
    ('', 'ab', [('added', 0, 0, 0, 2)]),
    ('ab', '', [('removed', 0, 2, 0, 0)]),
    ('abcd', 'abxycd', [('added', 2, 2, 2, 4)]),
    ('abxycd', 'abcd', [('removed', 2, 4, 2, 2)]),
    ('abcd', 'aXYd', [('changed', 1, 3, 1, 3)]),
    ('abcd', 'aXd', [('changed', 1, 3, 1, 2)]),
    ('abcd', 'XbcY', [('changed', 0, 1, 0, 1), ('changed', 3, 4, 3, 4)]),
    ('aa', 'aaa', [('added', 2, 2, 2, 3)]),         # the same item at both ends is counted once
    ('aaa', 'aa', [('removed', 2, 3, 2, 2)]),
])
def test_changed_runs(old, new, want):
    assert changed_runs(list(old), list(new)) == want


def test_changed_runs_turn_the_old_into_the_new():
    random.seed(5)
    for _ in range(300):
        old, new = ([random.choice('abc') for _ in range(random.randint(0, 9))] for _ in range(2))
        made, at = [], 0
        for kind, i, j, k, l in changed_runs(old, new):
            assert kind == ('added' if i == j else 'removed' if k == l else 'changed') and (i, k) != (j, l)
            made += old[at:i] + new[k:l]
            at = j
        assert made + old[at:] == new


def test_changed_runs_compare_only_what_is_between_the_equal_ends(monkeypatch):
    seen, matcher = [], difflib.SequenceMatcher
    monkeypatch.setattr(difflib, 'SequenceMatcher', lambda junk, a, b, **more: seen.append((a, b)) or matcher(junk, a, b, **more))
    ends = [str(at) for at in range(500)]
    assert changed_runs(ends + ['x', 'y'] + ends, ends + ['z'] + ends) == [('changed', 500, 502, 500, 501)]
    assert changed_runs(ends, ends + ['z']) == [('added', 500, 500, 500, 501)]
    assert seen == [(['x', 'y'], ['z'])]


# --- parts ----------------------------------------------------------------------
def test_parts_compare_by_the_identity_of_their_container():
    one, two = {'gain': 7, 'level': 7}, {'gain': 7, 'level': 7}
    assert Part(one, ('gain',)) == Part(one, ['gain']) and hash(Part(one, ('gain',))) == hash(Part(one, ['gain']))
    assert Part(one, ('gain',)) != Part(two, ('gain',))
    assert Part(one, ('gain',)) != Part(one, ('level',))        # the same literal under another key
    assert Part(one) != Part(one, ('gain',))
    assert len({Part(one, ('gain',)), Part(one, ('gain',)), Part(two, ('gain',)), Part(one, ('level',)), Part(one)}) == 4


def test_runs_compare_by_text_and_extent():
    one, two = ['a', 'b'], ['a', 'b']
    assert Run(one, 0, 2) == Run(one, 0, 2) and hash(Run(one, 0, 2)) == hash(Run(one, 0, 2))
    others = [Run(two, 0, 2), Run(one, 0, 1), Run(one, 1, 2), Run(one, 0, 2, lines=False), Part(one, ('lines', 0, 2))]
    assert all(Run(one, 0, 2) != other for other in others)
    assert Run(one, 0, 2).value() is None


def test_a_part_reads_what_stands_there_now():
    data = {'gain': .5, 'size': (3, 4), 'deep': [1, 2]}
    gain = Part(data, ('gain',))
    assert gain.value() == .5
    data['gain'] = .75
    assert gain.value() == .75
    assert Part(data).value() is data and Part(data, ('size', 1)).value() == 4 and Part(data['deep'], (0,)).value() == 1
    del data['gain']
    assert gain.value() is None


# --- two collections --------------------------------------------------------------
@dataclasses.dataclass
class Model:
    gain: float
    layers: list


class Alone:
    """Fails when compared: the same object on both sides is never looked into."""
    def __eq__(self, other):
        raise AssertionError('an identical object was compared')


def test_key_diff_of_nested_collections():
    same = Alone()
    a = {'gain': 1, 'same': same, 'gone': 2, 'equal': {'x': [1]}, 'size': (1, 2), 'deep': {'x': 1, 'y': 1},
         'list': [1, 2, 3], 'model': Model(.5, [1])}
    b = {'gain': 3, 'same': same, 'equal': {'x': [1]}, 'size': (1, 3), 'deep': {'x': 1, 'y': 2},
         'list': [1, 5], 'model': Model(.7, [1, 9]), 'new': 4}
    made = relate(a, b)
    assert type(made) is KeyDiff
    assert made.pairs() == [
        (Part(a, ('gain',)), Part(b, ('gain',)), 'changed'),
        (Part(a, ('gone',)), None, 'removed'),                      # the side that lacks it is None
        (Part(a, ('size',)), Part(b, ('size',)), 'changed'),        # a tuple is one value
        (Part(a['deep'], ('y',)), Part(b['deep'], ('y',)), 'changed'),
        (Part(a['list'], (1,)), Part(b['list'], (1,)), 'changed'),
        (Part(a['list'], (2,)), None, 'removed'),
        (Part(a['model'], ('gain',)), Part(b['model'], ('gain',)), 'changed'),
        (None, Part(b['model'].layers, (1,)), 'added'),
        (None, Part(b, ('new',)), 'added')]
    a['gain'] = 3
    assert made.pairs()[0] == (Part(a, ('gone',)), None, 'removed')         # compared as they are now


def test_relate_once_close_and_unknown_kinds(related):
    a, b = {'x': 1}, {'x': 1}
    made = relate(a, b)
    assert relate(a, b) is made and related == [made]
    assert relate(b, a) is not made and relate(a, {'x': 1}) is not made         # equal is not the same
    made.close()
    made.close()
    assert made not in related and len(related) == 2
    with pytest.raises(TypeError):
        relate(a, 3)


# --- two texts --------------------------------------------------------------------
def test_text_diff_of_added_changed_and_removed_lines(source):
    a = source('one\ntwo\nthree\nfour\nfive\nsix\n', 'a.py')
    b = source('one\nnew\nnewer\ntwo\nthree\nFOUR\nfive\n', 'b.py')
    made = relate(a, b)
    assert type(made) is TextDiff
    assert made.pairs() == [
        (Run(a, 1, 1), Run(b, 1, 3), 'added'),
        (Run(a, 3, 4), Run(b, 5, 6), 'changed'),
        (Run(a, 5, 6), Run(b, 7, 7), 'removed')]
    assert made.pairs() is made.pairs()                 # compared again only when a text changed


def test_text_diff_follows_edits_of_either_text(source):
    a, b = source('one\ntwo\n', 'a.py'), source('one\ntwo\n', 'b.py')
    made = relate(a, b)
    assert made.pairs() == []
    b.splice(4, 7, 'TWO')
    assert made.pairs() == [(Run(a, 1, 2), Run(b, 1, 2), 'changed')]
    b.text = 'zero\none\ntwo\n'
    assert made.pairs() == [(Run(a, 0, 0), Run(b, 0, 1), 'added')]
    a.splice(0, 0, 'zero\n')
    assert made.pairs() == []


def test_two_texts_are_related_once_however_they_are_named(source, related):
    a, b = source('x = 1\n', 'a.py'), source('x = 2\n', 'b.py')
    made = relate(a, b)
    assert relate(a, b) is made and relate(a.tree, b.tree) is made and related == [made]
    made.close()
    assert related == [] and relate(a, b) is not made


def test_key_diff_of_values_that_do_not_compare_plainly():
    class Sums:
        """Answers `!=` item by item, as an array does."""
        def __init__(self, *items):
            self.items = items

        def __ne__(self, other):
            return Sums(*(a != b for a, b in zip(self.items, other.items)))

        def any(self):
            return any(self.items)

        def __bool__(self):
            raise ValueError('the truth value of an array is ambiguous')

    same, moved = ({'w': Sums(0, 0)}, {'w': Sums(0, 0)}), ({'w': Sums(0, 0)}, {'w': Sums(0, 1)})
    assert KeyDiff(*same).pairs() == []
    assert KeyDiff(*moved).pairs() == [(Part(moved[0], ('w',)), Part(moved[1], ('w',)), 'changed')]
    a, b = {'v': 1}, {'v': 2}
    a['me'], b['me'] = a, b                             # a collection that holds itself
    assert KeyDiff(a, b).pairs() == [(Part(a, ('v',)), Part(b, ('v',)), 'changed')]


# --- an edit of one of two texts ---------------------------------------------------
def aligned(spans, a, b):
    """Whether the runs turn `a` into `b`: what lies between them is the same on both sides, in
    step, no two runs touch and each is named for what it is."""
    at_a = at_b = 0
    for kind, i, j, k, l in spans:
        if not (i - at_a == k - at_b > (0 if at_a else -1) and a[at_a:i] == b[at_b:k]):
            return False
        if kind != ('changed' if i < j and k < l else 'added' if k < l else 'removed' if i < j else None):
            return False
        at_a, at_b = j, l
    return a[at_a:] == b[at_b:]


def test_respan_compares_only_around_an_edit_and_stays_a_valid_diff():
    chance = random.Random(7)
    for _ in range(400):
        lines = [[chance.choice('abcdef') for _ in range(chance.randint(0, 30))]]
        lines.append(list(lines[0]))
        spans = changed_runs(*lines)
        for _ in range(8):
            side, new = chance.randint(0, 1), [list(lines[0]), list(lines[1])]
            at = chance.randint(0, len(new[side]))
            new[side][at:at + chance.randint(0, 3)] = [chance.choice('abcdefXY') for _ in range(chance.randint(0, 3))]
            spans = respan(spans, lines, new, side)
            assert aligned(spans, *new), (lines, new, spans)
            lines = new


def test_text_diff_follows_typing_and_looks_near_the_lines_in_sight(source, monkeypatch):
    chance = random.Random(3)
    lines = [f'value_{at} = {at}' for at in range(600)]
    other = list(lines)
    for at in chance.sample(range(600), 60):
        other[at] += ' + 1'
    a, b = source('\n'.join(lines), 'a.py'), source('\n'.join(other), 'b.py')
    made = relate(a, b)
    whole = gui_links.changed_runs
    monkeypatch.setattr('meltygui.model.source_model.changed_runs',
                        lambda old, new: asked.append(len(old) + len(new)) or whole(old, new))
    asked = []
    made.pairs()
    assert asked == [1200]                              # the first comparison is of both texts
    for _ in range(12):
        at = b.text.index(f'value_{chance.randint(0, 599)} ')
        b.splice(at, at, 'x\n' if chance.random() < .3 else 'x')
        made.pairs()
        assert aligned(made.spans, a.text.split('\n'), b.text.split('\n'))
    assert max(asked[1:]) < 200                         # an edit compares the lines around it
    runs = [pair for pair in made.pairs() if type(pair[0]) is Run]
    near = [pair for pair in made.near(lambda text: [(100, 140)]) if type(pair[0]) is Run]       # (the keys come too)
    assert near and len(near) < len(runs)
    assert near == [pair for pair in runs if (pair[0].high >= 100 and pair[0].low <= 140) or (pair[1].high >= 100 and pair[1].low <= 140)]
    monkeypatch.setattr(TextDiff, 'KEYED', 100)         # texts this long are not compared by their keys
    b.splice(0, 0, '#')
    assert all(type(pair[0]) is Run for pair in made.pairs())


# --- what a body gives the views it calls ------------------------------------------
def test_sites_read_the_keys_a_body_gives_its_views():
    from meltygui.core.rendering.gui_any import draw_any
    from meltygui.core.rendering.gui_prototype import gui
    from meltygui.view.common.value_view import draw_float, draw_int

    @gui
    def plain(input_value: dict):
        print(input_value['height'])                    # no view: not a site
        a, input_value['height'] = draw_int(input_value['height'])
        window = input_value['window']
        b, window['left'] = draw_int(window['left'])
        draw_any(input_value.size)
        draw_float(3.5)
        window = None
        draw_int(window)
        return a or b, input_value

    @gui
    def loop(input_value: dict):
        for key in input_value:
            draw_int(input_value[key], key=key)

    assert sites(plain.__gui_definition__[0]) == [('height',), ('window', 'left'), ('size',), None, None]
    assert sites(loop.__gui_definition__[0]) == []      # a key that is no constant says nothing
    assert sites(len) == []


def test_part_at_is_anchored_to_the_last_container_that_is_no_tuple():
    data = {'window': {'left': 1, 'size': (2, (3, 4))}, 'gain': 5}
    assert part_at(data, ('gain',)) == Part(data, ('gain',))
    assert part_at(data, ('window', 'left')) == Part(data['window'], ('left',))
    assert part_at(data, ('window', 'size', 1, 0)) == Part(data['window'], ('size', 1, 0))


# --- the tree of a source ---------------------------------------------------------
def test_route_is_the_path_between_two_branches(source):
    tree, other = source(CODE, 'x.py').tree, source(CODE, 'x.py').tree
    knobs = tree['Knobs']
    assert route(tree, tree) == () and route(tree, knobs) == ('Knobs',)
    assert route(tree, knobs['scale']['parameters']) == ('Knobs', 'scale', 'parameters')
    assert route(knobs, knobs['names']) == ('names',)
    assert route(knobs, tree) is ELSEWHERE and route(knobs['scale'], knobs['names']) is ELSEWHERE
    assert route(tree, other['Knobs']) is ELSEWHERE and route({}, knobs) is ELSEWHERE
    assert route(tree, {}) is None                      # a dict does not know where it is


def test_the_part_under_an_offset_of_the_code(source):
    text = source(CODE, 'x.py')
    text.settle()
    tree = text.tree
    knobs = tree['Knobs']
    at = lambda code, into=0: under(tree, CODE.index(code) + into)
    literal = lambda name: at(f'{name} = 7', len(name) + 3)
    assert literal('GAIN') == Part(tree, ('GAIN',))
    assert literal('level') == Part(knobs, ('level',)) and literal('other') == Part(knobs, ('other',))
    assert literal('level') != literal('other')         # identical literals of two fields
    assert at('2.5') == at('2.5', 2) == Part(knobs['scale']['parameters'], ('factor',))
    assert at("'b'") == Part(knobs['names'], (1,)) and at("['a'") == Part(knobs['names'])
    assert at('x * 3') == Part(knobs['scale']['locals'], ('y',))
    assert at('class') == Part(knobs) and at('scale') == Part(knobs['scale'])       # a header is its branch
    assert at('import') is at('level') is at('return') is None and under(tree, len(CODE)) is None


def test_an_item_of_a_tuple_is_a_part_of_the_container_around_it(source):
    code = 'A = 1\nclass K:\n    size = (7, 8)\n'
    text = source(code, 'x.py')
    text.settle()
    tree = text.tree
    item = Part(tree['K'], ('size', 1))                 # as a collection names its row
    assert under(tree, code.index('8')) == item and under(tree, code.index('8')) == item      # whatever was asked before
    assert under(tree, code.index('(7')) == Part(tree['K'], ('size',))


def test_the_part_under_an_offset_moves_with_an_edit(source):
    text = source(CODE, 'x.py')
    text.settle()
    tree = text.tree
    text.splice(0, 0, '# a line above\n')               # not read yet: the spans are moved over the edit
    where = text.text.index('level = 7') + 8
    assert under(tree, where) == Part(tree['Knobs'], ('level',)) and under(tree, where - 8) is None
    text.settle()
    assert under(text.tree, where) == Part(tree['Knobs'], ('level',))


# --- on screen ----------------------------------------------------------------------
@pytest.mark.skipif(sys.platform != 'darwin' and not (os.environ.get('WAYLAND_DISPLAY') or os.environ.get('DISPLAY')),
                    reason='needs a display for the hidden window')
def test_one_dict_in_two_views_has_two_places():
    from editor_host import Host
    from meltygui.core.rendering.gui_any import draw_any
    from meltygui.core.rendering.gui_prototype import gui
    from meltygui.view.common.dict_view import RowParts
    data = {'gain': .5, 'deep': {'gain': .5}}

    @gui
    def pair(width=0.):
        draw_any(data, name='one', expand=2, left=0., top=0., width=width, height=200.)
        draw_any(data, name='two', expand=2, left=0., top=200., width=width, height=200.)

    host = Host(pair, name='pair', left=0., top=0., width=400., height=400.)
    try:
        cache = host.cache
        for part in (Part(data, ('gain',)), Part(data['deep'], ('gain',))):
            one, two = places = cache.links.places(part)
            assert one.node != two.node and [two.rect[at] - one.rect[at] for at in range(4)] == [0., 200., 0., 200.]
            for place in places:
                left, top, right, bottom = place.rect
                x, y = (left + right) * .5, (top + bottom) * .5
                origin = cache._position(place.node)
                assert place.exact and RowParts.what(Shown(cache, place.node), x - origin[0], y - origin[1]) == part
                assert cache.links.pick(x, y) == (part, place.node)
    finally:
        host.close()


@pytest.mark.skipif(sys.platform != 'darwin' and not (os.environ.get('WAYLAND_DISPLAY') or os.environ.get('DISPLAY')),
                    reason='needs a display for the hidden window')
def test_a_view_given_a_key_by_its_caller_is_that_keys_place():
    from editor_host import Host
    from meltygui.core.rendering.gui_any import draw_any
    from meltygui.core.rendering.gui_prototype import gui
    from meltygui.view.common.value_view import draw_int
    data = {'width': 12, 'height': 12, 'deep': {'gain': .5}}

    @gui
    def sizes(input_value: dict):
        a, input_value['height'] = draw_int(input_value['height'], left=0., top=0., width=100., height=22.)
        b, input_value['width'] = draw_int(input_value['width'], left=0., top=30., width=100., height=22.)
        return a or b, input_value

    @gui
    def pair(width=0.):
        draw_any(data, name='rows', left=0., top=0., width=width, height=200.)
        sizes(data, name='sizes', left=0., top=200., width=width, height=200.)

    host = Host(pair, name='pair', left=0., top=0., width=400., height=400.)
    try:
        links = host.cache.links
        for key, top in (('width', 230.), ('height', 200.)):        # equal values, the other order
            row, control = links.places(Part(data, (key,)))
            assert row.exact and control.exact and control.rect[1] == top and control.rect[3] == top + 22.
            x, y = (control.rect[0] + control.rect[2]) * .5, top + 11.
            assert links.pick(x, y)[0] == Part(data, (key,))
        # A key under a closed branch is at the branch's row, the branch itself is that row: in either order.
        inside, branch = Part(data['deep'], ('gain',)), Part(data['deep'])
        for order in ((inside, branch), (branch, inside)):
            found = {part: links.places(part)[0] for part in order}
            assert not found[inside].exact and found[branch].exact and found[inside].rect == found[branch].rect
    finally:
        host.close()
