"""The same comparisons seen as data and placed by real retained views."""
from editor_host import Host
from meltygui import Source, gui
from meltygui.model.comparison_model import Difference, align, literal
from meltygui.rust import draw_any, draw_editor, draw_int


def test_partitions_include_empty_sides_and_final_newlines():
    for a, b in (('', ''), ('', 'x'), ('x', ''), ('x', 'x\n'), ('x\na\nb\n', 'a\nc\nd\n'),
                 ('α = 12\nx = 1\n', 'α = 13\nx = 1\nextra\n')):
        matches = tuple(align(a, b))
        for text, side in ((a, 'left'), (b, 'right')):
            lines = text.splitlines(True)
            assert [n for pair in matches for n in getattr(pair, side)] == list(range(len(lines)))
            for pair in matches:
                span = getattr(pair, side)
                if pair.parts:
                    assert ''.join(text[getattr(p, side)] for p in pair.parts) == ''.join(lines[span.start:span.stop])
        for match in matches:
            if match.kind == 'equal':
                assert match.at(match.left.start, 0).right.start == match.right.start
            if match.kind == 'insert':
                assert not match.left
            if match.kind == 'delete':
                assert not match.right


def test_alignment_follows_both_heads_and_discards_obsolete_results():
    left = Source('a\n' * 3300)
    right = Source('b\n')
    try:
        diff = Difference(left, right)
        assert diff.read(lambda: None) == ()
        left.text = 'b\n'
        assert [part.kind for part in diff.read()] == ['equal']
        right.text = 'x\nb\n'
        insertion, same = diff.read()
        assert not insertion.left and insertion.left.start == 0
        assert same.at(1, 1).left.start == 0
        assert diff.read() is diff.matches
    finally:
        left.close()
        right.close()


def test_nested_equal_literals_are_distinct_across_a_pending_write():
    source = Source('left = {"gain": 12}\nright = {"gain": 12, "bias": 12}\n')
    try:
        root = source.tree
        key = ('right', 'gain')
        assert literal(source.grown, key).start == source.text.index('12', source.text.index('right'))
        root['right']['gain'] = 123456
        assert source.text[literal(source.grown, key)] == '123456'
        assert source.text[literal(source.grown, ('left', 'gain'))] == '12'
    finally:
        source.close()


def test_reversed_controls_are_matched_by_path():
    @gui
    def reversed_fields(input_value: dict):
        draw_int(input_value['height'])
        draw_int(input_value['width'])

    data = dict(width=12, height=12)

    def draw():
        draw_any(data, left=0., top=0., width=340., height=200.)
        reversed_fields(data, left=370., top=0., width=340., height=200.)

    host = Host(draw)
    try:
        cache = host.cache
        pairs = {pair.left: (a.box(pair.left), b.box(pair.right))
                 for a, b, pair in cache.links.matches(cache, (-1., -1.))}
        x, y = pairs['width',], pairs['height',]
        assert x[0][1] < y[0][1] and x[1][1] > y[1][1]
        host.frame()
        before = cache.executor.runs
        host.frame()
        assert cache.executor.runs == before
    finally:
        host.close()


def test_graph_reprojects_on_resize_scroll_and_removal():
    source = Source('A = 12\nB = 12\n' + 'x = 3\n' * 64)

    def draw(split=400., show=True):
        draw_editor(source, left=0., top=0., width=split, height=200., fold_defaults=False)
        if show:
            draw_any(source, left=split, top=0., width=780. - split, height=200.)

    host = Host(draw)
    cache = host.cache

    def boxes():
        return {pair.right: (a.box(pair.left), b.box(pair.right))
                for a, b, pair in cache.links.matches(cache, (-1., -1.))}

    try:
        first, field = boxes()['A',]
        host.frame(split=320., resizing=True)
        assert boxes()['A',][1][0] < field[0]
        host.frame(position=(155., 152.), wheel=-4.)
        assert first and boxes()['A',][0] is None
        host.frame(show=False)
        assert not cache.links.paths and not boxes()
    finally:
        host.close()
        source.close()
