"""Relations as data (model/link_model.py): what a `Diff` keeps of unchanged runs, edits and insertion
points, for texts and for collections, and what a `Source` says of its own text and tree."""
from meltygui.model.link_model import Diff, Link, Place, related
from meltygui.model.source_model import Source

BEFORE = 'a = 1\nb = 2\nc = 3\nd = 4\n'
AFTER = 'a = 1\nb = 20\nnew = 0\nd = 4\ne = 5\n'


def kinds(diff):
    return [link.kind for link in diff.links]


def test_text_diff_tiles_both_sides():
    diff = Diff(BEFORE, AFTER)
    assert kinds(diff) == ['same', 'change', 'same', 'insert']
    # Every character of both sides is in exactly one link, in order: nothing is lost between edits.
    for side, text in ((0, BEFORE), (1, AFTER)):
        at = 0
        for link in diff.links:
            low, high = link[side].span
            assert low == at
            at = high
        assert at == len(text)


def test_insertion_point_is_an_empty_span_where_the_text_would_stand():
    diff = Diff(BEFORE, AFTER)
    added = diff.links[-1]
    assert added.kind == 'insert' and added.a.span == (len(BEFORE), len(BEFORE))
    assert AFTER[slice(*added.b.span)] == 'e = 5\n'
    removed = Diff(AFTER, BEFORE).links[-1]
    assert removed.kind == 'delete' and removed.b.span == (len(BEFORE), len(BEFORE))


def test_changed_lines_keep_the_words_that_differ():
    change = Diff(BEFORE, AFTER).edits[0]
    assert BEFORE[slice(*change.a.span)] == 'b = 2\nc = 3\n'
    spelled = [(BEFORE[slice(*part.a.span)], AFTER[slice(*part.b.span)]) for part in change.parts]
    assert ('2', '20') in spelled


def test_across_maps_a_position_through_same_runs_and_edits():
    diff = Diff(BEFORE, AFTER)
    d = BEFORE.index('d = 4')
    assert diff.across(Place(BEFORE, (), (d + 2, d + 2))).span[0] == AFTER.index('d = 4') + 2
    inside = diff.across(Place(BEFORE, (), (BEFORE.index('c = 3'), BEFORE.index('c = 3'))))
    low, high = diff.edits[0].b.span
    assert low < inside.span[0] < high


def test_diff_follows_its_sources():
    left, right = Source(BEFORE, 'left.py'), Source(BEFORE, 'right.py')
    diff = Diff(left, right)
    assert kinds(diff) == ['same']
    right.splice(0, 0, 'first = 0\n')
    assert kinds(diff) == ['insert', 'same']
    held = diff.links
    assert diff.links is held          # asked again without an edit: the same links
    left.splice(0, 0, 'first = 0\n')
    assert kinds(diff) == ['same']


def test_collections_differ_by_key_with_insertion_points():
    before = {'gain': .5, 'old': 1, 'filter': {'cutoff': 800., 'order': 4}, 'tags': ['warm', 'slow', 'wide']}
    after = {'gain': .75, 'filter': {'cutoff': 800., 'q': .3, 'order': 4}, 'tags': ['warm', 'wide'], 'seed': 7}
    diff = Diff(before, after)
    found = {(link.kind, link.a.path, link.a.span, link.b.path, link.b.span) for link in diff.edits}
    assert ('change', ('gain',), None, ('gain',), None) in found
    assert ('delete', ('old',), None, (), (1, 1)) in found                  # where `old` would stand in `after`
    assert ('insert', ('filter',), (1, 1), ('filter', 'q'), None) in found  # the gap before `order` in `before`
    assert ('delete', ('tags', 1), None, ('tags',), (1, 1)) in found
    assert ('insert', (), (4, 4), ('seed',), None) in found
    assert len(found) == 5
    # A collection has no version: it is compared again once it is told.
    before['gain'] = .75
    assert len(diff.edits) == 5
    diff.touch()
    assert len(diff.edits) == 4
    assert diff.at(Place(before, ('filter',)))[0].b.path == ('filter', 'cutoff')        # the links under a branch


CODE = 'gain = 0.5\nmix = 0.5\n\n\ndef blend(low, amount=0.5):\n    amount = 0.5\n    return low * amount\n'


def test_a_source_relates_identical_literals_to_their_own_fields():
    source = Source(CODE, 'knobs.py')
    source.tree
    text = source.text
    seen = set()
    for path in (('gain',), ('mix',), ('blend', 'parameters', 'amount'), ('blend', 'locals', 'amount')):
        link, = related(Place(source, path))
        low, high = link.b.span
        assert text[low:high] == '0.5' and (low, high) not in seen
        seen.add((low, high))
        back = related(Place(source, (), (low + 1, low + 1)))[0]
        assert back.b.path == path and back.a.span == (low, high)


def test_a_name_belongs_to_its_value_and_a_header_to_its_def():
    source = Source(CODE, 'knobs.py')
    source.tree
    where = lambda word: (CODE.index(word) + 1,) * 2
    assert related(Place(source, (), where('mix =')))[0].b.path == ('mix',)
    assert related(Place(source, (), where('def blend')))[0].b.path == ('blend',)
    assert related(Place(source, (), where('blend(')))[0].b.path == ('blend',)
    assert related(Place(source, (), where('amount=0.5')))[0].b.path == ('blend', 'parameters', 'amount')
    assert related(Place(source, (), where('return'))) == []


def test_a_written_value_keeps_its_place():
    source = Source(CODE, 'knobs.py')
    source.tree
    source.tree['gain'] = 0.125
    link, = related(Place(source, ('gain',)))
    assert source.text[slice(*link.b.span)] == '0.125'
    link, = related(Place(source, ('mix',)))
    assert source.text[slice(*link.b.span)] == '0.5' and source.text[:link.b.span[0]].endswith('mix = ')


def test_a_link_shown_as_a_value_is_related_to_itself():
    diff = Diff(BEFORE, AFTER)
    rows = diff.edits
    assert related(Place(rows, (0,))) == [rows[0]] and isinstance(rows[0], Link)
